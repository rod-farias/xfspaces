#include "xfspaces-plugin.h"

/* El selector de workspaces: armarlo según la vista elegida, cambiar de
 * workspace con la rueda del mouse, reordenarlos y el "+" de los
 * workspaces automáticos (que no es un workspace). */

/* ¿Se ven los botones de abajo hacia arriba (el primer workspace abajo)? */
gboolean
xfspaces_bottom_to_top (Xfspaces *xs)
{
  return xs->show_pager && !xs->miniature && !xs->single && !xs->icon_view
         && xfspaces_label_angle (xs) == 90;
}

gboolean
xfspaces_scroll_event (GtkWidget      *widget,
                       GdkEventScroll *event,
                       Xfspaces       *xs)
{
  WnckWorkspace *active, *target;
  GdkScrollDirection direction;
  gint n, last;

  if (!xs->scrolling)
    return TRUE;

  if (event->direction != GDK_SCROLL_SMOOTH)
    direction = event->direction;
  else if (event->delta_y < 0)
    direction = GDK_SCROLL_UP;
  else if (event->delta_y > 0)
    direction = GDK_SCROLL_DOWN;
  else if (event->delta_x < 0)
    direction = GDK_SCROLL_LEFT;
  else if (event->delta_x > 0)
    direction = GDK_SCROLL_RIGHT;
  else
    return TRUE;

  active = wnck_screen_get_active_workspace (xs->screen);
  if (active == NULL)
    return TRUE;

  n = wnck_workspace_get_number (active);
  /* Con los botones de abajo hacia arriba, la rueda hacia arriba va al
   * siguiente, siguiendo el orden en que se ven. */
  n += ((direction == GDK_SCROLL_UP || direction == GDK_SCROLL_LEFT)
        != xfspaces_bottom_to_top (xs)) ? -1 : 1;
  /* el vacío del final de los automáticos no cuenta: en rigor no existe
   * todavía (se llega a él con su "+") */
  last = xs->spare > 0 ? xs->spare - 1 : wnck_screen_get_workspace_count (xs->screen) - 1;

  if (xs->wrap)
    {
      if (n < 0)
        n = last;
      else if (n > last)
        n = 0;
    }
  else if (n < 0 || n > last)
    return TRUE;

  target = wnck_screen_get_workspace (xs->screen, n);
  if (target != NULL && target != active)
    wnck_workspace_activate (target, event->time);

  return TRUE;
}


/* Lleva el workspace from al lugar to, con todo lo suyo: lo hace el programa
 * xfspaces ("xfspaces reorder"), que pausa el daemon mientras tanto. */
void
xfspaces_reorder (Xfspaces *xs,
                  gint      from,
                  gint      to)
{
  gchar *program = xfspaces_find_program ();
  gchar *a = g_strdup_printf ("%d", from + 1), *b = g_strdup_printf ("%d", to + 1);
  gchar *argv[] = { program, "reorder", a, b, NULL };
  GError *error = NULL;

  if (program != NULL && from != to
      && !g_spawn_async (NULL, argv, NULL,
                         G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
                         NULL, NULL, NULL, &error))
    {
      g_warning ("xfspaces reorder: %s", error->message);
      g_error_free (error);
    }
  g_free (a);
  g_free (b);
  g_free (program);
}

void
xfspaces_active_workspace_changed (WnckScreen    *screen,
                                   WnckWorkspace *previous,
                                   Xfspaces      *xs)
{
  WnckWorkspace *active = wnck_screen_get_active_workspace (screen);
  gint n_active = active != NULL ? wnck_workspace_get_number (active) : -1;
  GSList *li;
  gint n;

  for (li = xs->buttons, n = 0; li != NULL; li = li->next, n++)
    {
      gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (li->data), n == n_active);
    }

  if (xs->single_stack != NULL && active != NULL)
    {
      gchar *child = g_strdup_printf ("%d", n_active);

      gtk_stack_set_visible_child_name (GTK_STACK (xs->single_stack), child);
      g_free (child);
    }
}

/* ------------------------------------------------------------ construcción del selector */

