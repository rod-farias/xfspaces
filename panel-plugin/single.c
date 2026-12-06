#include "xfspaces-plugin.h"

/* Botón único: solo el workspace activo; al hacer clic, el siguiente o la
 * lista de workspaces. */

static void
xfspaces_single_menu_activate (GtkMenuItem   *item,
                               WnckWorkspace *workspace)
{
  if (gtk_check_menu_item_get_active (GTK_CHECK_MENU_ITEM (item)))
    wnck_workspace_activate (workspace, gtk_get_current_event_time ());
}

/* El menú se cierra (deactivate) antes de que el ítem elegido se active: se
 * destruye después, con el ciclo libre. */
static gboolean
xfspaces_destroy_idle (gpointer menu)
{
  gtk_widget_destroy (menu);
  return G_SOURCE_REMOVE;
}

void
xfspaces_single_menu_closed (GtkMenuShell *menu,
                             gpointer      data)
{
  g_idle_add (xfspaces_destroy_idle, menu);
}

static void
xfspaces_single_clicked (GtkButton *button,
                         Xfspaces  *xs)
{
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  gint count = wnck_screen_get_workspace_count (xs->screen);
  GtkWidget *menu;
  GList *li;

  if (!xs->click_list)
    {
      /* el siguiente; después del último, el primero (si no, el clic no haría
       * nada). El vacío del final de los automáticos no cuenta: tiene su "+". */
      gint real = xs->spare > 0 ? xs->spare : count;
      gint current = active != NULL ? wnck_workspace_get_number (active) : -1;
      gint next = current >= 0 && current + 1 < real ? current + 1 : 0;
      WnckWorkspace *target = wnck_screen_get_workspace (xs->screen, next);

      if (target != NULL && target != active)
        wnck_workspace_activate (target, gtk_get_current_event_time ());
      return;
    }

  menu = gtk_menu_new ();
  for (li = wnck_screen_get_workspaces (xs->screen); li != NULL; li = li->next)
    {
      WnckWorkspace *workspace = li->data;
      const gchar *name = wnck_workspace_get_name (workspace);
      gint number = wnck_workspace_get_number (workspace);
      gchar *text = xfspaces_name_is_number (name, number) ? g_strdup (name)
                    : name != NULL && *name != '\0'
                    ? g_strdup_printf ("%d - %s", number + 1, name)
                    : g_strdup_printf (_("Workspace %d"), number + 1);
      GtkWidget *item = gtk_check_menu_item_new_with_label (text);

      if (xfspaces_workspace_attention (xs, workspace))
        {
          /* el mismo aviso: un punto después del nombre */
          GdkRGBA dot;
          gchar *color, *escaped = g_markup_escape_text (text, -1), *markup;

          xfspaces_attention_color (xs->single_button, &dot);
          color = g_strdup_printf ("#%02x%02x%02x", (guint) (dot.red * 255 + 0.5),
                                   (guint) (dot.green * 255 + 0.5),
                                   (guint) (dot.blue * 255 + 0.5));
          markup = g_strdup_printf ("%s  <span foreground=\"%s\">●</span>", escaped, color);
          gtk_label_set_markup (GTK_LABEL (gtk_bin_get_child (GTK_BIN (item))), markup);
          g_free (markup);
          g_free (color);
          g_free (escaped);
        }
      g_free (text);
      gtk_check_menu_item_set_draw_as_radio (GTK_CHECK_MENU_ITEM (item), TRUE);
      gtk_check_menu_item_set_active (GTK_CHECK_MENU_ITEM (item), workspace == active);
      g_signal_connect (item, "activate", G_CALLBACK (xfspaces_single_menu_activate), workspace);
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), item);
    }
  if (xs->spare >= 0)
    {
      gchar *text = g_strdup_printf ("+  %s", _("New workspace"));
      GtkWidget *item = gtk_menu_item_new_with_label (text);

      g_free (text);
      g_signal_connect_swapped (item, "activate", G_CALLBACK (xfspaces_plus_clicked), xs);
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), item);
    }
  gtk_widget_show_all (menu);
  g_signal_connect (menu, "deactivate", G_CALLBACK (xfspaces_single_menu_closed), NULL);
  /* lo ubica junto al botón según el panel y bloquea su ocultamiento */
  xfce_panel_plugin_popup_menu (xs->plugin, GTK_MENU (menu), GTK_WIDGET (button), NULL);
}

