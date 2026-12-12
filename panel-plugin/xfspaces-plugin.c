/*
 * xfspaces - Plugin del panel de Xfce para administrar xfspaces.
 *
 * Es un selector de workspaces igual al "Selector de áreas de trabajo" de
 * xfce4-panel 4.20 (plugins/pager): un botón con el nombre de cada workspace,
 * o miniaturas, en una o más filas, y cambio de workspace con la rueda del
 * mouse. Además tiene un tercer modo: un botón único con el workspace activo,
 * que con un clic pasa al siguiente o muestra la lista de workspaces. Usa las mismas propiedades de xfconf que el selector
 * nativo; al agregarlo al panel copia la configuración de ese selector, si lo
 * hay.
 *
 * Junto al selector muestra el estado de xfspaces: su ícono (una cuadrícula
 * de workspaces), atenuado si el daemon está en pausa, con el estado de cada
 * característica en el tooltip ("xfspaces tooltip") y el menú de xfspaces
 * ("xfspaces menu") al hacer clic. El selector se puede ocultar (show-pager);
 * entonces el ícono de estado se muestra siempre.
 *
 * "Propiedades" abre "xfspaces preferences": las opciones de xfspaces (las
 * del menú del ícono de estado) y las de este selector. El diálogo
 * escribe en xfconf y el plugin se actualiza al ver el cambio.
 *
 * Solo X11, como xfspaces (usa libwnck).
 */

#include "xfspaces-plugin.h"

/* ------------------------------------------------------------ panel */

static gboolean
xfspaces_size_changed (XfcePanelPlugin *plugin,
                       gint             size,
                       Xfspaces        *xs)
{
  /* en un panel más chico o más grande caben otras filas */
  if (xfspaces_lines (xs) != xs->lines)
    xfspaces_queue_rebuild (xs);
  xfspaces_miniature_size (xs);
  xfspaces_status_icon_size (xs);
  gtk_widget_queue_resize (GTK_WIDGET (plugin));
  /* sin tamaño fijo: el selector ocupa lo que necesita */
  return TRUE;
}

static void
xfspaces_mode_changed (XfcePanelPlugin     *plugin,
                       XfcePanelPluginMode  mode,
                       Xfspaces            *xs)
{
  xfspaces_queue_rebuild (xs);
}

/* Un error al abrir algo: message dice qué (una frase completa, traducida). */
void
xfspaces_spawn_error (Xfspaces    *xs,
                      const gchar *message,
                      GError      *error)
{
  GtkWidget *dialog;

  dialog = gtk_message_dialog_new (NULL, 0, GTK_MESSAGE_ERROR, GTK_BUTTONS_CLOSE,
                                   "%s", message);
  gtk_message_dialog_format_secondary_text (GTK_MESSAGE_DIALOG (dialog), "%s",
                                            error != NULL ? error->message : "");
  gtk_window_set_title (GTK_WINDOW (dialog), "xfspaces");
  gtk_window_set_screen (GTK_WINDOW (dialog), gtk_widget_get_screen (GTK_WIDGET (xs->plugin)));
  g_signal_connect (dialog, "response", G_CALLBACK (gtk_widget_destroy), NULL);
  gtk_widget_show (dialog);
}


typedef struct
{
  Xfspaces *xs;
  guint     watch_id;
} ChildWatch;

static void
xfspaces_preferences_closed (GPid     pid,
                             gint     status,
                             gpointer data)
{
  ChildWatch *cw = data;

  g_spawn_close_pid (pid);
  cw->xs->child_watches = g_slist_remove (cw->xs->child_watches, cw);
  xfce_panel_plugin_unblock_menu (cw->xs->plugin);
  g_free (cw);
}