/* Cómo se ordenan el ícono de estado y los workspaces. En el modo escritorio (deskbar,
 * un panel vertical ancho) como en uno vertical: uno debajo del otro, a todo
 * el ancho del panel. */
GtkOrientation
xfspaces_orientation (Xfspaces *xs)
{
  return xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL
         ? GTK_ORIENTATION_HORIZONTAL : GTK_ORIENTATION_VERTICAL;
}

/* El giro del texto de los botones: la opción, solo en un panel vertical. En
 * uno horizontal o en el modo escritorio (ancho), horizontal. */
guint
xfspaces_label_angle (Xfspaces *xs)
{
  return xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_VERTICAL
         ? xs->label_angle : 0;
}

void
xfspaces_release_layout (Xfspaces *xs)
{
  if (xs->layout_token != 0)
    {
      wnck_screen_release_workspace_layout (xs->screen, xs->layout_token);
      xs->layout_token = 0;
    }
}

/* El rectángulo de la miniatura n dentro de un área de ancho w y alto h. En un
 * panel horizontal los workspaces van en filas (rows); en uno vertical, en
 * columnas (rows son columnas), como WnckPager. */
/* ------------------------------------------------------------ workspace vacío */

/* El "+" de los workspaces automáticos, o -1. No es un workspace: va
 * después del último (con el número que tendría) y lo crea al usarlo. Así
 * xfwm4 nunca tiene un workspace vacío de reserva por el que pasen sus
 * atajos. */
static gint
xfspaces_compute_spare (Xfspaces *xs)
{
  if (xs->auto_fixed <= 0 || xs->daemon_active == 0)
    return -1;
  return wnck_screen_get_workspace_count (xs->screen);
}

gboolean
xfspaces_create_expired (gpointer data)
{
  Xfspaces *xs = data;

  xs->create_timeout = 0;
  xs->create_count = 0;
  if (xs->create_window != NULL)
    g_object_remove_weak_pointer (G_OBJECT (xs->create_window), (gpointer *) &xs->create_window);
  xs->create_window = NULL;
  return G_SOURCE_REMOVE;
}

/* El "+": crea un workspace al final y, cuando existe, lleva ahí la ventana
 * (si hay) y va a él (si go). El daemon lo nombra y lo quita cuando quede
 * vacío y no estés en él. */
void
xfspaces_spare_create (Xfspaces   *xs,
                       WnckWindow *window,
                       gboolean    go)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);

  if (xs->create_count > 0)
    return;                     /* ya se pidió uno */
  xs->create_count = count;
  xs->create_go = go;
  xs->create_window = window;
  if (window != NULL)
    g_object_add_weak_pointer (G_OBJECT (window), (gpointer *) &xs->create_window);
  xs->create_timeout = g_timeout_add_seconds (3, xfspaces_create_expired, xs);
  wnck_screen_change_workspace_count (xs->screen, count + 1);
}

void
xfspaces_spare_created (WnckScreen    *screen,
                        WnckWorkspace *workspace,
                        Xfspaces      *xs)
{
  if (xs->create_count <= 0 || wnck_workspace_get_number (workspace) != xs->create_count)
    return;
  if (xs->create_window != NULL)
    wnck_window_move_to_workspace (xs->create_window, workspace);
  if (xs->create_go)
    wnck_workspace_activate (workspace, gtk_get_current_event_time ());
  if (xs->create_timeout != 0)
    g_source_remove (xs->create_timeout);
  xfspaces_create_expired (xs);
}

/* Si cambió cuál es el vacío, el selector se arma de nuevo. */
void
xfspaces_spare_check (Xfspaces *xs)
{
  if (xfspaces_compute_spare (xs) != xs->spare)
    xfspaces_queue_rebuild (xs);
}

/* Los workspaces de la grilla: todos menos el vacío, que va aparte. */
gint
xfspaces_grid_count (Xfspaces *xs)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);

  return xs->spare >= 0 && xs->spare < count ? count - 1 : count;
}

/* Lo que ocupa el vacío a lo largo del panel, con su separación. */

gint
xfspaces_spare_extra (Xfspaces *xs)
{
  return xs->spare >= 0 ? SPARE_LENGTH + xfspaces_mini_gap (xs) : 0;
}

