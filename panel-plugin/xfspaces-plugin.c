/*
 * xfspaces - Plugin del panel de Xfce para administrar xfspaces.
 *
 * Por ahora es un selector de workspaces igual al "Selector de áreas de
 * trabajo" de xfce4-panel 4.20 (plugins/pager): un botón con el nombre de
 * cada workspace, o miniaturas, en una o más filas, y cambio de workspace con
 * la rueda del mouse. Usa las mismas propiedades de xfconf que el selector
 * nativo; al agregarlo al panel copia la configuración de ese selector, si lo
 * hay.
 *
 * "Propiedades" abre "xfspaces preferences": las opciones de xfspaces (las
 * del menú del ícono de Generic Monitor) y las de este selector. El diálogo
 * escribe en xfconf y el plugin se actualiza al ver el cambio.
 *
 * Solo X11, como xfspaces (usa libwnck).
 */

#include <string.h>

#include <gtk/gtk.h>
#include <gdk/gdkx.h>
#include <libxfce4panel/libxfce4panel.h>
#include <xfconf/xfconf.h>
#define WNCK_I_KNOW_THIS_IS_UNSTABLE
#include <libwnck/libwnck.h>

#define PANEL_CHANNEL        "xfce4-panel"
#define WORKSPACE_SETTINGS   "xfwm4-workspace-settings"

/* Valores por defecto del selector nativo (en X11). */
#define DEFAULT_SCROLLING    TRUE
#define DEFAULT_WRAP         FALSE
#define DEFAULT_MINIATURE    TRUE
#define DEFAULT_ROWS         1
#define DEFAULT_NUMBERING    FALSE

/* Propiedades compartidas con el selector nativo, en el mismo orden que
 * xfspaces preferences. */
static const struct
{
  const gchar *name;
  GType        type;
} settings[] = {
  { "workspace-scrolling", G_TYPE_BOOLEAN },
  { "wrap-workspaces",     G_TYPE_BOOLEAN },
  { "miniature-view",      G_TYPE_BOOLEAN },
  { "rows",                G_TYPE_UINT },
  { "numbering",           G_TYPE_BOOLEAN },
};

typedef struct
{
  XfcePanelPlugin *plugin;
  XfconfChannel   *channel;
  gchar           *base;          /* /plugins/plugin-N */

  WnckHandle      *handle;
  WnckScreen      *screen;
  gint             layout_token;  /* dueño del _NET_DESKTOP_LAYOUT (vista de botones) */

  GtkWidget       *pager;         /* GtkGrid de botones o WnckPager */
  GSList          *buttons;       /* botones, en el orden de los workspaces */
  guint            rebuild_id;
  GSList          *child_watches; /* diálogos de Propiedades abiertos */

  /* configuración */
  gboolean         scrolling;
  gboolean         wrap;
  gboolean         miniature;
  guint            rows;
  gboolean         numbering;
} Xfspaces;

static void xfspaces_queue_rebuild (Xfspaces *xs);

/* ------------------------------------------------------------ configuración */

static gchar *
xfspaces_prop (Xfspaces    *xs,
               const gchar *name)
{
  return g_strconcat (xs->base, "/", name, NULL);
}

static void
xfspaces_load_settings (Xfspaces *xs)
{
  gchar *p;

#define GET(field, name, getter, def) \
  p = xfspaces_prop (xs, name); \
  xs->field = getter (xs->channel, p, def); \
  g_free (p);

  GET (scrolling, "workspace-scrolling", xfconf_channel_get_bool, DEFAULT_SCROLLING);
  GET (wrap,      "wrap-workspaces",     xfconf_channel_get_bool, DEFAULT_WRAP);
  GET (miniature, "miniature-view",      xfconf_channel_get_bool, DEFAULT_MINIATURE);
  GET (rows,      "rows",                xfconf_channel_get_uint, DEFAULT_ROWS);
  GET (numbering, "numbering",           xfconf_channel_get_bool, DEFAULT_NUMBERING);
#undef GET

  xs->rows = CLAMP (xs->rows, 1, 50);
}

/* Un plugin recién agregado (sin configuración propia) copia la del primer
 * selector nativo del panel, para verse igual que él desde el principio. */