void
xfspaces_build_single (Xfspaces *xs)
{
  GtkOrientation orientation = xfspaces_orientation (xs);
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  GList *li;

  /* sin botones por workspace, no hay layout que fijar */
  xfspaces_release_layout (xs);

  /* una grilla como en la vista de botones: lleva el nombre al que apunta el
   * estilo personalizado */
  xs->pager = gtk_grid_new ();
  gtk_box_pack_start (GTK_BOX (xs->box), xs->pager, FALSE, FALSE, 0);

  xs->single_button = xfce_panel_create_button ();
  /* se ve como el botón del workspace activo (estilo del tema y personalizado) */
  gtk_widget_set_state_flags (xs->single_button, GTK_STATE_FLAG_CHECKED, FALSE);
  gtk_widget_add_events (xs->single_button, GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  g_signal_connect (xs->single_button, "clicked", G_CALLBACK (xfspaces_single_clicked), xs);
  g_object_set_data (G_OBJECT (xs->single_button), "xfspaces", xs);
  g_signal_connect_after (xs->single_button, "draw",
                          G_CALLBACK (xfspaces_button_draw_attention), NULL);
  xfce_panel_plugin_add_action_widget (xs->plugin, xs->single_button);
  gtk_widget_set_hexpand (xs->single_button, TRUE);
  gtk_widget_set_vexpand (xs->single_button, TRUE);
  gtk_grid_attach (GTK_GRID (xs->pager), xs->single_button, 0, 0, 1, 1);

  xs->single_stack = gtk_stack_new ();
  gtk_stack_set_homogeneous (GTK_STACK (xs->single_stack), TRUE);
  gtk_container_add (GTK_CONTAINER (xs->single_button), xs->single_stack);

  for (li = wnck_screen_get_workspaces (xs->screen); li != NULL; li = li->next)
    {
      WnckWorkspace *workspace = li->data;
      GtkWidget *label = gtk_label_new (NULL);
      gchar *child = g_strdup_printf ("%d", wnck_workspace_get_number (workspace));

      g_object_set_data (G_OBJECT (label), "xfspaces", xs);
      g_signal_connect_object (workspace, "name-changed",
                               G_CALLBACK (xfspaces_workspace_label), label, 0);
      gtk_label_set_angle (GTK_LABEL (label),
                           orientation == GTK_ORIENTATION_HORIZONTAL ? 0 : xs->label_angle);
      if ((orientation == GTK_ORIENTATION_VERTICAL && xs->label_angle == 0)
          || xs->button_width > 0)
        {
          gtk_label_set_ellipsize (GTK_LABEL (label), PANGO_ELLIPSIZE_END);
          gtk_label_set_max_width_chars (GTK_LABEL (label), 1);
          xfspaces_fit_label (xs, label, workspace);
        }
      xfspaces_workspace_label (workspace, label);
      gtk_stack_add_named (GTK_STACK (xs->single_stack), label, child);
      gtk_widget_show (label);
      if (workspace == active)
        gtk_stack_set_visible_child (GTK_STACK (xs->single_stack), label);
      g_free (child);
    }

  /* el "+" de los automáticos, aparte, como en la vista de botones */
  if (xs->spare >= 0)
    {
      GtkWidget *plus = xfspaces_plus_button_new (xs);

      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_grid_attach (GTK_GRID (xs->pager), plus, 1, 0, 1, 1);
      else
        gtk_grid_attach (GTK_GRID (xs->pager), plus, 0, 1, 1, 1);
      xs->single_plus = plus;
    }

  xfspaces_attention_watch (xs);

  if (xs->button_width > 0)
    {
      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_widget_set_size_request (xs->single_button, xs->button_width, -1);
      else
        gtk_widget_set_size_request (xs->single_button, -1, xs->button_width);
    }
}