/* El programa xfspaces: en el PATH, o donde lo dejan install.sh o el paquete. */
gchar *
xfspaces_find_program (void)
{
  gchar *path = g_find_program_in_path ("xfspaces");

  /* fuera del PATH del panel: donde lo dejó install.sh (~/.local/bin) o el
   * paquete (el bindir de esta compilación) */
  if (path == NULL)
    {
      path = g_build_filename (g_get_home_dir (), ".local", "bin", "xfspaces", NULL);
      if (!g_file_test (path, G_FILE_TEST_IS_EXECUTABLE))
        g_clear_pointer (&path, g_free);
    }
#ifdef XFSPACES_BINDIR
  if (path == NULL)
    {
      path = g_build_filename (XFSPACES_BINDIR, "xfspaces", NULL);
      if (!g_file_test (path, G_FILE_TEST_IS_EXECUTABLE))
        g_clear_pointer (&path, g_free);
    }
#endif
  return path;
}

/* Recién instalado, xfspaces aún no corre: el paquete no puede iniciarlo en la
 * sesión. Quien agrega el plugin al panel quiere usarlo, así que se inicia
 * ("xfspaces start --first-time", si se inicia con la sesión). Sin la carpeta
 * de configuración, que el daemon crea al arrancar, nunca se ha iniciado. */
static void
xfspaces_start_first_time (void)
{
  gchar *dir = g_build_filename (g_get_user_config_dir (), "xfspaces", NULL);
  gchar *program;

  if (!g_file_test (dir, G_FILE_TEST_IS_DIR) && (program = xfspaces_find_program ()) != NULL)
    {
      gchar *argv[] = { program, "start", "--first-time", NULL };

      g_spawn_async (NULL, argv, NULL,
                     G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
                     NULL, NULL, NULL, NULL);
      g_free (program);
    }
  g_free (dir);
}

/* Abre Propiedades; en la pestaña page (el nombre de su módulo, como
 * "workspaces"), si no es NULL. */
static void
xfspaces_open_preferences (Xfspaces    *xs,
                           const gchar *page)
{
  XfcePanelPlugin *plugin = xs->plugin;
  gchar *program = xfspaces_find_program ();
  gchar *argv[] = { program, "preferences", "--panel-plugin", xs->base,
                    page != NULL ? "--page" : NULL, (gchar *) page, NULL };
  GError *error = NULL;
  ChildWatch *cw;
  GPid pid;

  if (program == NULL)
    {
      error = g_error_new_literal (G_SPAWN_ERROR, G_SPAWN_ERROR_NOENT,
                                   _("The xfspaces program was not found. "
                                     "Install xfspaces again."));
      xfspaces_spawn_error (xs, _("Could not open the xfspaces properties"), error);
      g_error_free (error);
      return;
    }

  /* El diálogo es otro proceso (Python); mientras está abierto se bloquea el
   * menú del plugin, como con un diálogo propio. Si ya había uno abierto, el
   * nuevo proceso solo lo trae al frente y termina. */
  if (!g_spawn_async (NULL, argv, NULL, G_SPAWN_DO_NOT_REAP_CHILD, NULL, NULL, &pid, &error))
    {
      xfspaces_spawn_error (xs, _("Could not open the xfspaces properties"), error);
      g_error_free (error);
      g_free (program);
      return;
    }
  g_free (program);

  xfce_panel_plugin_block_menu (plugin);
  cw = g_new0 (ChildWatch, 1);
  cw->xs = xs;
  cw->watch_id = g_child_watch_add (pid, xfspaces_preferences_closed, cw);
  xs->child_watches = g_slist_prepend (xs->child_watches, cw);
}

void
xfspaces_configure (XfcePanelPlugin *plugin,
                    Xfspaces        *xs)
{
  xfspaces_open_preferences (xs, NULL);
}

/* "Configuración de los workspaces…": Propiedades → Workspaces. */
void
xfspaces_open_workspace_settings (GtkMenuItem *item,
                                  Xfspaces    *xs)
{
  xfspaces_open_preferences (xs, "workspaces");
}