static void
xfspaces_inherit_native_settings (Xfspaces *xs)
{
  GHashTable *props;
  GHashTableIter iter;
  gpointer key, value;
  gchar *native_base = NULL;
  gchar *mine, *theirs;
  GValue copy = G_VALUE_INIT;
  guint i;

  for (i = 0; i < G_N_ELEMENTS (settings); i++)
    {
      mine = xfspaces_prop (xs, settings[i].name);
      if (xfconf_channel_has_property (xs->channel, mine))
        {
          g_free (mine);
          return;
        }
      g_free (mine);
    }

  props = xfconf_channel_get_properties (xs->channel, "/plugins");
  if (props == NULL)
    return;

  g_hash_table_iter_init (&iter, props);
  while (g_hash_table_iter_next (&iter, &key, &value))
    {
      const gchar *k = key;

      /* "/plugins/plugin-N" = "pager"; si hay varios, el de menor N */
      if (G_VALUE_HOLDS_STRING (value)
          && g_strcmp0 (g_value_get_string (value), "pager") == 0
          && strchr (k + strlen ("/plugins/"), '/') == NULL
          && (native_base == NULL
              || g_ascii_strtoull (k + strlen ("/plugins/plugin-"), NULL, 10)
                 < g_ascii_strtoull (native_base + strlen ("/plugins/plugin-"), NULL, 10)))
        {
          g_free (native_base);
          native_base = g_strdup (k);
        }
    }
  g_hash_table_destroy (props);

  if (native_base == NULL)
    return;

  for (i = 0; i < G_N_ELEMENTS (settings); i++)
    {
      theirs = g_strconcat (native_base, "/", settings[i].name, NULL);
      if (xfconf_channel_get_property (xs->channel, theirs, &copy))
        {
          mine = xfspaces_prop (xs, settings[i].name);
          xfconf_channel_set_property (xs->channel, mine, &copy);
          g_free (mine);
          g_value_unset (&copy);
        }
      g_free (theirs);
    }
  g_free (native_base);
}

static void
xfspaces_property_changed (XfconfChannel *channel,
                           const gchar   *property,
                           const GValue  *value,
                           Xfspaces      *xs)
{
  gsize len = strlen (xs->base);

  if (strncmp (property, xs->base, len) != 0 || property[len] != '/')
    return;

  xfspaces_load_settings (xs);
  xfspaces_queue_rebuild (xs);
}

/* ------------------------------------------------------------ cambio de workspace */

static gboolean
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
  n += (direction == GDK_SCROLL_UP || direction == GDK_SCROLL_LEFT) ? -1 : 1;
  last = wnck_screen_get_workspace_count (xs->screen) - 1;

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

/* Un clic en el botón del workspace activo no lo desmarca (salvo con Ctrl). */
static gboolean
xfspaces_button_press_event (GtkWidget      *button,
                             GdkEventButton *event,
                             Xfspaces       *xs)
{
  guint modifiers = event->state & gtk_accelerator_get_default_mod_mask ();

  return event->button == 1
         && modifiers != GDK_CONTROL_MASK
         && gtk_toggle_button_get_active (GTK_TOGGLE_BUTTON (button));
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

static void
xfspaces_active_workspace_changed (WnckScreen    *screen,
                                   WnckWorkspace *previous,
                                   Xfspaces      *xs)
{
  WnckWorkspace *active = wnck_screen_get_active_workspace (screen);
  gint n_active = active != NULL ? wnck_workspace_get_number (active) : -1;
  GSList *li;
  gint n;

  for (li = xs->buttons, n = 0; li != NULL; li = li->next, n++)
    gtk_toggle_button_set_active (GTK_TOGGLE_BUTTON (li->data), n == n_active);
}

static void
xfspaces_workspace_label (WnckWorkspace *workspace,
                          GtkWidget     *label)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (label), "xfspaces");
  const gchar *name = wnck_workspace_get_name (workspace);
  gint number = wnck_workspace_get_number (workspace);
  gchar *fallback = NULL, *text;

  if (name == NULL || *name == '\0')
    name = fallback = g_strdup_printf ("Espacio de trabajo %d", number + 1);

  text = xs->numbering ? g_strdup_printf ("%d - %s", number + 1, name) : g_strdup (name);
  gtk_label_set_text (GTK_LABEL (label), text);

  g_free (text);
  g_free (fallback);
}

/* ------------------------------------------------------------ construcción del selector */

static GtkOrientation
xfspaces_orientation (Xfspaces *xs)
{
  return xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_VERTICAL
         ? GTK_ORIENTATION_VERTICAL : GTK_ORIENTATION_HORIZONTAL;
}

