#include "xfspaces-plugin.h"

/* El dibujo de las miniaturas y de la vista de íconos: los colores de cada
 * estado, los fondos, los nombres y el "+". */

/* Los colores de una miniatura en un estado (activo o no): los del tema o,
 * con el estilo personalizado, los elegidos en la pestaña Estilo. */
typedef struct
{
  GdkRGBA fill;        /* el workspace (opaco) */
  GdkRGBA hover;       /* el workspace con el mouse encima (opaco) */
  GdkRGBA text;        /* el nombre y los bordes de las ventanas (opaco) */
  GdkRGBA tint;        /* capa sobre el fondo de pantalla */
  GdkRGBA hover_tint;  /* y otra más con el mouse encima */
  GdkRGBA border;      /* el borde del activo */
} XfspacesMiniColors;


static const gchar *
xfspaces_custom (Xfspaces *xs,
                 guint     st,
                 guint     at,
                 GdkRGBA  *color)
{
  const gchar *value = xs->custom_style ? xs->style[st][at] : NULL;

  if (value == NULL || *value == '\0' || (color != NULL && !gdk_rgba_parse (color, value)))
    return NULL;
  return value;
}

static void
xfspaces_mini_colors (Xfspaces            *xs,
                      guint                st,
                      const GdkRGBA       *panel,
                      const GdkRGBA       *fg,
                      const GdkRGBA       *selected,
                      XfspacesMiniColors  *c)
{
  gboolean active = st == STYLE_ACTIVE;
  GdkRGBA bg, hover, color;
  gboolean has_bg = xfspaces_custom (xs, st, STYLE_BACKGROUND, &bg) != NULL;
  gboolean has_hover = xfspaces_custom (xs, st, STYLE_HOVER, &hover) != NULL;
  gboolean has_color = xfspaces_custom (xs, st, STYLE_COLOR, &color) != NULL;

  /* el workspace: un poco distinto del panel; el activo, con el color de
   * selección del tema; o el fondo elegido, sobre el panel */
  c->fill = has_bg ? xfspaces_over (&bg, panel)
                   : active ? xfspaces_mix (panel, selected, 0.5) : xfspaces_mix (panel, fg, 0.08);
  c->text = has_color ? xfspaces_over (&color, &c->fill) : *fg;

  /* con el mouse encima: el elegido; si no, con estilo personalizado, uno
   * calculado para que el nombre se siga leyendo; con el del tema, más claro
   * hacia la letra */
  if (has_hover)
    c->hover = xfspaces_over (&hover, panel);
  else if (has_bg || has_color)
    c->hover = xfspaces_auto_hover (&c->fill, &c->text);
  else
    c->hover = xfspaces_mix (&c->fill, fg, 0.15);

  /* sobre el fondo de pantalla: el fondo elegido como capa (con su
   * transparencia); sin él, los inactivos se atenúan hacia el panel */
  if (has_bg)
    c->tint = bg;
  else
    {
      c->tint = *panel;
      c->tint.alpha = active ? 0 : 0.3;
    }
  if (has_hover)
    c->hover_tint = hover;
  else
    {
      c->hover_tint = c->text;
      c->hover_tint.alpha = 0.15;
    }

  /* el borde del activo: el color de selección o, con un fondo elegido, ese
   * fondo sin transparencia */
  c->border = *selected;
  if (has_bg)
    {
      c->border = bg;
      c->border.alpha = 1;
    }
}

/* El nombre del workspace dentro de su miniatura, centrado y sobre una franja
 * del color del workspace para que se lea encima de las ventanas. Todas las
 * miniaturas usan la misma forma: el texto completo con la letra del panel o
 * más chica; si no cabe, solo el número (con la numeración activa) o el
 * nombre acortado; si nada cabe, ninguno. */

/* Prepara el layout con el nombre del workspace n en esa forma y escala, con
 * la letra de su estado (fonts[STYLE_ACTIVE] o fonts[STYLE_INACTIVE]). */
