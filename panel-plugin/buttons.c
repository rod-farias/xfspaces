#include "xfspaces-plugin.h"

/* Vista de botones: un botón con el nombre de cada workspace, que se
 * arrastra para reordenarlos, y el "+" de los workspaces automáticos. */

/* El botón de workspace bajo un punto de la pantalla, o -1. */
static gint
xfspaces_button_at (Xfspaces *xs,
                    gdouble   x_root,
                    gdouble   y_root)
{
  GSList *li;
  gint n;

  for (li = xs->buttons, n = 0; li != NULL; li = li->next, n++)
    {
      GtkWidget *button = li->data;
      GdkWindow *window = gtk_widget_get_window (button);
      GtkAllocation a;
      gint ox, oy;

      if (window == NULL)
        continue;
      gdk_window_get_origin (window, &ox, &oy);
      gtk_widget_get_allocation (button, &a);
      if (x_root >= ox + a.x && x_root < ox + a.x + a.width
          && y_root >= oy + a.y && y_root < oy + a.y + a.height)
        return n;
    }
  return -1;
}

static void
xfspaces_button_mark_target (Xfspaces *xs,
                             gint      target)
{
  GSList *li;
  gint n;

  for (li = xs->buttons, n = 0; li != NULL; li = li->next, n++)
    {
      if (n == target && n != xs->btn_from)
        gtk_widget_set_state_flags (li->data, GTK_STATE_FLAG_PRELIGHT, FALSE);
      else if (n != target)
        gtk_widget_unset_state_flags (li->data, GTK_STATE_FLAG_PRELIGHT);
    }
  xs->btn_target = target;
}

/* Un clic en el botón del workspace activo no lo desmarca (salvo con Ctrl).
 * Se anota dónde se apretó: arrastrarlo lleva el workspace a otro lugar. */
static gboolean
xfspaces_button_press_event (GtkWidget      *button,
                             GdkEventButton *event,
                             Xfspaces       *xs)
{
  guint modifiers = event->state & gtk_accelerator_get_default_mod_mask ();

  if (event->button == 1 && event->type == GDK_BUTTON_PRESS)
    {
      xs->btn_from = g_slist_index (xs->buttons, button);
      xs->btn_x = event->x_root;
      xs->btn_y = event->y_root;
      xs->ws_dragging = FALSE;
    }
  return event->button == 1
         && modifiers != GDK_CONTROL_MASK
         && gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (button));
}

static gboolean
xfspaces_button_motion_event (GtkWidget      *button,
                              GdkEventMotion *event,
                              Xfspaces       *xs)
{
  if (xs->btn_from < 0 || !(event->state & GDK_BUTTON1_MASK))
    return FALSE;
  if (!xs->ws_dragging
      && gtk_drag_check_threshold (button, (gint) xs->btn_x, (gint) xs->btn_y,
                                   (gint) event->x_root, (gint) event->y_root))
    {
      GdkCursor *cursor = gdk_cursor_new_from_name (gtk_widget_get_display (button), "grabbing");

      xs->ws_dragging = TRUE;
      xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
      if (event->window != NULL)
        gdk_window_set_cursor (event->window, cursor);
      if (cursor != NULL)
        g_object_unref (cursor);
    }
  if (xs->ws_dragging)
    xfspaces_button_mark_target (xs, xfspaces_button_at (xs, event->x_root, event->y_root));
  return xs->ws_dragging;
}

static gboolean
xfspaces_button_release_event (GtkWidget      *button,
                               GdkEventButton *event,
                               Xfspaces       *xs)
{
  gboolean dragged = xs->ws_dragging;
  gint from = xs->btn_from;

  if (event->button != 1)
    return FALSE;
  xs->btn_from = -1;
  if (!dragged)
    return FALSE;
  xs->ws_dragging = FALSE;
  xfce_panel_plugin_block_autohide (xs->plugin, FALSE);
  if (event->window != NULL)
    gdk_window_set_cursor (event->window, NULL);
  xfspaces_button_mark_target (xs, -1);
  {
    gint to = xfspaces_button_at (xs, event->x_root, event->y_root);

    if (to >= 0 && from >= 0 && to != from)
      xfspaces_reorder (xs, from, to);
  }
  return TRUE;
}

static void
xfspaces_button_toggled (GtkToggleButton *button,
                         WnckWorkspace   *workspace)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (button), "xfspaces");

  if (gtk_toggle_button_get_active (button)
      && wnck_screen_get_active_workspace (xs->screen) != workspace)
    wnck_workspace_activate (workspace, gtk_get_current_event_time ());
}

