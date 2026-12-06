#include "xfspaces-plugin.h"

/* Lo que se ve dentro de cada workspace: las ventanas a escala (miniaturas)
 * o un ícono por aplicación (vista de íconos).
 *
 * Un ícono por aplicación en cada workspace, en filas centradas, en el orden
 * en que se abrieron (así no saltan al cambiar de ventana). Cada ícono
 * representa la ventana de más arriba de su aplicación. Las siempre visibles
 * (en todos los workspaces) se pueden ocultar: si no, salen en todos. Si no
 * caben, el último lugar muestra "+N". */

/* El lugar de la aplicación (key) con ventanas siempre visibles o no, o -1. */
static gint
xfspaces_mini_icon_find (GArray    *icons,
                         GPtrArray *keys,
                         gpointer   key,
                         gboolean   pinned)
{
  guint i;

  for (i = 0; i < keys->len; i++)
    if (keys->pdata[i] == key && g_array_index (icons, XfspacesMiniIcon, i).pinned == pinned)
      return i;
  return -1;
}

/* ¿Lleva línea antes de las siempre visibles algún ícono de la lista? */
gboolean
xfspaces_mini_icons_sep (GArray *icons)
{
  guint i;

  for (i = 0; i < icons->len; i++)
    if (g_array_index (icons, XfspacesMiniIcon, i).sep_before)
      return TRUE;
  return FALSE;
}

/* ¿Lleva ícono la ventana en ese workspace? Como en las miniaturas, salvo
 * que, si se pide, también las minimizadas, y sin las siempre visibles si se
 * pide. */
static gboolean
xfspaces_icon_shows (Xfspaces      *xs,
                     WnckWindow    *window,
                     WnckWorkspace *workspace)
{
  WnckWindowType type = wnck_window_get_window_type (window);

  if (type == WNCK_WINDOW_DESKTOP || type == WNCK_WINDOW_DOCK
      || wnck_window_is_skip_pager (window)
      || (xs->hide_pinned && wnck_window_is_pinned (window)))
    return FALSE;
  return xs->hide_minimized ? wnck_window_is_visible_on_workspace (window, workspace)
                            : wnck_window_is_on_workspace (window, workspace);
}

/* Los íconos del workspace n, centrados en area (lo que deja su nombre).
 * Primero las aplicaciones del workspace y, tras una línea, las siempre
 * visibles (una aplicación con ventanas de las dos clases tiene dos íconos).
 * *more: cuántas aplicaciones quedaron fuera. */
