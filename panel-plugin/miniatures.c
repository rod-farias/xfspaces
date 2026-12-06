#include "xfspaces-plugin.h"

/* Las miniaturas y la vista de íconos: el tamaño y el lugar de cada workspace.
 *
 * Dibujadas aquí y no con WnckPager: WnckPager solo se muestra en vertical si
 * es dueño del layout de los workspaces (_NET_DESKTOP_LAYOUT), y si otro
 * programa lo es (p. ej. otro selector en un panel horizontal) copia ese
 * layout y en un panel vertical quedan columnas delgadas. Aquí la forma
 * depende solo del panel. */

void
xfspaces_draw_plus (cairo_t            *cr,
                    const GdkRectangle *r,
                    const GdkRGBA      *color)
{
  gdouble arm = CLAMP (MIN (r->width, r->height) / 4.0, 3, 6);
  gdouble cx = floor (r->x + r->width / 2.0) + 0.5, cy = floor (r->y + r->height / 2.0) + 0.5;
  GdkRGBA c = *color;

  c.alpha *= SPARE_ALPHA;
  cairo_save (cr);
  gdk_cairo_set_source_rgba (cr, &c);
  cairo_set_line_width (cr, 1.5);
  cairo_move_to (cr, cx - arm, cy);
  cairo_line_to (cr, cx + arm, cy);
  cairo_move_to (cr, cx, cy - arm);
  cairo_line_to (cr, cx, cy + arm);
  cairo_stroke (cr);
  cairo_restore (cr);
}

/* La separación que rige, propia de cada vista: la elegida o la por
 * defecto. Las miniaturas y el botón único no llevan. */
gint
xfspaces_padding (Xfspaces *xs)
{
  if (xs->single)
    return 0;
  if (xs->icon_view)
    return xs->icons_padding >= 0 ? MIN (xs->icons_padding, MAX_PADDING) : ICONS_PADDING;
  if (xs->miniature)
    return 0;
  return MAX (0, MIN (xs->padding, MAX_PADDING));
}

/* Lo que queda dentro de una miniatura descontando la separación, que va a
 * lo largo del panel. */
void
xfspaces_mini_inner (Xfspaces           *xs,
                     const GdkRectangle *outer,
                     GdkRectangle       *inner)
{
  gint pad = xfspaces_padding (xs);

  *inner = *outer;
  if (xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL)
    {
      pad = MIN (pad, (outer->width - 1) / 2);
      inner->x += pad;
      inner->width -= 2 * pad;
    }
  else
    {
      pad = MIN (pad, (outer->height - 1) / 2);
      inner->y += pad;
      inner->height -= 2 * pad;
    }
}

gint
xfspaces_mini_gap (Xfspaces *xs)
{
  return xs->separators ? MINI_GAP_SEPARATOR : MINI_GAP;
}

/* Las filas de workspaces (columnas en un panel vertical) que se usan: las
 * elegidas, si caben en el panel con su tamaño mínimo. */
guint
xfspaces_lines (Xfspaces *xs)
{
  gint size = xfce_panel_plugin_get_size (xs->plugin);
  gint min = xs->icon_view || xs->miniature ? MIN_LINE_MINI : MIN_LINE_BUTTONS;

  return (guint) MIN ((gint) xs->rows, MAX (1, (size + 1) / (min + 1)));
}

/* ¿Vista de íconos en una fila? Solo en un panel horizontal. */
gboolean
xfspaces_icons_row (Xfspaces *xs)
{
  return xs->icon_view && xs->icons_row
         && xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL;
}