/* ---- el "+" de los workspaces automáticos */

void
xfspaces_plus_clicked (GtkButton *button,
                       Xfspaces  *xs)
{
  xfspaces_spare_create (xs, NULL, TRUE);
}

/* Un botón "+" atenuado, del ancho de su texto: crea un workspace y va a él. */
GtkWidget *
xfspaces_plus_button_new (Xfspaces *xs)
{
  GtkWidget *button = xfce_panel_create_button ();
  GtkWidget *label = gtk_label_new ("+");

  g_object_set_data (G_OBJECT (button), "xfspaces", xs);
  gtk_widget_add_events (button, GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  g_signal_connect (button, "clicked", G_CALLBACK (xfspaces_plus_clicked), xs);
  xfce_panel_plugin_add_action_widget (xs->plugin, button);
  gtk_widget_set_opacity (label, SPARE_ALPHA);
  gtk_container_add (GTK_CONTAINER (button), label);
  gtk_widget_set_tooltip_text (button, _("New workspace: click to go to it"));
  return button;
}

void
xfspaces_build_buttons (Xfspaces *xs)
{
  GtkOrientation orientation = xfspaces_orientation (xs);
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  GList *li;
  gint n, n_workspaces, rows, cols, step, c, top;
  GtkSizeGroup *same_size = NULL;

  xs->pager = gtk_grid_new ();
  gtk_box_pack_start (GTK_BOX (xs->box), xs->pager, FALSE, FALSE, 0);
  /* homogéneo, como el nativo: así los botones no se salen de un panel chico */
  gtk_grid_set_row_homogeneous (GTK_GRID (xs->pager), TRUE);
  gtk_grid_set_column_homogeneous (GTK_GRID (xs->pager), TRUE);
  /* Con separadores o con el vacío ("+", angosto), el sentido del panel no
   * puede ser homogéneo: ahí los botones de los workspaces se igualan con un
   * grupo de tamaño. */
  if (xs->separators || xs->spare >= 0)
    {
      /* Con separadores, el sentido del panel no puede ser homogéneo (las
       * líneas medirían lo mismo que un botón): ahí los botones se igualan con
       * un grupo de tamaño. El otro sentido (las filas) sigue homogéneo. */
      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_grid_set_column_homogeneous (GTK_GRID (xs->pager), FALSE);
      else
        gtk_grid_set_row_homogeneous (GTK_GRID (xs->pager), FALSE);
      same_size = gtk_size_group_new (orientation == GTK_ORIENTATION_HORIZONTAL
                                      ? GTK_SIZE_GROUP_HORIZONTAL
                                      : GTK_SIZE_GROUP_VERTICAL);
    }

  n_workspaces = wnck_screen_get_workspace_count (xs->screen);
  if (n_workspaces == 0)
    {
      g_clear_object (&same_size);
      return;
    }

  /* la grilla de los workspaces; el "+" va al final, a todo el alto */
  rows = xs->lines;
  cols = (n_workspaces + rows - 1) / rows;
  /* con separadores, los botones van en las posiciones pares de la grilla */
  step = xs->separators ? 2 : 1;
  /* de abajo hacia arriba, el vacío (el último) va arriba y los demás debajo */
  top = xs->spare >= 0 && orientation == GTK_ORIENTATION_VERTICAL && xfspaces_bottom_to_top (xs)
        ? step : 0;

  /* El layout permite que los atajos de teclado y el arrastre entre
   * workspaces funcionen en todas las direcciones. */
  xs->layout_token = wnck_screen_try_set_workspace_layout (xs->screen, xs->layout_token,
                                                           xs->lines, 0);

  for (li = wnck_screen_get_workspaces (xs->screen), n = 0; li != NULL; li = li->next, n++)
    {
      WnckWorkspace *workspace = li->data;
      GtkWidget *button, *label;


      button = xfce_panel_create_toggle_button ();
      g_object_set_data (G_OBJECT (button), "xfspaces", xs);
      gtk_widget_add_events (button, GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
      gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (button), workspace == active);
      g_signal_connect (button, "toggled", G_CALLBACK (xfspaces_button_toggled), workspace);
      g_signal_connect (button, "button-press-event",
                        G_CALLBACK (xfspaces_button_press_event), xs);
      gtk_widget_add_events (button, GDK_BUTTON_MOTION_MASK | GDK_BUTTON_RELEASE_MASK);
      g_signal_connect (button, "motion-notify-event",
                        G_CALLBACK (xfspaces_button_motion_event), xs);
      g_signal_connect (button, "button-release-event",
                        G_CALLBACK (xfspaces_button_release_event), xs);
      g_signal_connect_after (button, "draw", G_CALLBACK (xfspaces_button_draw_attention),
                              workspace);
      xfce_panel_plugin_add_action_widget (xs->plugin, button);

      label = gtk_label_new (NULL);
      g_object_set_data (G_OBJECT (label), "xfspaces", xs);
      g_signal_connect_object (workspace, "name-changed",
                               G_CALLBACK (xfspaces_workspace_label), label, 0);
      gtk_label_set_angle (GTK_LABEL (label),
                           orientation == GTK_ORIENTATION_HORIZONTAL ? 0 : xs->label_angle);
      gtk_container_add (GTK_CONTAINER (button), label);

      if (orientation == GTK_ORIENTATION_VERTICAL && xs->label_angle == 0)
        {
          /* Texto horizontal en un panel vertical: el nombre se acorta con
           * "…" para no ensanchar el panel. */
          gtk_label_set_ellipsize (GTK_LABEL (label), PANGO_ELLIPSIZE_END);
          gtk_label_set_max_width_chars (GTK_LABEL (label), 1);
        }

      /* texto horizontal que puede no caber: con letra más chica o el número */
      if ((gtk_label_get_angle (GTK_LABEL (label)) == 0
           && orientation == GTK_ORIENTATION_VERTICAL) || xs->button_width > 0)
        xfspaces_fit_label (xs, label, workspace);

      if (xs->button_width > 0)
        {
          /* Ancho fijo: el nombre que no cabe se acorta con "…". Con
           * max-width-chars mínimo, el ancho natural del botón es el pedido
           * y no el del texto. */
          gtk_label_set_ellipsize (GTK_LABEL (label), PANGO_ELLIPSIZE_END);
          gtk_label_set_max_width_chars (GTK_LABEL (label), 1);
          if (orientation == GTK_ORIENTATION_HORIZONTAL)
            gtk_widget_set_size_request (button, xs->button_width, -1);
          else
            gtk_widget_set_size_request (button, -1, xs->button_width);
        }
      /* después de decidir si se acorta (el tooltip depende de eso) */
      xfspaces_workspace_label (workspace, label);

      xs->buttons = g_slist_append (xs->buttons, button);
      if (same_size != NULL)
        {
          gtk_size_group_add_widget (same_size, button);
        }

      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_grid_attach (GTK_GRID (xs->pager), button, step * (n % cols), n / cols, 1, 1);
      else if (xfspaces_bottom_to_top (xs))
        /* texto de abajo hacia arriba: los workspaces también, el primero abajo */
        gtk_grid_attach (GTK_GRID (xs->pager), button,
                         n / cols, top + step * (cols - 1 - n % cols), 1, 1);
      else
        gtk_grid_attach (GTK_GRID (xs->pager), button, n / cols, step * (n % cols), 1, 1);
    }

  /* el "+": al final, a todo el alto (de abajo hacia arriba, arriba) */
  if (xs->spare >= 0)
    {
      GtkWidget *plus = xfspaces_plus_button_new (xs);

      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_grid_attach (GTK_GRID (xs->pager), plus, step * cols, 0, 1, rows);
      else
        gtk_grid_attach (GTK_GRID (xs->pager), plus, 0, top > 0 ? 0 : step * cols, rows, 1);
    }

  xfspaces_attention_watch (xs);

  /* Una línea entre cada par de botones, a lo largo de todas las filas (y
   * antes del vacío). */
  if (xs->separators)
    for (c = 0; c + 1 < cols + (xs->spare >= 0 ? 1 : 0); c++)
      {
        GtkWidget *sep = xfspaces_separator_new (orientation);
        gint lines = (n_workspaces + cols - 1) / cols;

        if (orientation == GTK_ORIENTATION_HORIZONTAL)
          gtk_grid_attach (GTK_GRID (xs->pager), sep, 2 * c + 1, 0, 1, lines);
        else
          gtk_grid_attach (GTK_GRID (xs->pager), sep, 0, 2 * c + 1, lines, 1);
      }
  g_clear_object (&same_size);
}