static void
xfspaces_release_layout (Xfspaces *xs)
{
  if (xs->layout_token != 0)
    {
      wnck_screen_release_workspace_layout (xs->screen, xs->layout_token);
      xs->layout_token = 0;
    }
}

/* Fondo de las miniaturas según el del panel, como el selector nativo. */
static void
xfspaces_pager_style_updated (GtkWidget *pager,
                              gpointer   data)
{
  GtkWidget *toplevel = gtk_widget_get_toplevel (pager);
  GtkCssProvider *provider;
  GdkRGBA *bg;
  gchar *color, *css;

  if (!gtk_widget_is_toplevel (toplevel))
    return;

  gtk_style_context_get (gtk_widget_get_style_context (toplevel), GTK_STATE_FLAG_NORMAL,
                         GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &bg, NULL);
  color = gdk_rgba_to_string (bg);
  css = g_strdup_printf ("wnck-pager { background: %s; }"
                         "wnck-pager:selected { background: shade(%s, 0.7); }"
                         "wnck-pager:hover { background: shade(%s, 0.9); }",
                         color, color, color);

  provider = gtk_css_provider_new ();
  gtk_css_provider_load_from_data (provider, css, -1, NULL);
  gtk_style_context_add_provider (gtk_widget_get_style_context (pager),
                                  GTK_STYLE_PROVIDER (provider),
                                  GTK_STYLE_PROVIDER_PRIORITY_THEME);
  g_object_unref (provider);
  gdk_rgba_free (bg);
  g_free (color);
  g_free (css);
}

static void
xfspaces_drag_begin (GtkWidget      *widget,
                     GdkDragContext *context,
                     Xfspaces       *xs)
{
  xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
}

static void
xfspaces_drag_end (GtkWidget      *widget,
                   GdkDragContext *context,
                   Xfspaces       *xs)
{
  xfce_panel_plugin_block_autohide (xs->plugin, FALSE);
}

/* Tamaño de las miniaturas: proporcional a la pantalla, como el nativo. */
static void
xfspaces_miniature_size (Xfspaces *xs)
{
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);
  gint size = xfce_panel_plugin_get_size (xs->plugin);
  gint n = wnck_screen_get_workspace_count (xs->screen);
  gint cols = MAX (1, ((gint) xs->rows + n - 1) / (gint) xs->rows);
  gdouble ratio = (gdouble) wnck_screen_get_width (xs->screen)
                  / MAX (1, wnck_screen_get_height (xs->screen));

  if (xs->pager == NULL || !WNCK_IS_PAGER (xs->pager))
    return;

  if (mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
    gtk_widget_set_size_request (xs->pager, (gint) (size / xs->rows * ratio * cols), -1);
  else if (mode == XFCE_PANEL_PLUGIN_MODE_VERTICAL)
    gtk_widget_set_size_request (xs->pager, -1, (gint) (size / xs->rows / ratio * cols));
  else
    gtk_widget_set_size_request (xs->pager, -1, (gint) (size / cols / ratio * xs->rows));
}

static void
xfspaces_build_miniatures (Xfspaces *xs)
{
  /* WnckPager toma él mismo el layout de workspaces */
  xfspaces_release_layout (xs);

  xs->pager = wnck_pager_new_with_handle (xs->handle);
  g_signal_connect_after (xs->pager, "drag-begin", G_CALLBACK (xfspaces_drag_begin), xs);
  g_signal_connect_after (xs->pager, "drag-end", G_CALLBACK (xfspaces_drag_end), xs);
  /* reemplaza el manejo de la rueda de libwnck, igual que el nativo */
  g_signal_connect (xs->pager, "scroll-event", G_CALLBACK (xfspaces_scroll_event), xs);

  gtk_container_add (GTK_CONTAINER (xs->plugin), xs->pager);
  wnck_pager_set_display_mode (WNCK_PAGER (xs->pager), WNCK_PAGER_DISPLAY_CONTENT);
  wnck_pager_set_orientation (WNCK_PAGER (xs->pager), xfspaces_orientation (xs));
  wnck_pager_set_n_rows (WNCK_PAGER (xs->pager), xs->rows);
  xfspaces_miniature_size (xs);
}