void
xfspaces_mini_rect (Xfspaces     *xs,
                    gint          w,
                    gint          h,
                    gint          n,
                    GdkRectangle *r)
{
  gint count = MAX (1, xfspaces_grid_count (xs));
  gint lines = MIN ((gint) xs->lines, count);
  gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;

  /* el vacío: una franja angosta al final, a todo el ancho del panel; los
   * demás se reparten lo que queda */
  if (xs->spare >= 0)
    {
      if (n == xs->spare)
        {
          r->x = horizontal ? MAX (0, w - SPARE_LENGTH) : 0;
          r->y = horizontal ? 0 : MAX (0, h - SPARE_LENGTH);
          r->width = horizontal ? MIN (w, SPARE_LENGTH) : w;
          r->height = horizontal ? h : MIN (h, SPARE_LENGTH);
          return;
        }
      if (horizontal)
        w -= xfspaces_spare_extra (xs);
      else
        h -= xfspaces_spare_extra (xs);
    }

  /* en una fila, cada workspace con el ancho que necesitan sus íconos */
  if (xfspaces_icons_row (xs) && xs->row_rects != NULL && (guint) n < xs->row_rects->len)
    {
      *r = g_array_index (xs->row_rects, GdkRectangle, n);
      r->y = 0;
      r->height = h;
      return;
    }
  gint per = (count + lines - 1) / lines;
  gint line = n / per, pos = n % per;
  gint gap = xfspaces_mini_gap (xs);   /* a lo largo del panel */

  if (horizontal)
    {
      r->width = (w - (per - 1) * gap) / per;
      r->height = (h - (lines - 1)) / lines;
      r->x = pos * (r->width + gap);
      r->y = line * (r->height + 1);
    }
  else
    {
      r->width = (w - (lines - 1)) / lines;
      r->height = (h - (per - 1) * gap) / per;
      r->x = line * (r->width + 1);
      r->y = pos * (r->height + gap);
    }
}

gint
xfspaces_mini_workspace_at (Xfspaces *xs,
                            gdouble   x,
                            gdouble   y)
{
  gint w = gtk_widget_get_allocated_width (xs->pager);
  gint h = gtk_widget_get_allocated_height (xs->pager);
  gint n, count = wnck_screen_get_workspace_count (xs->screen);
  GdkRectangle r;

  if (xs->spare >= count)
    count++;                    /* el "+" */
  for (n = 0; n < count; n++)
    {
      xfspaces_mini_rect (xs, w, h, n, &r);
      if (x >= r.x && x < r.x + r.width && y >= r.y && y < r.y + r.height)
        return n;
    }
  return -1;
}

/* ¿Se dibuja la ventana en la miniatura de ese workspace? */
gboolean
xfspaces_mini_shows (WnckWindow    *window,
                     WnckWorkspace *workspace)
{
  WnckWindowType type = wnck_window_get_window_type (window);

  return type != WNCK_WINDOW_DESKTOP && type != WNCK_WINDOW_DOCK
         && !wnck_window_is_skip_pager (window)
         && wnck_window_is_visible_on_workspace (window, workspace);
}

/* La ventana dentro del rectángulo de su workspace, a escala de la pantalla. */
void
xfspaces_mini_window_rect (Xfspaces           *xs,
                           WnckWindow         *window,
                           const GdkRectangle *ws,
                           GdkRectangle       *r)
{
  gdouble sx = (gdouble) ws->width / MAX (1, wnck_screen_get_width (xs->screen));
  gdouble sy = (gdouble) ws->height / MAX (1, wnck_screen_get_height (xs->screen));
  gint x, y, w, h;

  wnck_window_get_geometry (window, &x, &y, &w, &h);
  r->x = ws->x + (gint) (x * sx + 0.5);
  r->y = ws->y + (gint) (y * sy + 0.5);
  r->width = MAX (1, (gint) (w * sx + 0.5));
  r->height = MAX (1, (gint) (h * sy + 0.5));
}

/* El alto de los nombres con la letra del panel, o 0 si no se muestran. */
static gint
xfspaces_names_full_height (Xfspaces *xs)
{
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  PangoLayout *layout;
  gint top;
  guint st;

  if ((!xs->mini_names && !xs->numbering) || wnck_screen_get_workspace_count (xs->screen) <= 0)
    return 0;
  layout = gtk_widget_create_pango_layout (xs->pager != NULL ? xs->pager
                                                             : GTK_WIDGET (xs->plugin), NULL);
  xfspaces_state_fonts (xs, layout, fonts);
  top = xfspaces_mini_names_height (xs, layout, fonts,
                                    xs->mini_names ? NAME_FULL : NAME_NUMBER, 1);
  for (st = 0; st < N_STYLE_STATES; st++)
    pango_font_description_free (fonts[st]);
  g_object_unref (layout);
  return top;
}