/* Una línea separadora que corta el sentido del panel (vertical en un panel
 * horizontal). Su color lo pone xfspaces_apply_style. */
static void
xfspaces_orient_separator (GtkWidget      *sep,
                           GtkOrientation  panel)
{
  gboolean horizontal = panel == GTK_ORIENTATION_HORIZONTAL;

  gtk_orientable_set_orientation (GTK_ORIENTABLE (sep), horizontal ? GTK_ORIENTATION_VERTICAL
                                                                   : GTK_ORIENTATION_HORIZONTAL);
  gtk_widget_set_margin_top (sep, horizontal ? SEPARATOR_MARGIN : 0);
  gtk_widget_set_margin_bottom (sep, horizontal ? SEPARATOR_MARGIN : 0);
  gtk_widget_set_margin_start (sep, horizontal ? 0 : SEPARATOR_MARGIN);
  gtk_widget_set_margin_end (sep, horizontal ? 0 : SEPARATOR_MARGIN);
}

GtkWidget *
xfspaces_separator_new (GtkOrientation panel)
{
  GtkWidget *sep = gtk_separator_new (GTK_ORIENTATION_VERTICAL);

  gtk_style_context_add_class (gtk_widget_get_style_context (sep), "xfspaces-separator");
  xfspaces_orient_separator (sep, panel);
  return sep;
}

gboolean
xfspaces_rebuild (gpointer data)
{
  Xfspaces *xs = data;

  xs->rebuild_id = 0;
  xs->lines = xfspaces_lines (xs);
  xs->spare = xfspaces_compute_spare (xs);
  if (xs->fit_id != 0)
    {
      g_source_remove (xs->fit_id);
      xs->fit_id = 0;
    }

  xfspaces_drag_over_stop (xs);
  xfspaces_mini_reset (xs);
  xfspaces_bg_clear (xs, FALSE);
  xs->hover_ws = -1;
  if (xs->pager != NULL)
    gtk_widget_destroy (xs->pager);
  xs->pager = NULL;
  xs->single_button = NULL;
  xs->single_stack = NULL;
  xs->single_plus = NULL;
  g_clear_pointer (&xs->buttons, g_slist_free);

  gtk_orientable_set_orientation (GTK_ORIENTABLE (xs->box), xfspaces_orientation (xs));
  /* sin selector, el ícono de estado es lo único que queda del plugin: no se oculta */
  gtk_widget_set_visible (xs->status, xs->show_status || !xs->show_pager);

  /* separadores en los bordes del plugin y entre el ícono de estado y el selector */
  xfspaces_orient_separator (xs->sep_start, xfspaces_orientation (xs));
  xfspaces_orient_separator (xs->sep_status, xfspaces_orientation (xs));
  xfspaces_orient_separator (xs->sep_end, xfspaces_orientation (xs));
  gtk_widget_set_visible (xs->sep_start, xs->separators);
  gtk_widget_set_visible (xs->sep_end, xs->separators);
  gtk_widget_set_visible (xs->sep_status, xs->separators && xs->show_pager
                                          && gtk_widget_get_visible (xs->status));

  if (!xs->show_pager)
    {
      /* sin botones, no hay por qué fijar el layout de los workspaces */
      xfspaces_release_layout (xs);
      xfspaces_apply_style (xs);
      return G_SOURCE_REMOVE;
    }

  if (xs->single)
    xfspaces_build_single (xs);
  else if (xs->icon_view || xs->miniature)
    xfspaces_build_miniatures (xs);
  else
    xfspaces_build_buttons (xs);
  if (!xs->single)
    xfspaces_drag_over_watch (xs);

  xfspaces_apply_style (xs);
  gtk_widget_show_all (xs->pager);

  return G_SOURCE_REMOVE;
}

void
xfspaces_queue_rebuild (Xfspaces *xs)
{
  if (xs->rebuild_id == 0)
    xs->rebuild_id = g_idle_add_full (G_PRIORITY_LOW, xfspaces_rebuild, xs, NULL);
}

void
xfspaces_workspaces_changed (WnckScreen    *screen,
                             WnckWorkspace *workspace,
                             Xfspaces      *xs)
{
  xfspaces_queue_rebuild (xs);
}