static void
xfspaces_build_buttons (Xfspaces *xs)
{
  GtkOrientation orientation = xfspaces_orientation (xs);
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  GList *li;
  gint n, n_workspaces, rows, cols;

  xs->pager = gtk_grid_new ();
  /* homogéneo, como el nativo: así los botones no se salen de un panel chico */
  gtk_grid_set_row_homogeneous (GTK_GRID (xs->pager), TRUE);
  gtk_grid_set_column_homogeneous (GTK_GRID (xs->pager), TRUE);
  gtk_container_add (GTK_CONTAINER (xs->plugin), xs->pager);

  n_workspaces = wnck_screen_get_workspace_count (xs->screen);
  if (n_workspaces == 0)
    return;

  rows = xs->rows;
  cols = (n_workspaces + rows - 1) / rows;

  /* El layout permite que los atajos de teclado y el arrastre entre
   * workspaces funcionen en todas las direcciones. */
  xs->layout_token = wnck_screen_try_set_workspace_layout (xs->screen, xs->layout_token,
                                                           rows, 0);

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
      xfce_panel_plugin_add_action_widget (xs->plugin, button);

      label = gtk_label_new (NULL);
      g_object_set_data (G_OBJECT (label), "xfspaces", xs);
      g_signal_connect_object (workspace, "name-changed",
                               G_CALLBACK (xfspaces_workspace_label), label, 0);
      xfspaces_workspace_label (workspace, label);
      gtk_label_set_angle (GTK_LABEL (label),
                           orientation == GTK_ORIENTATION_HORIZONTAL ? 0 : 270);
      gtk_container_add (GTK_CONTAINER (button), label);

      xs->buttons = g_slist_append (xs->buttons, button);

      if (orientation == GTK_ORIENTATION_HORIZONTAL)
        gtk_grid_attach (GTK_GRID (xs->pager), button, n % cols, n / cols, 1, 1);
      else
        gtk_grid_attach (GTK_GRID (xs->pager), button, n / cols, n % cols, 1, 1);
    }
}

static gboolean
xfspaces_rebuild (gpointer data)
{
  Xfspaces *xs = data;

  xs->rebuild_id = 0;

  if (xs->pager != NULL)
    gtk_widget_destroy (xs->pager);
  xs->pager = NULL;
  g_clear_pointer (&xs->buttons, g_slist_free);

  if (xs->miniature)
    xfspaces_build_miniatures (xs);
  else
    xfspaces_build_buttons (xs);

  xfspaces_pager_style_updated (xs->pager, NULL);
  g_signal_connect (xs->pager, "style-updated", G_CALLBACK (xfspaces_pager_style_updated), NULL);
  gtk_widget_show_all (xs->pager);

  return G_SOURCE_REMOVE;
}

static void
xfspaces_queue_rebuild (Xfspaces *xs)
{
  if (xs->rebuild_id == 0)
    xs->rebuild_id = g_idle_add_full (G_PRIORITY_LOW, xfspaces_rebuild, xs, NULL);
}

static void
xfspaces_workspaces_changed (WnckScreen    *screen,
                             WnckWorkspace *workspace,
                             Xfspaces      *xs)
{
  xfspaces_queue_rebuild (xs);
}

/* ------------------------------------------------------------ panel */