static void
xfspaces_free (XfcePanelPlugin *plugin,
               Xfspaces        *xs)
{
  GSList *li;

  for (li = xs->child_watches; li != NULL; li = li->next)
    {
      g_source_remove (((ChildWatch *) li->data)->watch_id);
      g_free (li->data);
    }
  g_slist_free (xs->child_watches);

  xfspaces_mini_reset (xs);
  if (xs->rebuild_id != 0)
    g_source_remove (xs->rebuild_id);
  xfspaces_drag_over_stop (xs);
  if (xs->fit_id != 0)
    g_source_remove (xs->fit_id);
  if (xs->poll_id != 0)
    g_source_remove (xs->poll_id);
  if (xs->tooltip_cancel != NULL)
    {
      /* la respuesta llega cancelada y no toca xs */
      g_cancellable_cancel (xs->tooltip_cancel);
      g_object_unref (xs->tooltip_cancel);
    }
  if (xs->pid_monitor != NULL)
    {
      g_signal_handlers_disconnect_by_data (xs->pid_monitor, xs);
      g_object_unref (xs->pid_monitor);
    }
  g_free (xs->pid_file);
  if (xs->create_timeout != 0)
    {
      g_source_remove (xs->create_timeout);
      xfspaces_create_expired (xs);
    }
  if (xs->auto_monitor != NULL)
    {
      g_signal_handlers_disconnect_by_data (xs->auto_monitor, xs);
      g_object_unref (xs->auto_monitor);
    }
  g_free (xs->auto_file);
  g_free (xs->tooltip);

  g_signal_handlers_disconnect_by_data (xs->channel, xs);
  g_signal_handlers_disconnect_by_data (xs->desktop, xs);
  g_signal_handlers_disconnect_by_data (gdk_screen_get_default (), xs);
  g_hash_table_destroy (xs->bg_images);
  if (xs->row_rects != NULL)
    {
      g_array_unref (xs->row_rects);
      g_array_unref (xs->row_left);
    }
  g_ptr_array_unref (xs->bg_surfaces);
  g_signal_handlers_disconnect_by_data (xs->screen, xs);
  xfspaces_release_layout (xs);
  g_slist_free (xs->buttons);
  g_object_unref (xs->handle);

  if (xs->css != NULL)
    {
      gtk_style_context_remove_provider_for_screen (gtk_widget_get_screen (GTK_WIDGET (plugin)),
                                                    GTK_STYLE_PROVIDER (xs->css));
      g_object_unref (xs->css);
    }
  {
    guint st, at;

    for (st = 0; st < N_STYLE_STATES; st++)
      for (at = 0; at < N_STYLE_ATTRS; at++)
        g_free (xs->style[st][at]);
  }

  g_free (xs->base);
  xfconf_shutdown ();
  g_free (xs);
}

