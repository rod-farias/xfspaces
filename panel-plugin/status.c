#include "xfspaces-plugin.h"

/* El estado de xfspaces junto al selector: su ícono, atenuado si el daemon está
 * en pausa, con el estado de cada característica en el tooltip y el menú de
 * xfspaces al hacer clic. */

/* ¿Corre el daemon? Lo mismo que running_pid() de xfspaces: el archivo de PID
 * apunta a un proceso "xfspaces daemon". */
static gboolean
xfspaces_daemon_running (Xfspaces *xs)
{
  gchar *text = NULL, *cmdline = NULL, *path;
  gsize len = 0, i;
  gboolean running = FALSE;
  guint64 pid;

  if (!g_file_get_contents (xs->pid_file, &text, NULL, NULL))
    return FALSE;
  pid = g_ascii_strtoull (g_strstrip (text), NULL, 10);
  g_free (text);
  if (pid == 0)
    return FALSE;

  path = g_strdup_printf ("/proc/%" G_GUINT64_FORMAT "/cmdline", pid);
  if (g_file_get_contents (path, &cmdline, &len, NULL))
    {
      /* los argumentos van separados por NUL */
      for (i = 0; i + 1 < len; i++)
        if (cmdline[i] == '\0')
          cmdline[i] = ' ';
      running = strstr (cmdline, "xfspaces") != NULL && strstr (cmdline, "daemon") != NULL;
      g_free (cmdline);
    }
  g_free (path);
  return running;
}

static void
xfspaces_tooltip_done (GObject      *source,
                       GAsyncResult *result,
                       gpointer      data)
{
  Xfspaces *xs = data;
  gchar *out = NULL;
  GError *error = NULL;

  g_subprocess_communicate_utf8_finish (G_SUBPROCESS (source), result, &out, NULL, &error);
  if (g_error_matches (error, G_IO_ERROR, G_IO_ERROR_CANCELLED))
    {
      /* el plugin se cerró: xs ya no existe */
      g_error_free (error);
      return;
    }
  g_clear_object (&xs->tooltip_cancel);

  if (error == NULL && g_subprocess_get_successful (G_SUBPROCESS (source))
      && out != NULL && *g_strchomp (out) != '\0')
    {
      g_free (xs->tooltip);
      xs->tooltip = g_steal_pointer (&out);
      gtk_widget_trigger_tooltip_query (xs->status);
    }
  g_clear_error (&error);
  g_free (out);
}

/* Pide el tooltip a "xfspaces tooltip", sin esperar: arrancar Python tarda. */
static void
xfspaces_tooltip_refresh (Xfspaces *xs)
{
  gchar *program;
  GSubprocess *proc;

  if (xs->tooltip_cancel != NULL)
    return;
  program = xfspaces_find_program ();
  if (program == NULL)
    return;

  proc = g_subprocess_new (G_SUBPROCESS_FLAGS_STDOUT_PIPE | G_SUBPROCESS_FLAGS_STDERR_SILENCE,
                           NULL, program, "tooltip", NULL);
  g_free (program);
  if (proc == NULL)
    return;

  xs->tooltip_cancel = g_cancellable_new ();
  g_subprocess_communicate_utf8_async (proc, NULL, xs->tooltip_cancel,
                                       xfspaces_tooltip_done, xs);
  g_object_unref (proc);
}

static gboolean
xfspaces_status_query_tooltip (GtkWidget  *widget,
                               gint        x,
                               gint        y,
                               gboolean    keyboard_mode,
                               GtkTooltip *tooltip,
                               Xfspaces   *xs)
{
  if (xs->tooltip != NULL)
    gtk_tooltip_set_text (tooltip, xs->tooltip);
  else
    gtk_tooltip_set_text (tooltip, xs->daemon_active == TRUE
                                   ? _("xfspaces: active") : _("xfspaces: paused"));
  return TRUE;
}

/* Al pasar el mouse: la configuración pudo cambiar (apps recordadas, fondos...). */
static gboolean
xfspaces_status_enter (GtkWidget        *widget,
                       GdkEventCrossing *event,
                       Xfspaces         *xs)
{
  xfspaces_tooltip_refresh (xs);
  return FALSE;
}

static void
xfspaces_status_update (Xfspaces *xs)
{
  gboolean active = xfspaces_daemon_running (xs);

  if (xs->daemon_active == active)
    return;
  xs->daemon_active = active;

  /* en pausa, el mismo ícono atenuado */
  gtk_widget_set_opacity (xs->status_image, active ? 1.0 : STATUS_OPACITY_OFF);
  atk_object_set_name (gtk_widget_get_accessible (xs->status),
                       active ? _("xfspaces: active") : _("xfspaces: paused"));
  xfspaces_tooltip_refresh (xs);
  /* en pausa no hay workspaces automáticos: el vacío vuelve a ser uno más */
  if (xs->pager != NULL)
    xfspaces_spare_check (xs);
}

/* El daemon escribe cuántos workspaces son fijos mientras los automáticos
 * están activos, y borra el archivo si no. */