void
xfspaces_mini_name_layout (Xfspaces                    *xs,
                           PangoLayout                 *layout,
                           PangoFontDescription *const *fonts,
                           gint                         n,
                           XfspacesNameForm             form,
                           gdouble                      scale,
                           gint                         max_w)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  const gchar *name = workspace != NULL ? wnck_workspace_get_name (workspace) : NULL;
  gboolean active = workspace != NULL && workspace == wnck_screen_get_active_workspace (xs->screen);
  PangoFontDescription *font = pango_font_description_copy (fonts[active ? STYLE_ACTIVE
                                                                         : STYLE_INACTIVE]);
  gint base_size = pango_font_description_get_size (font);
  gchar *text;

  if (form == NAME_NUMBER || name == NULL || *name == '\0')
    text = g_strdup_printf ("%d", n + 1);
  else if (xs->numbering && !xfspaces_name_is_number (name, n))
    text = g_strdup_printf ("%d - %s", n + 1, name);
  else
    text = g_strdup (name);

  if (base_size <= 0)
    base_size = 10 * PANGO_SCALE;
  if (pango_font_description_get_size_is_absolute (font))
    pango_font_description_set_absolute_size (font, base_size * scale);
  else
    pango_font_description_set_size (font, (gint) (base_size * scale));
  pango_layout_set_font_description (layout, font);
  pango_layout_set_text (layout, text, -1);
  pango_layout_set_width (layout, form == NAME_SHORT ? max_w * PANGO_SCALE : -1);
  pango_layout_set_ellipsize (layout, form == NAME_SHORT ? PANGO_ELLIPSIZE_END
                                                         : PANGO_ELLIPSIZE_NONE);
  pango_font_description_free (font);
  g_free (text);
}

/* Busca la forma y la escala en que caben todos los nombres en miniaturas de
 * max_w × max_h. FALSE si ninguna. */
static gboolean
xfspaces_mini_name_fit (Xfspaces                    *xs,
                        PangoLayout                 *layout,
                        PangoFontDescription *const *fonts,
                        gint              max_w,
                        gint              max_h,
                        XfspacesNameForm *form,
                        gdouble          *scale)
{
  /* sin el nombre, solo el número */
  XfspacesNameForm forms[2] = { xs->mini_names ? NAME_FULL : NAME_NUMBER,
                                xs->numbering ? NAME_NUMBER : NAME_SHORT };
  gint count = wnck_screen_get_workspace_count (xs->screen);
  gint f, i, n, tw, th;

  if (max_w < 6 || max_h < 6)
    return FALSE;
  /* acortados solo si así se leen y se distinguen; si no, el número */
  if (forms[1] == NAME_SHORT
      && !xfspaces_short_fits (xs, layout, fonts,
                               name_scales[G_N_ELEMENTS (name_scales) - 1], max_w))
    forms[1] = NAME_NUMBER;
  for (f = 0; f < 2; f++)
    for (i = 0; i < (gint) G_N_ELEMENTS (name_scales); i++)
      {
        /* acortado solo con la letra más chica y si se alcanzan a ver unas letras */
        if (forms[f] == NAME_SHORT && i + 1 < (gint) G_N_ELEMENTS (name_scales))
          continue;
        for (n = 0; n < count; n++)
          {
            xfspaces_mini_name_layout (xs, layout, fonts, n, forms[f], name_scales[i], max_w);
            pango_layout_get_pixel_size (layout, &tw, &th);
            if (tw > max_w || th > max_h)
              break;
          }
        if (n == count)
          {
            *form = forms[f];
            *scale = name_scales[i];
            return TRUE;
          }
      }
  return FALSE;
}

/* Centrado (encima de la miniatura), arriba, abajo o a la izquierda (de los
 * íconos). */