/* Dónde va el nombre: la opción. Automático, en un panel horizontal: arriba
 * si en cada fila cabe el nombre con NAME_AUTO_ROOM píxeles bajo él; si no,
 * en línea. En uno vertical o en el modo escritorio (deskbar), arriba. */
XfspacesNamePos
xfspaces_name_place (Xfspaces *xs)
{
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);
  gint lines, line;

  if (xs->name_pos != NAME_POS_AUTO)
    return xs->name_pos;
  if (mode != XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
    return NAME_POS_TOP;
  lines = xfspaces_icons_row (xs) ? 1 : MAX (1, MIN ((gint) xs->lines,
                                                     xfspaces_grid_count (xs)));
  line = (xfce_panel_plugin_get_size (xs->plugin) - (lines - 1)) / lines;
  return line - 2 >= xfspaces_names_full_height (xs) + NAME_AUTO_ROOM
         ? NAME_POS_TOP : NAME_POS_INLINE;
}

/* En una fila: el ancho de cada workspace es el de sus íconos y el de su
 * nombre (a su lado, o el mayor si va arriba o abajo), y al menos el alto
 * del panel. Cambia el ancho del plugin. */
static void
xfspaces_icons_row_layout (Xfspaces *xs)
{
  gint h = gtk_widget_get_allocated_height (xs->pager);
  gint n, x = 0, count = xfspaces_grid_count (xs);
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  PangoLayout *layout;
  gboolean inline_name = xfspaces_name_place (xs) == NAME_POS_INLINE;
  gint band = 0;
  guint st;

  if (h <= 1)
    h = xfce_panel_plugin_get_size (xs->plugin);
  if (xs->row_rects == NULL)
    {
      xs->row_rects = g_array_new (FALSE, TRUE, sizeof (GdkRectangle));
      xs->row_left = g_array_new (FALSE, TRUE, sizeof (gint));
    }
  g_array_set_size (xs->row_rects, 0);
  g_array_set_size (xs->row_left, 0);

  layout = xfspaces_mini_names_prepare (xs, xs->pager, G_MAXINT / 4, h, fonts, &form, &scale);
  if (layout != NULL && !inline_name)
    band = xfspaces_mini_names_height (xs, layout, fonts, form, scale);

  for (n = 0; n < count; n++)
    {
      GdkRectangle big = { 0, 1, G_MAXINT / 4, h - 2 - band }, r = { x, 0, h, h };
      gint more, left = 0, icons_w = 0, name_w = 0;
      GArray *icons = xfspaces_mini_icons (xs, n, &big, &more);

      if (icons->len > 0)
        icons_w = (gint) icons->len * (g_array_index (icons, XfspacesMiniIcon, 0).r.width
                                       + MINI_ICON_GAP) - MINI_ICON_GAP;
      if (xfspaces_mini_icons_sep (icons))
        icons_w += MINI_ICON_SEP;
      g_array_unref (icons);
      /* el lugar reservado: los íconos van en una línea, del tamaño que
       * deja el alto (el mismo cálculo que xfspaces_mini_icons), y con la
       * línea de las siempre visibles, para no crecer cuando aparece una */
      if (xs->icons_reserve > 0 && MIN (MINI_ICON_MAX, big.height) >= MINI_ICON_MIN)
        icons_w = MAX (icons_w, (gint) xs->icons_reserve
                                * (MIN (MINI_ICON_MAX, big.height) + MINI_ICON_GAP)
                                - MINI_ICON_GAP + MINI_ICON_SEP);
      if (layout != NULL)
        {
          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
          pango_layout_get_pixel_size (layout, &name_w, NULL);
          if (inline_name)
            left = name_w + (icons_w > 0 ? 6 : 8);    /* el nombre y su margen */
        }
      /* nombre, íconos y márgenes; al menos un cuadrado */
      r.width = inline_name ? MAX (h, left + icons_w + (icons_w > 0 ? 6 : 0))
                            : MAX (h, MAX (name_w + 8, icons_w + 6));
      r.width += 2 * xfspaces_padding (xs);
      g_array_append_val (xs->row_rects, r);
      g_array_append_val (xs->row_left, left);
      x += r.width + xfspaces_mini_gap (xs);
    }

  if (layout != NULL)
    {
      for (st = 0; st < N_STYLE_STATES; st++)
        pango_font_description_free (fonts[st]);
      g_object_unref (layout);
    }
  gtk_widget_set_size_request (xs->pager, MAX (1, x - xfspaces_mini_gap (xs))
                                          + xfspaces_spare_extra (xs), -1);
}

