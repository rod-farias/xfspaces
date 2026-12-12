#include "xfspaces-plugin.h"

/* Algo arrastrado desde otra aplicación (un archivo, por ejemplo) que se
 * detiene sobre un workspace del selector: se cambia a él, para soltarlo en
 * una ventana de ahí. El selector mismo no recibe nada, y el "+" no crea un
 * workspace. Las ventanas y los workspaces que se arrastran dentro del
 * selector van aparte (mini-events.c y buttons.c): no usan el arrastre de GTK. */

/* El workspace bajo un punto del selector, o -1 (también en el "+"). */
static gint
xfspaces_drag_over_at (Xfspaces  *xs,
                       GtkWidget *pager,
                       gint       x,
                       gint       y)
{
  GSList *li;
  gint n;

  if (xs->miniature || xs->icon_view)
    {
      n = xfspaces_mini_workspace_at (xs, x, y);
      return n == xs->spare ? -1 : n;
    }
  for (li = xs->buttons, n = 0; li != NULL; li = li->next, n++)
    {
      GtkWidget *button = li->data;
      gint bx, by;

      if (gtk_widget_translate_coordinates (pager, button, x, y, &bx, &by)
          && bx >= 0 && bx < gtk_widget_get_allocated_width (button)
          && by >= 0 && by < gtk_widget_get_allocated_height (button))
        return n;
    }
  return -1;
}

static gboolean
xfspaces_drag_over_expired (gpointer data)
{
  Xfspaces *xs = data;
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, xs->over_ws);

  xs->over_timeout = 0;
  if (workspace != NULL && workspace != wnck_screen_get_active_workspace (xs->screen))
    wnck_workspace_activate (workspace, xs->over_time);
  return G_SOURCE_REMOVE;
}

void
xfspaces_drag_over_stop (Xfspaces *xs)
{
  if (xs->over_timeout != 0)
    g_source_remove (xs->over_timeout);
  xs->over_timeout = 0;
  xs->over_ws = -1;
}

/* Marca el workspace sobre el que está lo arrastrado, como con el mouse encima. */
static void
xfspaces_drag_over_mark (Xfspaces *xs,
                         gint      n)
{
  if (xs->miniature || xs->icon_view)
    xfspaces_mini_set_hover (xs, n);
  else
    xfspaces_button_mark_target (xs, n);
}

/* ¿Es un elemento del panel que se está cambiando de lugar? */
static gboolean
xfspaces_drag_over_panel_item (GdkDragContext *context)
{
  GList *li;

  for (li = gdk_drag_context_list_targets (context); li != NULL; li = li->next)
    {
      gchar *name = gdk_atom_name (GDK_POINTER_TO_ATOM (li->data));
      gboolean item = name != NULL && g_str_has_prefix (name, "xfce-panel/");

      g_free (name);
      if (item)
        return TRUE;
    }
  return FALSE;
}

static gboolean
xfspaces_drag_over_motion (GtkWidget      *pager,
                           GdkDragContext *context,
                           gint            x,
                           gint            y,
                           guint           time_,
                           Xfspaces       *xs)
{
  gint n;

  if (xfspaces_drag_over_panel_item (context))
    return FALSE;
  n = xfspaces_drag_over_at (xs, pager, x, y);
  xs->over_time = time_;
  if (n != xs->over_ws)
    {
      xfspaces_drag_over_stop (xs);
      xs->over_ws = n;
      xfspaces_drag_over_mark (xs, n);
      if (n >= 0)
        xs->over_timeout = g_timeout_add (DRAG_OVER_DELAY, xfspaces_drag_over_expired, xs);
    }
  /* aquí no se puede soltar; TRUE, para saber cuándo se va (drag-leave) */
  gdk_drag_status (context, 0, time_);
  return TRUE;
}

static void
xfspaces_drag_over_leave (GtkWidget      *pager,
                          GdkDragContext *context,
                          guint           time_,
                          Xfspaces       *xs)
{
  xfspaces_drag_over_stop (xs);
  xfspaces_drag_over_mark (xs, -1);
}

/* En un selector recién armado (no en el botón único: no muestra los demás
 * workspaces). */
void
xfspaces_drag_over_watch (Xfspaces *xs)
{
  gtk_drag_dest_set (xs->pager, 0, NULL, 0, 0);
  g_signal_connect (xs->pager, "drag-motion", G_CALLBACK (xfspaces_drag_over_motion), xs);
  g_signal_connect (xs->pager, "drag-leave", G_CALLBACK (xfspaces_drag_over_leave), xs);
}