typedef enum { NAME_AT_CENTER, NAME_AT_TOP, NAME_AT_BOTTOM, NAME_AT_LEFT } XfspacesNamePlace;

static void
xfspaces_mini_draw_name (cairo_t            *cr,
                         PangoLayout        *layout,
                         const GdkRectangle *r,
                         XfspacesNamePlace   place,
                         const GdkRGBA      *fill,
                         const GdkRGBA      *fg)
{
  gint tw, th, x, y;

  pango_layout_get_pixel_size (layout, &tw, &th);
  x = place == NAME_AT_LEFT ? r->x + 4 : r->x + (r->width - tw) / 2;
  y = place == NAME_AT_TOP ? r->y + 1
      : place == NAME_AT_BOTTOM ? r->y + r->height - th - 1
      : r->y + (r->height - th) / 2;
  xfspaces_cairo_color (cr, fill, 0.75);
  cairo_rectangle (cr, x - 2, y, tw + 4, th);
  cairo_fill (cr);
  gdk_cairo_set_source_rgba (cr, fg);
  cairo_move_to (cr, x, y);
  pango_cairo_show_layout (cr, layout);
}

static gint xfspaces_mini_names_left (Xfspaces *xs, PangoLayout *layout,
                                      PangoFontDescription *const *fonts,
                                      XfspacesNameForm form, gdouble scale);