/* En la vista de íconos en cuadrícula, el largo de cada workspace a lo
 * largo del panel: el que necesitan las aplicaciones del workspace que más
 * tiene, en las filas (o columnas) de íconos que caben en el ancho across
 * del workspace, y su nombre. Todos los workspaces miden lo mismo. */
static gint
xfspaces_icons_grid_length (Xfspaces *xs,
                            gint      across)
{
  gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;
  gint n, apps = 0, name_w = 0, top = 0, len, size, fit, need;
  gboolean sep = FALSE;        /* algún workspace lleva la línea de las siempre visibles */
  gint count = xfspaces_grid_count (xs);
  gint lines = MAX (1, MIN ((gint) xs->lines, count));
  gint per = MAX (1, (count + lines - 1) / lines);
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  PangoLayout *layout;
  guint st;

  /* la aplicación más numerosa: con un área enorme caben todas */
  for (n = 0; n < count; n++)
    {
      GdkRectangle big = { 0, 0, G_MAXINT / 4, G_MAXINT / 4 };
      gint more;
      GArray *icons = xfspaces_mini_icons (xs, n, &big, &more);

      apps = MAX (apps, (gint) icons->len);
      sep |= xfspaces_mini_icons_sep (icons);
      g_array_unref (icons);
    }
  /* con lugar reservado, como si cada uno tuviera al menos tantas, y la
   * línea de las siempre visibles */
  if (xs->icons_reserve > 0)
    {
      apps = MAX (apps, (gint) xs->icons_reserve);
      sep = TRUE;
    }

  /* el nombre: en un panel horizontal, entero; en uno vertical, lo que
   * quepa en el ancho */
  layout = horizontal
           ? xfspaces_mini_names_prepare (xs, xs->pager, G_MAXINT / 4,
                                          across * lines + (lines - 1), fonts, &form, &scale)
           : xfspaces_mini_names_prepare (xs, xs->pager, across * lines + (lines - 1),
                                          G_MAXINT / 4, fonts, &form, &scale);
  if (layout != NULL)
    {
      /* en línea no ocupa alto: va a la izquierda */
      if (xfspaces_name_place (xs) != NAME_POS_INLINE)
        top = xfspaces_mini_names_height (xs, layout, fonts, form, scale);
      for (n = 0; n < count; n++)
        {
          gint tw;

          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale,
                                     G_MAXINT / (4 * PANGO_SCALE));
          pango_layout_get_pixel_size (layout, &tw, NULL);
          name_w = MAX (name_w, tw + 8);
        }
      for (st = 0; st < N_STYLE_STATES; st++)
        pango_font_description_free (fonts[st]);
      g_object_unref (layout);
    }

  if (horizontal)
    {
      /* alto fijo: tantas filas de íconos como quepan bajo el nombre */
      gint ah = across - top - 2;

      size = MIN (MINI_ICON_MAX, ah);
      fit = MAX (1, (ah + MINI_ICON_GAP) / (MAX (1, size) + MINI_ICON_GAP));
      n = (apps + fit - 1) / fit;
      need = n > 0 ? n * size + (n - 1) * MINI_ICON_GAP + 6 + (sep ? MINI_ICON_SEP : 0) : 0;
      /* el nombre, arriba o abajo de los íconos o a su izquierda */
      len = top > 0 || name_w == 0 ? MAX (across, MAX (need, name_w))
                                   : MAX (across, name_w - 2 + need);
    }
  else
    {
      /* ancho fijo: tantas columnas como quepan, y las filas que hagan
       * falta; con el nombre en línea, en lo que queda a su lado */
      gint aw = across - 2 - (top == 0 && name_w > 0 ? name_w - 2 : 0)
                - (sep ? MINI_ICON_SEP : 0);

      size = MIN (MINI_ICON_MAX, aw);
      fit = MAX (1, (aw + MINI_ICON_GAP) / (MAX (1, size) + MINI_ICON_GAP));
      n = MAX (1, (apps + fit - 1) / fit);
      need = top + n * size + (n - 1) * MINI_ICON_GAP + 4;
      len = MAX (need, across / 2);
    }
  len += 2 * xfspaces_padding (xs);
  return per * len + (per - 1) * xfspaces_mini_gap (xs) + xfspaces_spare_extra (xs);
}