static void
xfspaces_auto_load (Xfspaces *xs)
{
  gchar *text = NULL;
  gint fixed = 0;

  if (g_file_get_contents (xs->auto_file, &text, NULL, NULL))
    fixed = MAX (0, atoi (text));
  g_free (text);
  if (fixed != xs->auto_fixed)
    {
      xs->auto_fixed = fixed;
      if (xs->pager != NULL)
        xfspaces_spare_check (xs);
    }
}

static void
xfspaces_auto_file_changed (GFileMonitor      *monitor,
                            GFile             *file,
                            GFile             *other,
                            GFileMonitorEvent  event,
                            Xfspaces          *xs)
{
  xfspaces_auto_load (xs);
}

static void
xfspaces_pid_file_changed (GFileMonitor      *monitor,
                           GFile             *file,
                           GFile             *other,
                           GFileMonitorEvent  event,
                           Xfspaces          *xs)
{
  xfspaces_status_update (xs);
}

static gboolean
xfspaces_status_poll (gpointer data)
{
  xfspaces_status_update (data);
  return G_SOURCE_CONTINUE;
}

static void
xfspaces_status_clicked (GtkButton *button,
                         Xfspaces  *xs)
{
  gchar *program = xfspaces_find_program ();
  gchar *argv[] = { program, "menu", NULL };
  GError *error = NULL;

  if (program == NULL
      || !g_spawn_async (NULL, argv, NULL, G_SPAWN_DEFAULT, NULL, NULL, NULL, &error))
    {
      if (error == NULL)
        error = g_error_new_literal (G_SPAWN_ERROR, G_SPAWN_ERROR_NOENT,
                                     _("The xfspaces program was not found. "
                                       "Install it with install.sh."));
      xfspaces_spawn_error (xs, _("Could not open the xfspaces menu"), error);
      g_error_free (error);
    }
  g_free (program);
}

/* El tamaño del ícono de estado: el de los íconos del panel. En un panel
 * vertical o en el modo escritorio, ese es el del ancho del panel (en uno de
 * 120 px, unos 100): se limita al de una fila. */
void
xfspaces_status_icon_size (Xfspaces *xs)
{
  gint size = xfce_panel_plugin_get_icon_size (xs->plugin);
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);

  if (mode == XFCE_PANEL_PLUGIN_MODE_DESKBAR)
    size = MIN (size, STATUS_DESKBAR_SIZE);
  else if (mode == XFCE_PANEL_PLUGIN_MODE_VERTICAL)
    size = MIN (size, STATUS_VERTICAL_SIZE);
  gtk_image_set_pixel_size (GTK_IMAGE (xs->status_image), size);
}

void
xfspaces_build_status (Xfspaces *xs)
{
  GFile *file;

  xs->status = xfce_panel_create_button ();
  gtk_widget_set_has_tooltip (xs->status, TRUE);
  g_signal_connect (xs->status, "query-tooltip",
                    G_CALLBACK (xfspaces_status_query_tooltip), xs);
  g_signal_connect (xs->status, "enter-notify-event", G_CALLBACK (xfspaces_status_enter), xs);
  g_signal_connect (xs->status, "clicked", G_CALLBACK (xfspaces_status_clicked), xs);
  xfspaces_add_action_widget (xs, xs->status);

  xs->status_image = gtk_image_new_from_icon_name (
      gtk_icon_theme_has_icon (gtk_icon_theme_get_default (), STATUS_ICON)
      ? STATUS_ICON : STATUS_ICON_FALLBACK, GTK_ICON_SIZE_BUTTON);
  xfspaces_status_icon_size (xs);
  gtk_container_add (GTK_CONTAINER (xs->status), xs->status_image);
  gtk_widget_show (xs->status_image);
  gtk_box_pack_start (GTK_BOX (xs->box), xs->status, FALSE, FALSE, 0);

  /* El daemon crea el archivo de PID al arrancar y lo borra al detenerse. */
  xs->pid_file = g_build_filename (g_get_user_runtime_dir (), "xfspaces.pid", NULL);
  file = g_file_new_for_path (xs->pid_file);
  xs->pid_monitor = g_file_monitor_file (file, G_FILE_MONITOR_NONE, NULL, NULL);
  g_object_unref (file);
  if (xs->pid_monitor != NULL)
    g_signal_connect (xs->pid_monitor, "changed", G_CALLBACK (xfspaces_pid_file_changed), xs);
  xs->poll_id = g_timeout_add_seconds (STATUS_POLL_SECONDS, xfspaces_status_poll, xs);

  xs->daemon_active = -1;
  xfspaces_status_update (xs);

  xs->auto_file = g_build_filename (g_get_user_runtime_dir (), "xfspaces-auto", NULL);
  file = g_file_new_for_path (xs->auto_file);
  xs->auto_monitor = g_file_monitor_file (file, G_FILE_MONITOR_NONE, NULL, NULL);
  g_object_unref (file);
  if (xs->auto_monitor != NULL)
    g_signal_connect (xs->auto_monitor, "changed", G_CALLBACK (xfspaces_auto_file_changed), xs);
  xfspaces_auto_load (xs);
}