gboolean
xfspaces_mini_draw (GtkWidget *area,
                    cairo_t   *cr,
                    Xfspaces  *xs)
{
  GtkStyleContext *ctx = gtk_widget_get_style_context (GTK_WIDGET (xs->plugin));
  GtkWidget *toplevel = gtk_widget_get_toplevel (area);
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  WnckWindow *active_window = wnck_screen_get_active_window (xs->screen);
  gint w = gtk_widget_get_allocated_width (area);
  gint h = gtk_widget_get_allocated_height (area);
  gint n, count = wnck_screen_get_workspace_count (xs->screen);
  GdkRGBA fg, panel = { 0.2, 0.2, 0.2, 1 }, selected, *bg;
  GList *stacked = wnck_screen_get_windows_stacked (xs->screen), *li;
  PangoLayout *layout = NULL;
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  guint st;

  /* colores del panel y del tema */
  gtk_style_context_get_color (ctx, gtk_style_context_get_state (ctx), &fg);
  if (gtk_widget_is_toplevel (toplevel))
    {
      GtkStyleContext *top = gtk_widget_get_style_context (toplevel);

      gtk_style_context_get (top, gtk_style_context_get_state (top),
                             GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &bg, NULL);
      panel = *bg;
      panel.alpha = 1;
      gdk_rgba_free (bg);
    }
  if (!gtk_style_context_lookup_color (gtk_widget_get_style_context (area),
                                       "theme_selected_bg_color", &selected))
    selected = xfspaces_mix (&panel, &fg, 0.4);
  fg.alpha = 1;

  /* los nombres: la misma forma en todas las miniaturas; arriba o abajo, en
   * una franja del alto del más alto */
  xs->name_place = xfspaces_name_place (xs);
  layout = xfspaces_mini_names_prepare (xs, area, w, h, fonts, &form, &scale);
  xs->name_band = layout != NULL && xs->name_place != NAME_POS_INLINE
                  ? xfspaces_mini_names_height (xs, layout, fonts, form, scale) : 0;
  xs->name_left = layout != NULL && xs->mini_icons && xs->name_place == NAME_POS_INLINE
                  ? xfspaces_mini_names_left (xs, layout, fonts, form, scale) : 0;

  for (n = 0; n < count + (xs->spare >= count ? 1 : 0); n++)
    {
      /* el "+" (n == count) no es un workspace */
      WnckWorkspace *workspace = n < count ? wnck_screen_get_workspace (xs->screen, n) : NULL;
      gboolean is_active = workspace != NULL && workspace == active;
      gboolean hover = n == xs->hover_ws;
      XfspacesMiniColors c;
      GdkRectangle r, in, wr, content;
      GdkRGBA fill, win_fill;
      gboolean marked = FALSE;

      xfspaces_mini_rect (xs, w, h, n, &r);
      if (r.width <= 0 || r.height <= 0)
        continue;
      /* r: todo el workspace; in: sin la separación, para su contenido;
       * content: sin la franja del nombre, para las ventanas */
      xfspaces_mini_inner (xs, &r, &in);
      xfspaces_mini_content (xs, &in, &content);

      xfspaces_mini_colors (xs, is_active ? STYLE_ACTIVE : STYLE_INACTIVE,
                            &panel, &fg, &selected, &c);
      fill = hover ? c.hover : c.fill;
      gdk_cairo_set_source_rgba (cr, &fill);
      cairo_rectangle (cr, r.x, r.y, r.width, r.height);
      cairo_fill (cr);
      if (n == xs->spare)
        {
          /* el vacío: solo el "+", y el borde si es el activo */
          xfspaces_draw_plus (cr, &r, &c.text);
          if (is_active)
            {
              gdk_cairo_set_source_rgba (cr, &c.border);
              cairo_set_line_width (cr, 1);
              cairo_rectangle (cr, r.x + 0.5, r.y + 0.5, r.width - 1, r.height - 1);
              cairo_stroke (cr);
            }
          continue;
        }
      if (xs->mini_wallpaper)
        {
          /* el fondo de pantalla, teñido con su capa (la del mouse encima, si
           * está) */
          cairo_set_source_surface (cr, xfspaces_bg_surface (xs, n, content.width,
                                                             content.height,
                                                             gtk_widget_get_scale_factor (area)),
                                    content.x, content.y);
          cairo_rectangle (cr, content.x, content.y, content.width, content.height);
          cairo_fill (cr);
          gdk_cairo_set_source_rgba (cr, &c.tint);
          cairo_rectangle (cr, r.x, r.y, r.width, r.height);
          cairo_fill (cr);
          if (hover)
            {
              gdk_cairo_set_source_rgba (cr, &c.hover_tint);
              cairo_rectangle (cr, r.x, r.y, r.width, r.height);
              cairo_fill (cr);
            }
        }

      cairo_save (cr);
      cairo_rectangle (cr, r.x, r.y, r.width, r.height);
      cairo_clip (cr);
      win_fill = xfspaces_mix (&fill, &c.text, 0.25);
      if (xs->mini_icons)
        marked = xfspaces_mini_draw_icons (xs, cr, area, n, &in, &fill, &c.text);
      else for (li = stacked; li != NULL; li = li->next)
        if (xfspaces_mini_shows (li->data, workspace)
            && !(xs->dragging && li->data == xs->press_window))
          {
            GdkRGBA f = li->data == active_window ? xfspaces_mix (&fill, &selected, 0.7)
                                                  : win_fill;

            /* con fondo de pantalla, las ventanas dejan verlo un poco */
            if (xs->mini_wallpaper)
              f.alpha = 0.6;
            xfspaces_mini_window_rect (xs, li->data, &content, &wr);
            xfspaces_mini_draw_window (cr, li->data, &wr, &f, &c.text);
          }
      if (layout != NULL)
        {
          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, in.width - 4);
          xfspaces_mini_draw_name (cr, layout, &in,
                                   xs->name_place == NAME_POS_TOP ? NAME_AT_TOP
                                   : xs->name_place == NAME_POS_BOTTOM ? NAME_AT_BOTTOM
                                   : xs->mini_icons ? NAME_AT_LEFT : NAME_AT_CENTER,
                                   &fill, &c.text);
        }
      cairo_restore (cr);

      if (is_active)
        {
          /* sobre el fondo de pantalla, el borde más grueso para que se note */
          gint lw = xs->mini_wallpaper && r.width > 8 && r.height > 8 ? 2 : 1;

          gdk_cairo_set_source_rgba (cr, &c.border);
          cairo_set_line_width (cr, lw);
          cairo_rectangle (cr, r.x + lw / 2.0, r.y + lw / 2.0, r.width - lw, r.height - lw);
          cairo_stroke (cr);
        }
      /* el aviso del workspace, si no quedó en el ícono de su aplicación
       * (puede estar oculta, minimizada, o en el "+N") */
      else if (!marked && xfspaces_workspace_attention (xs, workspace))
        xfspaces_draw_attention (cr, area, &r, &fill);
    }

  /* los separadores: entre cada workspace y el siguiente de su línea, en el
   * medio del espacio entre ellos, más cortos que el panel */
  if (xs->separators)
    {
      gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;
      GdkRGBA line = fg;

      line.alpha = SEPARATOR_ALPHA;
      gdk_cairo_set_source_rgba (cr, &line);
      cairo_set_line_width (cr, 1);
      for (n = 0; n + 1 < count; n++)
        {
          GdkRectangle a, b;

          xfspaces_mini_rect (xs, w, h, n, &a);
          xfspaces_mini_rect (xs, w, h, n + 1, &b);
          if (horizontal && a.y == b.y && b.x > a.x + a.width)
            {
              gdouble x = (a.x + a.width + b.x) / 2.0;

              x = floor (x) + 0.5;
              cairo_move_to (cr, x, a.y + SEPARATOR_MARGIN);
              cairo_line_to (cr, x, a.y + a.height - SEPARATOR_MARGIN);
            }
          else if (!horizontal && a.x == b.x && b.y > a.y + a.height)
            {
              gdouble y = floor ((a.y + a.height + b.y) / 2.0) + 0.5;

              cairo_move_to (cr, a.x + SEPARATOR_MARGIN, y);
              cairo_line_to (cr, a.x + a.width - SEPARATOR_MARGIN, y);
            }
        }
      cairo_stroke (cr);
    }

  /* la ventana arrastrada, bajo el puntero */
  if (xs->dragging && xs->press_window != NULL && xs->press_ws >= 0)
    {
      GdkRectangle r, wr;
      GdkRGBA f = xfspaces_mix (&panel, &selected, 0.7);

      xfspaces_mini_rect (xs, w, h, xs->press_ws, &wr);
      xfspaces_mini_inner (xs, &wr, &r);
      xfspaces_mini_content (xs, &r, &r);
      if (xs->mini_icons)
        wr.width = wr.height = 16;    /* el ícono */
      else
        xfspaces_mini_window_rect (xs, xs->press_window, &r, &wr);
      wr.x = (gint) xs->drag_x - wr.width / 2;
      wr.y = (gint) xs->drag_y - wr.height / 2;
      cairo_push_group (cr);
      if (xs->mini_icons)
        xfspaces_draw_window_icon (cr, xs->press_window, &wr, gtk_widget_get_scale_factor (area));
      else
        xfspaces_mini_draw_window (cr, xs->press_window, &wr, &f, &fg);
      cairo_pop_group_to_source (cr);
      cairo_paint_with_alpha (cr, 0.75);
    }
  g_clear_object (&layout);
  for (st = 0; st < N_STYLE_STATES; st++)
    if (fonts[st] != NULL)
      pango_font_description_free (fonts[st]);
  return TRUE;
}