/* Cambió algo de las ventanas o los workspaces. */
static void
xfspaces_mini_changed (GtkWidget *area)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (area), "xfspaces");

  /* en la vista de íconos el tamaño depende de las aplicaciones */
  if (xs != NULL && xs->pager == area && xs->icon_view)
    xfspaces_miniature_size (xs);
  if (xs != NULL && xs->pager == area)
    xfspaces_spare_check (xs);
  gtk_widget_queue_draw (area);
}

/* Las miniaturas se vuelven a dibujar cuando cambia algo de una ventana. */
static void
xfspaces_mini_watch_window (WnckWindow *window,
                            GtkWidget  *area)
{
  static const gchar *signals[] = {
    "geometry-changed", "state-changed", "workspace-changed", "icon-changed" };
  guint i;

  for (i = 0; i < G_N_ELEMENTS (signals); i++)
    g_signal_connect_object (window, signals[i], G_CALLBACK (xfspaces_mini_changed),
                             area, G_CONNECT_SWAPPED);
}

static void
xfspaces_mini_window_opened (WnckScreen *screen,
                             WnckWindow *window,
                             GtkWidget  *area)
{
  xfspaces_mini_watch_window (window, area);
  xfspaces_mini_changed (area);
}

/* Tamaño de las miniaturas: proporcional a la pantalla, como el nativo. */
void
xfspaces_miniature_size (Xfspaces *xs)
{
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);
  gint size = xfce_panel_plugin_get_size (xs->plugin);
  gint n = xfspaces_grid_count (xs);
  gint cols = MAX (1, ((gint) xs->lines + n - 1) / (gint) xs->lines);
  gint extra = xfspaces_spare_extra (xs);
  gdouble ratio = (gdouble) wnck_screen_get_width (xs->screen)
                  / MAX (1, wnck_screen_get_height (xs->screen));

  if (xs->pager == NULL || !GTK_IS_DRAWING_AREA (xs->pager))
    return;

  if (xfspaces_icons_row (xs))
    {
      xfspaces_icons_row_layout (xs);
      return;
    }
  if (xs->icon_view)
    {
      gint lines = MAX (1, MIN ((gint) xs->lines, n));
      gint across = mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL
                    ? gtk_widget_get_allocated_height (xs->pager)
                    : gtk_widget_get_allocated_width (xs->pager);

      if (across <= 1)
        across = size;
      across = (across - (lines - 1)) / lines;
      if (mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
        gtk_widget_set_size_request (xs->pager, xfspaces_icons_grid_length (xs, across), -1);
      else
        gtk_widget_set_size_request (xs->pager, -1, xfspaces_icons_grid_length (xs, across));
      return;
    }
  /* y la separación a los lados de cada uno, a lo largo del panel */
  /* (y, con separadores, el espacio para ellos) */
  if (mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
    {
      /* con el nombre arriba o abajo, la miniatura es lo que queda bajo él */
      gint line = size / xs->lines, band = 0;

      if (xfspaces_name_place (xs) != NAME_POS_INLINE)
        band = xfspaces_names_full_height (xs);
      if (line - band - 2 < MINI_ICON_MIN)
        band = 0;
      gtk_widget_set_size_request (xs->pager, (gint) ((line - band) * ratio * cols)
                                            + 2 * xfspaces_padding (xs) * cols
                                            + (cols - 1) * (xfspaces_mini_gap (xs) - MINI_GAP)
                                            + extra, -1);
    }
  else
    {
      /* (vertical o modo escritorio) con el nombre arriba o abajo, cada
       * workspace se alarga en su franja */
      gint band = xfspaces_name_place (xs) != NAME_POS_INLINE
                  ? xfspaces_names_full_height (xs) : 0;

      gtk_widget_set_size_request (xs->pager, -1, (gint) (size / xs->lines / ratio * cols)
                                                + band * cols
                                                + 2 * xfspaces_padding (xs) * cols
                                                + (cols - 1) * (xfspaces_mini_gap (xs) - MINI_GAP)
                                                + extra);
    }
}

void
xfspaces_build_miniatures (Xfspaces *xs)
{
  static const gchar *screen_signals[] = {
    "window-closed", "window-stacking-changed", "active-window-changed",
    "active-workspace-changed" };
  GList *li;
  guint i;

  /* el layout, como en la vista de botones: para los atajos de teclado */
  xs->layout_token = wnck_screen_try_set_workspace_layout (xs->screen, xs->layout_token,
                                                           xfspaces_icons_row (xs) ? 1 : xs->lines,
                                                           0);

  xs->pager = gtk_drawing_area_new ();
  g_object_set_data (G_OBJECT (xs->pager), "xfspaces", xs);
  gtk_widget_add_events (xs->pager, GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK
                                    | GDK_POINTER_MOTION_MASK | GDK_LEAVE_NOTIFY_MASK
                                    | GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  gtk_widget_set_has_tooltip (xs->pager, TRUE);
  g_signal_connect (xs->pager, "draw", G_CALLBACK (xfspaces_mini_draw), xs);
  g_signal_connect (xs->pager, "button-press-event", G_CALLBACK (xfspaces_mini_press), xs);
  g_signal_connect (xs->pager, "button-release-event", G_CALLBACK (xfspaces_mini_release), xs);
  g_signal_connect (xs->pager, "motion-notify-event", G_CALLBACK (xfspaces_mini_motion), xs);
  g_signal_connect (xs->pager, "leave-notify-event", G_CALLBACK (xfspaces_mini_leave), xs);
  g_signal_connect (xs->pager, "query-tooltip", G_CALLBACK (xfspaces_mini_query_tooltip), xs);
  xfce_panel_plugin_add_action_widget (xs->plugin, xs->pager);

  for (i = 0; i < G_N_ELEMENTS (screen_signals); i++)
    g_signal_connect_object (xs->screen, screen_signals[i], G_CALLBACK (xfspaces_mini_changed),
                             xs->pager, G_CONNECT_SWAPPED);
  g_signal_connect_object (xs->screen, "window-opened",
                           G_CALLBACK (xfspaces_mini_window_opened), xs->pager, 0);
  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    xfspaces_mini_watch_window (li->data, xs->pager);
  for (li = wnck_screen_get_workspaces (xs->screen); li != NULL; li = li->next)
    g_signal_connect_object (li->data, "name-changed", G_CALLBACK (xfspaces_mini_changed),
                             xs->pager, G_CONNECT_SWAPPED);

  gtk_box_pack_start (GTK_BOX (xs->box), xs->pager, FALSE, FALSE, 0);
  xfspaces_miniature_size (xs);
}