GArray *
xfspaces_mini_icons (Xfspaces           *xs,
                     gint                n,
                     const GdkRectangle *area,
                     gint               *more)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  WnckWindow *active_window = wnck_screen_get_active_window (xs->screen);
  GArray *icons = g_array_new (FALSE, TRUE, sizeof (XfspacesMiniIcon));
  GPtrArray *groups = g_ptr_array_new ();     /* la clave de cada aplicación */
  GList *li;
  gint aw = area->width, ah = area->height;
  gint size = MINI_ICON_MIN, per = 1, lines, shown = 0, count, i, used_w, used_h, x0, y0;
  gint sep = -1, line = -1, sep_w = 0, attempt;

  *more = 0;
  if (workspace == NULL)
    goto out;

  /* las aplicaciones, en el orden en que se abrieron */
  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    if (xfspaces_icon_shows (xs, li->data, workspace))
      {
        gpointer key = wnck_window_get_class_group (li->data);

        gboolean pinned = wnck_window_is_pinned (li->data);

        if (key == NULL)
          key = li->data;
        if (xfspaces_mini_icon_find (icons, groups, key, pinned) < 0)
          {
            XfspacesMiniIcon icon = { NULL, { 0, 0, 0, 0 }, FALSE, TRUE, FALSE, pinned, FALSE };

            g_ptr_array_add (groups, key);
            g_array_append_val (icons, icon);
          }
      }
  /* cada una con su ventana de más arriba, prefiriendo las no minimizadas */
  for (li = wnck_screen_get_windows_stacked (xs->screen); li != NULL; li = li->next)
    if (xfspaces_icon_shows (xs, li->data, workspace))
      {
        gpointer key = wnck_window_get_class_group (li->data);
        gboolean minimized = wnck_window_is_minimized (li->data);
        gint idx;

        if (key == NULL)
          key = li->data;
        idx = xfspaces_mini_icon_find (icons, groups, key, wnck_window_is_pinned (li->data));
        if (idx >= 0)
          {
            XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, idx);

            if (icon->window == NULL || !minimized || icon->minimized)
              icon->window = li->data;
            icon->minimized &= minimized;
            icon->active |= li->data == active_window;
            icon->attention |= xfspaces_window_attention (xs, li->data);
          }
      }

  /* las siempre visibles al final, en el mismo orden */
  {
    GArray *sorted = g_array_sized_new (FALSE, TRUE, sizeof (XfspacesMiniIcon), icons->len);
    gint pass;

    for (pass = 0; pass < 2; pass++)
      for (i = 0; i < (gint) icons->len; i++)
        if (g_array_index (icons, XfspacesMiniIcon, i).pinned == (pass == 1))
          {
            if (pass == 1 && sep < 0)
              sep = sorted->len;
            g_array_append_val (sorted, g_array_index (icons, XfspacesMiniIcon, i));
          }
    g_array_unref (icons);
    icons = sorted;
    if (sep == 0)
      sep = -1;                 /* solo siempre visibles: sin línea */
  }

  count = icons->len;
  if (count == 0 || MIN (MINI_ICON_MAX, MIN (ah, aw)) < MINI_ICON_MIN)
    {
      g_array_set_size (icons, 0);
      *more = count;
      goto out;
    }
  /* primero sin el espacio de la línea; si ella queda en medio de una fila
   * y así no cabe, de nuevo con él */
  for (attempt = 0; attempt < 2; attempt++)
    {
      gint w = aw - (attempt > 0 ? MINI_ICON_SEP : 0), cells;

      if (MIN (MINI_ICON_MAX, MIN (ah, w)) < MINI_ICON_MIN)
        break;                  /* sin el espacio de la línea no caben: queda como estaba */
      /* el tamaño más grande con el que caben todos, sin bajar del mínimo */
      for (size = MIN (MINI_ICON_MAX, MIN (ah, w)); size > MINI_ICON_MIN; size--)
        {
          per = MAX (1, (w + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
          lines = MAX (1, (ah + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
          if (per * lines >= count)
            break;
        }
      per = MAX (1, (w + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
      lines = MAX (1, (ah + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
      shown = per * lines >= count ? count : per * lines - 1;
      cells = shown + (shown < count ? 1 : 0);
      /* el "+N" no es una aplicación: si las siempre visibles quedaron en
       * él, no hay línea; tampoco si empiezan una fila (allí no separa nada) */
      line = sep > 0 && sep < shown && sep % MIN (per, cells) != 0 ? sep : -1;
      sep_w = line > 0 ? MINI_ICON_SEP : 0;
      if (sep_w == 0 || attempt > 0
          || MIN (per, cells) * (size + MINI_ICON_GAP) - MINI_ICON_GAP + sep_w <= aw)
        break;
    }
  *more = count - shown;
  g_array_set_size (icons, shown + (*more > 0 ? 1 : 0));
  if (*more > 0)
    {
      g_array_index (icons, XfspacesMiniIcon, shown).window = NULL;
      g_array_index (icons, XfspacesMiniIcon, shown).minimized = FALSE;
      g_array_index (icons, XfspacesMiniIcon, shown).attention = FALSE;
      g_array_index (icons, XfspacesMiniIcon, shown).pinned = FALSE;
    }
  count = icons->len;
  sep = line;
  if (sep > 0)
    g_array_index (icons, XfspacesMiniIcon, sep).sep_before = TRUE;

  /* el bloque, centrado en lo que queda bajo el nombre */
  lines = (count + per - 1) / per;
  per = MIN (per, count);
  used_w = per * size + (per - 1) * MINI_ICON_GAP + sep_w;
  used_h = lines * size + (lines - 1) * MINI_ICON_GAP;
  x0 = area->x + (area->width - used_w) / 2;
  y0 = area->y + (ah - used_h) / 2;
  for (i = 0; i < count; i++)
    {
      GdkRectangle *r = &g_array_index (icons, XfspacesMiniIcon, i).r;

      r->x = x0 + (i % per) * (size + MINI_ICON_GAP);
      /* tras la línea, en su fila */
      if (sep > 0 && i >= sep && i / per == sep / per)
        r->x += sep_w;
      r->y = y0 + (i / per) * (size + MINI_ICON_GAP);
      r->width = r->height = size;
    }

out:
  g_ptr_array_unref (groups);
  return icons;
}


/* Dónde van los íconos en la miniatura ws del workspace n: con el nombre en
 * línea, a su derecha; si no, bajo él o sobre él. */
void
xfspaces_mini_icon_area (Xfspaces           *xs,
                         gint                n,
                         const GdkRectangle *ws,
                         GdkRectangle       *area)
{
  gint left = 0, top = 0, bottom = 0;

  if (xs->name_place == NAME_POS_INLINE)
    {
      if (!xfspaces_icons_row (xs))
        left = xs->name_left;
      else if (xs->row_left != NULL && (guint) n < xs->row_left->len)
        left = g_array_index (xs->row_left, gint, n);
    }
  else if (xs->name_place == NAME_POS_BOTTOM)
    bottom = xs->name_band;
  else
    top = xs->name_band;
  area->x = ws->x + left + 1;
  area->y = ws->y + top + 1;
  area->width = ws->width - left - 2;
  area->height = ws->height - top - bottom - 2;
}

/* Lo que queda para las ventanas en la miniatura ws, sin la franja del
 * nombre (si va arriba o abajo). */
void
xfspaces_mini_content (Xfspaces           *xs,
                       const GdkRectangle *ws,
                       GdkRectangle       *content)
{
  gint band = MIN (xs->name_band, ws->height - 1);

  *content = *ws;
  if (xs->mini_icons || band <= 0)
    return;
  content->height -= band;
  if (xs->name_place == NAME_POS_TOP)
    content->y += band;
}

/* El ícono de la ventana en r, nítido también con escala de pantalla. */
void
xfspaces_draw_window_icon (cairo_t            *cr,
                           WnckWindow         *window,
                           const GdkRectangle *r,
                           gint                scale)
{
  gint px = r->width * scale;
  GdkPixbuf *icon = px > 16 ? wnck_window_get_icon (window) : wnck_window_get_mini_icon (window);
  GdkPixbuf *scaled;

  if (icon == NULL)
    return;
  scaled = gdk_pixbuf_get_width (icon) == px && gdk_pixbuf_get_height (icon) == px
           ? g_object_ref (icon) : gdk_pixbuf_scale_simple (icon, px, px, GDK_INTERP_BILINEAR);
  cairo_save (cr);
  cairo_translate (cr, r->x, r->y);
  cairo_scale (cr, 1.0 / scale, 1.0 / scale);
  gdk_cairo_set_source_pixbuf (cr, scaled, 0, 0);
  cairo_paint (cr);
  cairo_restore (cr);
  g_object_unref (scaled);
}


/* La marca de las siempre visibles: una esquina abajo a la izquierda del
 * ícono, del color de la letra, con un borde del color de lo que tapa para
 * que se distinga sobre cualquier ícono. */
static void
xfspaces_draw_pinned_mark (cairo_t            *cr,
                           const GdkRectangle *r,
                           const GdkRGBA      *under,
                           const GdkRGBA      *color)
{
  gdouble k = r->width >= 20 ? 7 : 6;
  gdouble x = r->x, y = r->y + r->height;

  cairo_save (cr);
  cairo_new_path (cr);
  cairo_move_to (cr, x - 1, y - k - 1.5);
  cairo_line_to (cr, x - 1, y + 1);
  cairo_line_to (cr, x + k + 1.5, y + 1);
  cairo_close_path (cr);
  gdk_cairo_set_source_rgba (cr, under);
  cairo_fill (cr);
  cairo_move_to (cr, x, y - k);
  cairo_line_to (cr, x, y);
  cairo_line_to (cr, x + k, y);
  cairo_close_path (cr);
  gdk_cairo_set_source_rgba (cr, color);
  cairo_fill (cr);
  cairo_restore (cr);
}

/* ¿Marcó el aviso en alguno de los íconos? */
gboolean
xfspaces_mini_draw_icons (Xfspaces           *xs,
                          cairo_t            *cr,
                          GtkWidget          *area,
                          gint                n,
                          const GdkRectangle *ws,
                          const GdkRGBA      *fill,
                          const GdkRGBA      *text)
{
  gint more, scale = gtk_widget_get_scale_factor (area);
  GdkRectangle inner;
  GArray *icons;
  gboolean marked = FALSE;

  xfspaces_mini_icon_area (xs, n, ws, &inner);
  icons = xfspaces_mini_icons (xs, n, &inner, &more);
  guint i;

  for (i = 0; i < icons->len; i++)
    {
      XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);
      GdkRectangle *r = &icon->r;

      if (icon->window == NULL)
        {
          /* "+N", lo más grande que quepa en el lugar de un ícono */
          PangoLayout *layout = gtk_widget_create_pango_layout (area, NULL);
          PangoFontDescription *font = pango_font_description_copy (
            pango_context_get_font_description (pango_layout_get_context (layout)));
          gchar *label = g_strdup_printf ("+%d", more);
          gint tw, th, px;

          for (px = r->height; px >= 5; px--)
            {
              pango_font_description_set_absolute_size (font, px * PANGO_SCALE);
              pango_layout_set_font_description (layout, font);
              pango_layout_set_text (layout, label, -1);
              pango_layout_get_pixel_size (layout, &tw, &th);
              if (tw <= r->width + MINI_ICON_GAP && th <= r->height + MINI_ICON_GAP)
                break;
            }
          gdk_cairo_set_source_rgba (cr, text);
          cairo_move_to (cr, r->x + (r->width - tw) / 2.0, r->y + (r->height - th) / 2.0);
          pango_cairo_show_layout (cr, layout);
          g_free (label);
          pango_font_description_free (font);
          g_object_unref (layout);
          continue;
        }
      if (icon->sep_before)
        {
          /* la línea antes de las siempre visibles, en el medio del espacio */
          gdouble x = floor (r->x - (MINI_ICON_SEP + MINI_ICON_GAP) / 2.0) + 0.5;

          xfspaces_cairo_color (cr, text, 0.4);
          cairo_set_line_width (cr, 1);
          cairo_move_to (cr, x, r->y + 1);
          cairo_line_to (cr, x, r->y + r->height - 1);
          cairo_stroke (cr);
        }
      if (icon->window == xs->press_window && xs->dragging)
        continue;
      if (icon->active)
        {
          /* la aplicación activa: un fondo hacia el color de la letra (el de
           * selección no se notaría en el workspace activo) */
          GdkRGBA hl = xfspaces_mix (fill, text, 0.35);

          gdk_cairo_set_source_rgba (cr, &hl);
          cairo_rectangle (cr, r->x - 1, r->y - 1, r->width + 2, r->height + 2);
          cairo_fill (cr);
        }
      if (icon->minimized)
        {
          /* minimizada: atenuada */
          cairo_push_group (cr);
          xfspaces_draw_window_icon (cr, icon->window, r, scale);
          cairo_pop_group_to_source (cr);
          cairo_paint_with_alpha (cr, MINIMIZED_ALPHA);
        }
      else
        xfspaces_draw_window_icon (cr, icon->window, r, scale);
      if (icon->pinned && r->width >= PINNED_MARK_MIN)
        xfspaces_draw_pinned_mark (cr, r, fill, text);
      if (icon->attention)
        {
          GdkRectangle corner = { r->x + 2, r->y - 2, r->width, r->height };

          xfspaces_draw_attention (cr, area, &corner, fill);
          marked = TRUE;
        }
    }
  g_array_unref (icons);
  return marked;
}

/* La ventana de arriba bajo el punto, en el workspace n. */
WnckWindow *
xfspaces_mini_window_at (Xfspaces *xs,
                         gint      n,
                         gdouble   x,
                         gdouble   y)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  WnckWindow *found = NULL;
  GdkRectangle ws, r;
  GList *li;

  if (workspace == NULL)
    return NULL;
  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (xs->pager),
                      gtk_widget_get_allocated_height (xs->pager), n, &r);
  xfspaces_mini_inner (xs, &r, &ws);
  if (xs->mini_icons)
    {
      gint more;
      GdkRectangle inner;
      GArray *icons;

      xfspaces_mini_icon_area (xs, n, &ws, &inner);
      icons = xfspaces_mini_icons (xs, n, &inner, &more);
      guint i;

      for (i = 0; i < icons->len; i++)
        {
          XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);

          r = icon->r;
          if (icon->window != NULL && x >= r.x - 1 && x < r.x + r.width + 1
              && y >= r.y - 1 && y < r.y + r.height + 1)
            found = icon->window;
        }
      g_array_unref (icons);
      return found;
    }
  /* de abajo hacia arriba: la última que calza es la de arriba */
  xfspaces_mini_content (xs, &ws, &ws);
  for (li = wnck_screen_get_windows_stacked (xs->screen); li != NULL; li = li->next)
    if (xfspaces_mini_shows (li->data, workspace))
      {
        xfspaces_mini_window_rect (xs, li->data, &ws, &r);
        if (x >= r.x && x < r.x + r.width && y >= r.y && y < r.y + r.height)
          found = li->data;
      }
  return found;
}

void
xfspaces_cairo_color (cairo_t       *cr,
                      const GdkRGBA *c,
                      gdouble        alpha)
{
  cairo_set_source_rgba (cr, c->red, c->green, c->blue, c->alpha * alpha);
}

void
xfspaces_mini_draw_window (cairo_t            *cr,
                           WnckWindow         *window,
                           const GdkRectangle *r,
                           const GdkRGBA      *fill,
                           const GdkRGBA      *border)
{
  GdkPixbuf *icon;
  gint size;

  gdk_cairo_set_source_rgba (cr, fill);
  cairo_rectangle (cr, r->x, r->y, r->width, r->height);
  cairo_fill (cr);
  if (r->width >= 3 && r->height >= 3)
    {
      xfspaces_cairo_color (cr, border, 0.8);
      cairo_set_line_width (cr, 1);
      cairo_rectangle (cr, r->x + 0.5, r->y + 0.5, r->width - 1, r->height - 1);
      cairo_stroke (cr);
    }

  /* el ícono, si cabe */
  size = MIN (16, MIN (r->width, r->height) - 2);
  icon = wnck_window_get_mini_icon (window);
  if (icon != NULL && size >= 8)
    {
      GdkPixbuf *scaled = size == gdk_pixbuf_get_width (icon) ? g_object_ref (icon)
                          : gdk_pixbuf_scale_simple (icon, size, size, GDK_INTERP_BILINEAR);

      gdk_cairo_set_source_pixbuf (cr, scaled, r->x + (r->width - size) / 2,
                                   r->y + (r->height - size) / 2);
      cairo_paint (cr);
      g_object_unref (scaled);
    }
}