static gboolean
xfspaces_size_changed (XfcePanelPlugin *plugin,
                       gint             size,
                       Xfspaces        *xs)
{
  xfspaces_miniature_size (xs);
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

static void
xfspaces_spawn_error (Xfspaces    *xs,
                      const gchar *what,
                      GError      *error)
{
  GtkWidget *dialog;

  dialog = gtk_message_dialog_new (NULL, 0, GTK_MESSAGE_ERROR, GTK_BUTTONS_CLOSE,
                                   "No se pudo abrir %s", what);
  gtk_message_dialog_format_secondary_text (GTK_MESSAGE_DIALOG (dialog), "%s",
                                            error != NULL ? error->message : "");
  gtk_window_set_title (GTK_WINDOW (dialog), "xfspaces");
  gtk_window_set_screen (GTK_WINDOW (dialog), gtk_widget_get_screen (GTK_WIDGET (xs->plugin)));
  g_signal_connect (dialog, "response", G_CALLBACK (gtk_widget_destroy), NULL);
  gtk_widget_show (dialog);
}

static void
xfspaces_open_workspace_settings (GtkMenuItem *item,
                                  Xfspaces    *xs)
{
  GError *error = NULL;

  if (!g_spawn_command_line_async (WORKSPACE_SETTINGS, &error))
    {
      xfspaces_spawn_error (xs, "la configuración de los workspaces", error);
      g_error_free (error);
    }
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

/* El programa xfspaces: en el PATH o donde lo deja install.sh. */
static gchar *
xfspaces_find_program (void)
{
  gchar *path = g_find_program_in_path ("xfspaces");

  if (path == NULL)
    {
      path = g_build_filename (g_get_home_dir (), ".local", "bin", "xfspaces", NULL);
      if (!g_file_test (path, G_FILE_TEST_IS_EXECUTABLE))
        g_clear_pointer (&path, g_free);
    }
  return path;
}

static void
xfspaces_configure (XfcePanelPlugin *plugin,
                    Xfspaces        *xs)
{
  gchar *program = xfspaces_find_program ();
  gchar *argv[] = { program, "preferences", "--panel-plugin", xs->base, NULL };
  GError *error = NULL;
  ChildWatch *cw;
  GPid pid;

  if (program == NULL)
    {
      error = g_error_new_literal (G_SPAWN_ERROR, G_SPAWN_ERROR_NOENT,
                                   "No encuentro el programa xfspaces. "
                                   "Instálalo con install.sh.");
      xfspaces_spawn_error (xs, "las propiedades de xfspaces", error);
      g_error_free (error);
      return;
    }

  /* El diálogo es otro proceso (Python); mientras está abierto se bloquea el
   * menú del plugin, como con un diálogo propio. Si ya había uno abierto, el
   * nuevo proceso solo lo trae al frente y termina. */
  if (!g_spawn_async (NULL, argv, NULL, G_SPAWN_DO_NOT_REAP_CHILD, NULL, NULL, &pid, &error))
    {
      xfspaces_spawn_error (xs, "las propiedades de xfspaces", error);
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

  if (xs->rebuild_id != 0)
    g_source_remove (xs->rebuild_id);

  g_signal_handlers_disconnect_by_data (xs->channel, xs);
  g_signal_handlers_disconnect_by_data (xs->screen, xs);
  xfspaces_release_layout (xs);
  g_slist_free (xs->buttons);
  g_object_unref (xs->handle);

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

  xs->plugin = plugin;

  if (!GDK_IS_X11_DISPLAY (gtk_widget_get_display (GTK_WIDGET (plugin))))
    {
      GtkWidget *label = gtk_label_new ("xfspaces: solo X11");
      gtk_container_add (GTK_CONTAINER (plugin), label);
      gtk_widget_show (label);
      g_free (xs);
      return;
    }

  if (!xfconf_init (&error))
    {
      g_warning ("xfspaces: no se pudo iniciar xfconf: %s", error->message);
      g_error_free (error);
    }
  xs->channel = xfconf_channel_get (PANEL_CHANNEL);
  xs->base = g_strdup (xfce_panel_plugin_get_property_base (plugin));
  xfspaces_inherit_native_settings (xs);
  xfspaces_load_settings (xs);
  g_signal_connect (xs->channel, "property-changed",
                    G_CALLBACK (xfspaces_property_changed), xs);

  xs->handle = wnck_handle_new (WNCK_CLIENT_TYPE_PAGER);
  xs->screen = wnck_handle_get_default_screen (xs->handle);
  wnck_screen_force_update (xs->screen);
  g_signal_connect (xs->screen, "workspace-created",
                    G_CALLBACK (xfspaces_workspaces_changed), xs);
  g_signal_connect (xs->screen, "workspace-destroyed",
                    G_CALLBACK (xfspaces_workspaces_changed), xs);
  g_signal_connect (xs->screen, "active-workspace-changed",
                    G_CALLBACK (xfspaces_active_workspace_changed), xs);

  gtk_widget_add_events (GTK_WIDGET (plugin), GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  g_signal_connect (plugin, "scroll-event", G_CALLBACK (xfspaces_scroll_event), xs);

  xfce_panel_plugin_menu_show_configure (plugin);
  item = gtk_menu_item_new_with_mnemonic ("Configuración de los _workspaces…");
  g_signal_connect (item, "activate", G_CALLBACK (xfspaces_open_workspace_settings), xs);
  xfce_panel_plugin_menu_insert_item (plugin, GTK_MENU_ITEM (item));
  gtk_widget_show (item);

  g_signal_connect (plugin, "configure-plugin", G_CALLBACK (xfspaces_configure), xs);
  g_signal_connect (plugin, "size-changed", G_CALLBACK (xfspaces_size_changed), xs);
  g_signal_connect (plugin, "mode-changed", G_CALLBACK (xfspaces_mode_changed), xs);
  g_signal_connect (plugin, "free-data", G_CALLBACK (xfspaces_free), xs);

  xfspaces_rebuild (xs);
}

XFCE_PANEL_PLUGIN_REGISTER (xfspaces_construct);
