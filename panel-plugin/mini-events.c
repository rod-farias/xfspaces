#include "xfspaces-plugin.h"

/* El mouse sobre las miniaturas y la vista de íconos: cambiar de workspace,
 * arrastrar una ventana a otro (o un workspace a otro lugar), el menú de
 * una ventana y los tooltips. */

gboolean
xfspaces_mini_press (GtkWidget      *area,
                     GdkEventButton *event,
                     Xfspaces       *xs)
{
  /* vista de íconos: el clic derecho en un ícono abre el menú de su ventana
   * (minimizar, mover a otro workspace, cerrar…); fuera de los íconos, el del
   * panel */
  if (event->button == 3 && event->type == GDK_BUTTON_PRESS
      && xs->mini_icons && xs->window_menu)
    {
      gint n = xfspaces_mini_workspace_at (xs, event->x, event->y);
      WnckWindow *window = n >= 0 && n != xs->spare
                           ? xfspaces_mini_window_at (xs, n, event->x, event->y) : NULL;

      if (window != NULL)
        {
          GtkWidget *menu = wnck_action_menu_new (window);

          xfspaces_assign_menu_item (xs, menu, window, n);
          xfspaces_workspace_menu_items (xs, menu, n);
          xfspaces_properties_menu_item (xs, menu);
          g_signal_connect (menu, "deactivate", G_CALLBACK (xfspaces_single_menu_closed), NULL);
          xfce_panel_plugin_popup_menu (xs->plugin, GTK_MENU (menu), NULL, (GdkEvent *) event);
          return TRUE;
        }
      return FALSE;
    }

  if (event->button != 1 || event->type != GDK_BUTTON_PRESS)
    return FALSE;
  xfspaces_mini_reset (xs);
  xs->press_ws = xfspaces_mini_workspace_at (xs, event->x, event->y);
  xs->press_x = event->x;
  xs->press_y = event->y;
  if (xs->press_ws >= 0 && xs->press_ws != xs->spare)
    {
      xs->press_window = xfspaces_mini_window_at (xs, xs->press_ws, event->x, event->y);
      if (xs->press_window != NULL)
        g_object_add_weak_pointer (G_OBJECT (xs->press_window), (gpointer *) &xs->press_window);
    }
  return TRUE;
}

gboolean
xfspaces_mini_motion (GtkWidget      *area,
                      GdkEventMotion *event,
                      Xfspaces       *xs)
{
  xfspaces_mini_set_hover (xs, xfspaces_mini_workspace_at (xs, event->x, event->y));

  /* arrastrar una ventana (no las fijas, que están en todos; en la vista de
   * íconos, si se pide) */
  if (xs->press_window != NULL && !xs->dragging
      && (!xs->mini_icons || xs->icons_drag)
      && !wnck_window_is_pinned (xs->press_window)
      && gtk_drag_check_threshold (area, (gint) xs->press_x, (gint) xs->press_y,
                                   (gint) event->x, (gint) event->y))
    {
      GdkCursor *cursor = gdk_cursor_new_from_name (gtk_widget_get_display (area), "grabbing");

      xs->dragging = TRUE;
      xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
      gdk_window_set_cursor (gtk_widget_get_window (area), cursor);
      if (cursor != NULL)
        g_object_unref (cursor);
    }
  /* desde un lugar sin ventanas (o con una que no se puede arrastrar: una
   * siempre visible, o un ícono sin el arrastre de íconos), se arrastra el
   * workspace, para reordenarlo */
  else if ((xs->press_window == NULL || wnck_window_is_pinned (xs->press_window)
            || (xs->mini_icons && !xs->icons_drag))
           && xs->press_ws >= 0 && xs->press_ws != xs->spare
           && !xs->dragging && !xs->ws_dragging && (event->state & GDK_BUTTON1_MASK)
           && gtk_drag_check_threshold (area, (gint) xs->press_x, (gint) xs->press_y,
                                        (gint) event->x, (gint) event->y))
    {
      GdkCursor *cursor = gdk_cursor_new_from_name (gtk_widget_get_display (area), "grabbing");

      xs->ws_dragging = TRUE;
      xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
      gdk_window_set_cursor (gtk_widget_get_window (area), cursor);
      if (cursor != NULL)
        g_object_unref (cursor);
    }
  if (xs->dragging)
    {
      xs->drag_x = event->x;
      xs->drag_y = event->y;
      gtk_widget_queue_draw (area);
    }
  return FALSE;
}