static void
xfspaces_construct (XfcePanelPlugin *plugin)
{
  Xfspaces *xs = g_new0 (Xfspaces, 1);
  GtkWidget *item;
  GError *error = NULL;

  /* los textos, traducidos (po/; el catálogo lo instala meson) */
  bindtextdomain (GETTEXT_PACKAGE, LOCALEDIR);
  bind_textdomain_codeset (GETTEXT_PACKAGE, "UTF-8");

  xs->plugin = plugin;
  xs->hover_ws = -1;
  xs->press_ws = -1;
  xs->spare = -1;
  xs->btn_from = -1;
  xs->over_ws = -1;
  xs->btn_target = -1;
  xs->label_scale = 1;
  xs->lines = 1;

  if (!GDK_IS_X11_DISPLAY (gtk_widget_get_display (GTK_WIDGET (plugin))))
    {
      GtkWidget *label = gtk_label_new (_("xfspaces: X11 only"));
      gtk_container_add (GTK_CONTAINER (plugin), label);
      gtk_widget_show (label);
      g_free (xs);
      return;
    }

  if (!xfconf_init (&error))
    {
      g_warning ("xfspaces: could not initialize xfconf: %s", error->message);
      g_error_free (error);
    }
  xs->channel = xfconf_channel_get (PANEL_CHANNEL);
  xs->base = g_strdup (xfce_panel_plugin_get_property_base (plugin));
  xfspaces_inherit_native_settings (xs);
  xfspaces_load_settings (xs);
  g_signal_connect (xs->channel, "property-changed",
                    G_CALLBACK (xfspaces_property_changed), xs);
  xs->desktop = xfconf_channel_get (DESKTOP_CHANNEL);
  g_signal_connect (xs->desktop, "property-changed",
                    G_CALLBACK (xfspaces_desktop_changed), xs);
  xs->bg_images = g_hash_table_new_full (g_str_hash, g_str_equal, g_free,
                                         (GDestroyNotify) xfspaces_unref0);
  xs->bg_surfaces = g_ptr_array_new_with_free_func ((GDestroyNotify) xfspaces_surface_free0);
  g_signal_connect_swapped (gdk_screen_get_default (), "monitors-changed",
                            G_CALLBACK (xfspaces_bg_changed), xs);
  g_signal_connect_swapped (gdk_screen_get_default (), "size-changed",
                            G_CALLBACK (xfspaces_bg_changed), xs);

  xs->handle = wnck_handle_new (WNCK_CLIENT_TYPE_PAGER);
  xs->screen = wnck_handle_get_default_screen (xs->handle);
  wnck_screen_force_update (xs->screen);
  g_signal_connect (xs->screen, "workspace-created",
                    G_CALLBACK (xfspaces_workspaces_changed), xs);
  g_signal_connect (xs->screen, "workspace-created", G_CALLBACK (xfspaces_spare_created), xs);
  g_signal_connect (xs->screen, "workspace-destroyed",
                    G_CALLBACK (xfspaces_workspaces_changed), xs);
  g_signal_connect (xs->screen, "active-workspace-changed",
                    G_CALLBACK (xfspaces_active_workspace_changed), xs);

  xs->box = gtk_box_new (xfspaces_orientation (xs), 0);
  gtk_container_add (GTK_CONTAINER (plugin), xs->box);
  gtk_widget_show (xs->box);
  /* orden: separador, ícono de estado, separador, selector (lo agrega rebuild), separador */
  xs->sep_start = xfspaces_separator_new (xfspaces_orientation (xs));
  gtk_box_pack_start (GTK_BOX (xs->box), xs->sep_start, FALSE, FALSE, 0);
  xfspaces_build_status (xs);
  xs->sep_status = xfspaces_separator_new (xfspaces_orientation (xs));
  gtk_box_pack_start (GTK_BOX (xs->box), xs->sep_status, FALSE, FALSE, 0);
  xs->sep_end = xfspaces_separator_new (xfspaces_orientation (xs));
  gtk_box_pack_end (GTK_BOX (xs->box), xs->sep_end, FALSE, FALSE, 0);

  gtk_widget_add_events (GTK_WIDGET (plugin), GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  g_signal_connect (plugin, "scroll-event", G_CALLBACK (xfspaces_scroll_event), xs);

  xfce_panel_plugin_menu_show_configure (plugin);
  xfspaces_panel_menu_items (xs);
  item = xfspaces_workspace_settings_item (xs);
  xfce_panel_plugin_menu_insert_item (plugin, GTK_MENU_ITEM (item));
  gtk_widget_show (item);
  item = xfspaces_shortcuts_item ();
  xfce_panel_plugin_menu_insert_item (plugin, GTK_MENU_ITEM (item));
  gtk_widget_show (item);

  g_signal_connect (plugin, "configure-plugin", G_CALLBACK (xfspaces_configure), xs);
  g_signal_connect (plugin, "size-changed", G_CALLBACK (xfspaces_size_changed), xs);
  g_signal_connect (plugin, "mode-changed", G_CALLBACK (xfspaces_mode_changed), xs);
  g_signal_connect (plugin, "free-data", G_CALLBACK (xfspaces_free), xs);

  xfspaces_rebuild (xs);
  xfspaces_start_first_time ();
}

XFCE_PANEL_PLUGIN_REGISTER (xfspaces_construct);