void
xfspaces_mini_set_hover (Xfspaces *xs,
                         gint      n)
{
  if (xs->hover_ws != n)
    {
      xs->hover_ws = n;
      gtk_widget_queue_draw (xs->pager);
    }
}

/* Termina el clic o el arrastre (también si el selector se reconstruye). */
void
xfspaces_mini_reset (Xfspaces *xs)
{
  if (xs->dragging || xs->ws_dragging)
    {
      xfce_panel_plugin_block_autohide (xs->plugin, FALSE);
      if (xs->pager != NULL && gtk_widget_get_window (xs->pager) != NULL)
        gdk_window_set_cursor (gtk_widget_get_window (xs->pager), NULL);
    }
  if (xs->press_window != NULL)
    g_object_remove_weak_pointer (G_OBJECT (xs->press_window), (gpointer *) &xs->press_window);
  xs->press_window = NULL;
  xs->press_ws = -1;
  xs->dragging = FALSE;
  xs->ws_dragging = FALSE;
}

/* Prepara los nombres de las miniaturas en un área de w × h: la letra de
 * cada estado en fonts y la forma y escala en que caben todos. NULL si no se
 * muestran o no caben; si no, el layout y fonts los libera quien llama. */
PangoLayout *
xfspaces_mini_names_prepare (Xfspaces              *xs,
                             GtkWidget             *area,
                             gint                   w,
                             gint                   h,
                             PangoFontDescription **fonts,
                             XfspacesNameForm      *form,
                             gdouble               *scale)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);
  PangoLayout *layout;
  GdkRectangle r;
  gint max_w, max_h;
  guint st;

  if ((!xs->mini_names && !xs->numbering) || count <= 0)
    return NULL;

  layout = gtk_widget_create_pango_layout (area, NULL);
  xfspaces_state_fonts (xs, layout, fonts);

  if (xfspaces_icons_row (xs))
    {
      /* en una fila cada workspace se ensancha: solo cuenta el alto */
      max_w = G_MAXINT / (4 * PANGO_SCALE);
      max_h = h - 2;
    }
  else
    {
      GdkRectangle outer;

      xfspaces_mini_rect (xs, w, h, 0, &outer);
      xfspaces_mini_inner (xs, &outer, &r);
      max_w = r.width - 4;
      max_h = r.height - 2;
    }
  /* arriba o abajo, el nombre deja lugar para los íconos o las ventanas (en
   * línea van al lado o debajo) */
  if (xfspaces_name_place (xs) != NAME_POS_INLINE)
    max_h -= MINI_ICON_MIN + 2;
  /* en línea en un panel vertical, el nombre deja a su lado una columna de
   * íconos de NAME_AUTO_ROOM píxeles y su margen (en uno horizontal el
   * workspace se alarga) */
  else if (xs->mini_icons && xfspaces_orientation (xs) == GTK_ORIENTATION_VERTICAL)
    max_w -= NAME_AUTO_ROOM + 4;

  if (!xfspaces_mini_name_fit (xs, layout, fonts, max_w, max_h, form, scale))
    {
      for (st = 0; st < N_STYLE_STATES; st++)
        g_clear_pointer (&fonts[st], pango_font_description_free);
      g_clear_object (&layout);
    }
  return layout;
}

/* El alto que ocupan los nombres sobre los íconos. */
gint
xfspaces_mini_names_height (Xfspaces                    *xs,
                            PangoLayout                 *layout,
                            PangoFontDescription *const *fonts,
                            XfspacesNameForm             form,
                            gdouble                      scale)
{
  gint n, th, top = 0, count = wnck_screen_get_workspace_count (xs->screen);

  for (n = 0; n < count; n++)
    {
      xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
      pango_layout_get_pixel_size (layout, NULL, &th);
      top = MAX (top, th + 1);
    }
  return top;
}

/* Íconos en cuadrícula con el nombre en línea: el ancho que ocupan los
 * nombres a la izquierda (el del más largo, con su margen). */
static gint
xfspaces_mini_names_left (Xfspaces                    *xs,
                          PangoLayout                 *layout,
                          PangoFontDescription *const *fonts,
                          XfspacesNameForm             form,
                          gdouble                      scale)
{
  gint n, tw, left = 0, count = wnck_screen_get_workspace_count (xs->screen);

  for (n = 0; n < count; n++)
    {
      xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
      pango_layout_get_pixel_size (layout, &tw, NULL);
      left = MAX (left, tw + 6);
    }
  return left;
}