gboolean
xfspaces_mini_release (GtkWidget      *area,
                       GdkEventButton *event,
                       Xfspaces       *xs)
{
  gint n = xfspaces_mini_workspace_at (xs, event->x, event->y);
  WnckWorkspace *target = n >= 0 ? wnck_screen_get_workspace (xs->screen, n) : NULL;

  if (event->button != 1 || xs->press_ws < 0)
    return FALSE;

  if (xs->ws_dragging)
    {
      /* soltar un workspace en el lugar de otro lo lleva ahí (en el "+": al final) */
      gint to = n == xs->spare ? wnck_screen_get_workspace_count (xs->screen) - 1 : n;

      if (to >= 0 && to != xs->press_ws)
        xfspaces_reorder (xs, xs->press_ws, to);
    }
  else if (n >= 0 && n == xs->spare && target == NULL)
    {
      /* el "+": soltar una ventana la lleva a un workspace nuevo; un clic va a uno */
      if (xs->dragging && xs->press_window != NULL)
        xfspaces_spare_create (xs, xs->press_window, FALSE);
      else if (!xs->dragging && n == xs->press_ws)
        xfspaces_spare_create (xs, NULL, TRUE);
    }
  else if (xs->dragging)
    {
      /* soltar la ventana en otro workspace la lleva allá */
      if (target != NULL && xs->press_window != NULL && n != xs->press_ws)
        wnck_window_move_to_workspace (xs->press_window, target);
    }
  else if (target != NULL && n == xs->press_ws)
    {
      /* un clic cambia de workspace; en el activo, activa la ventana clicada */
      if (target != wnck_screen_get_active_workspace (xs->screen))
        wnck_workspace_activate (target, event->time);
      else if (xs->press_window != NULL)
        wnck_window_activate_transient (xs->press_window, event->time);
    }

  xfspaces_mini_reset (xs);
  gtk_widget_queue_draw (area);
  return TRUE;
}

gboolean
xfspaces_mini_leave (GtkWidget        *area,
                     GdkEventCrossing *event,
                     Xfspaces         *xs)
{
  if (!xs->dragging)
    xfspaces_mini_set_hover (xs, -1);
  return FALSE;
}

/* En el workspace n, ¿hay íconos de ventanas siempre visibles? Si el punto
 * está sobre un ícono, *rect es el suyo y *pinned su ventana si es de una
 * siempre visible (si no, NULL); fuera de los íconos, *rect queda igual. */
static gboolean
xfspaces_mini_pinned_at (Xfspaces     *xs,
                         gint          n,
                         gdouble       x,
                         gdouble       y,
                         GdkRectangle *rect,
                         WnckWindow  **pinned)
{
  GdkRectangle r, ws, inner;
  gboolean any = FALSE;
  GArray *icons;
  gint more;
  guint i;

  *pinned = NULL;

  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (xs->pager),
                      gtk_widget_get_allocated_height (xs->pager), n, &r);
  xfspaces_mini_inner (xs, &r, &ws);
  xfspaces_mini_icon_area (xs, n, &ws, &inner);
  icons = xfspaces_mini_icons (xs, n, &inner, &more);
  for (i = 0; i < icons->len; i++)
    {
      XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);

      r = icon->r;
      any |= icon->pinned;
      if (x >= r.x - 1 && x < r.x + r.width + 1 && y >= r.y - 1 && y < r.y + r.height + 1)
        {
          *pinned = icon->window != NULL && icon->pinned ? icon->window : NULL;
          *rect = r;
          rect->x--;
          rect->y--;
          rect->width += 2;
          rect->height += 2;
        }
    }
  g_array_unref (icons);
  return any;
}

gboolean
xfspaces_mini_query_tooltip (GtkWidget  *area,
                             gint        x,
                             gint        y,
                             gboolean    keyboard_mode,
                             GtkTooltip *tooltip,
                             Xfspaces   *xs)
{
  gint n = xfspaces_mini_workspace_at (xs, x, y);
  WnckWorkspace *workspace = n >= 0 ? wnck_screen_get_workspace (xs->screen, n) : NULL;
  const gchar *name;
  GdkRectangle r;
  gchar *text;

  if (xs->dragging || (workspace == NULL && n != xs->spare))
    return FALSE;
  name = workspace != NULL ? wnck_workspace_get_name (workspace) : NULL;
  if (n == xs->spare)
    text = g_strdup (_("New workspace: click to go to it, or drag a window here"));
  else
    text = xfspaces_name_is_number (name, n) ? g_strdup (name)
           : name != NULL && *name != '\0' ? g_strdup_printf ("%d - %s", n + 1, name)
                                         : g_strdup_printf (_("Workspace %d"), n + 1);
  /* así el tooltip cambia al pasar a otra miniatura */
  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (area),
                      gtk_widget_get_allocated_height (area), n, &r);
  if (xs->mini_icons && workspace != NULL)
    {
      /* sobre el ícono de una siempre visible, lo dice. Si el workspace
       * tiene alguna, el área del tooltip es el ícono bajo el puntero (o
       * solo el puntero, entre ellos), para que cambie al pasar a otro. */
      GdkRectangle ir = { x, y, 1, 1 };
      WnckWindow *pinned;

      if (xfspaces_mini_pinned_at (xs, n, x, y, &ir, &pinned))
        r = ir;
      if (pinned != NULL)
        {
          WnckClassGroup *group = wnck_window_get_class_group (pinned);
          const gchar *app = group != NULL ? wnck_class_group_get_name (group) : NULL;
          gchar *line = g_strdup_printf (_("%s: always visible, on all workspaces"),
                                         app != NULL && *app != '\0' ? app
                                         : wnck_window_get_name (pinned));
          gchar *both = g_strconcat (text, "\n", line, NULL);

          g_free (text);
          g_free (line);
          text = both;
        }
    }
  gtk_tooltip_set_text (tooltip, text);
  g_free (text);
  gtk_tooltip_set_tip_area (tooltip, &r);
  return TRUE;
}
