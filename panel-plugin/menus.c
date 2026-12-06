#include "xfspaces-plugin.h"

/* Los menús del plugin: el workspace de cada aplicación (en el menú de una
 * ventana), los atajos de teclado de los workspaces y Propiedades. */


/* La aplicación de la ventana, como la identifica xfspaces: su clase X11
 * (WM_CLASS; no el nombre "legible" del grupo, que sale de los títulos). */
static const gchar *
xfspaces_app_name (WnckWindow *window)
{
  const gchar *name = wnck_window_get_class_group_name (window);

  if (name == NULL || *name == '\0')
    name = wnck_window_get_class_instance_name (window);
  return name != NULL && *name != '\0' ? name : NULL;
}

#define ASSIGNED_NONE   -1
#define ASSIGNED_STICKY -2   /* siempre visible, en todos los workspaces */

/* El workspace (desde 0) en que se abre la aplicación, según assign.json de
 * xfspaces, ASSIGNED_STICKY o ASSIGNED_NONE. */
static gint
xfspaces_assigned_workspace (const gchar *app)
{
  const gchar *dir = g_getenv ("XFSPACES_CONFIG");
  gchar *path = dir != NULL ? g_build_filename (dir, "assign.json", NULL)
                            : g_build_filename (g_get_user_config_dir (), "xfspaces",
                                                "assign.json", NULL);
  gchar *contents = NULL, *key, *escaped, *pattern;
  GMatchInfo *match = NULL;
  GRegex *regex;
  gint result = ASSIGNED_NONE;

  if (!g_file_get_contents (path, &contents, NULL, NULL))
    {
      g_free (path);
      return ASSIGNED_NONE;
    }
  key = g_utf8_strdown (app, -1);
  escaped = g_regex_escape_string (key, -1);
  pattern = g_strdup_printf ("\"%s\"\\s*:\\s*\\{[^}]*\"workspace\"\\s*:\\s*(\\d+|\"sticky\")",
                             escaped);
  regex = g_regex_new (pattern, 0, 0, NULL);
  if (regex != NULL && g_regex_match (regex, contents, 0, &match))
    {
      gchar *number = g_match_info_fetch (match, 1);

      result = number[0] == '"' ? ASSIGNED_STICKY : (gint) g_ascii_strtoll (number, NULL, 10);
      g_free (number);
    }
  g_match_info_free (match);
  if (regex != NULL)
    g_regex_unref (regex);
  g_free (pattern);
  g_free (escaped);
  g_free (key);
  g_free (contents);
  g_free (path);
  return result;
}

static void
xfspaces_assign_toggled (GtkCheckMenuItem *item,
                         gpointer          data)
{
  const gchar *app = g_object_get_data (G_OBJECT (item), "xfspaces-app");
  gint n = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (item), "xfspaces-ws"));
  WnckWindow *window = g_object_get_data (G_OBJECT (item), "xfspaces-window");
  gboolean on = gtk_check_menu_item_get_active (item);
  gchar *program = xfspaces_find_program ();
  gchar *ws = n == ASSIGNED_STICKY ? g_strdup ("siempre") : g_strdup_printf ("%d", n + 1);
  gchar *assign[] = { program, "assign", (gchar *) app, ws, NULL };
  gchar *forget[] = { program, "assign", "forget", (gchar *) app, NULL };
  GError *error = NULL;

  /* siempre visible: también la ventana del ícono, como en su menú */
  if (n == ASSIGNED_STICKY && window != NULL)
    {
      if (on)
        wnck_window_stick (window);
      else
        wnck_window_unstick (window);
    }

  if (program != NULL
      && !g_spawn_async (NULL, on ? assign : forget,
                         NULL, G_SPAWN_STDOUT_TO_DEV_NULL, NULL, NULL, NULL, &error))
    {
      g_warning ("xfspaces assign: %s", error->message);
      g_error_free (error);
    }
  g_free (ws);
  g_free (program);
}


/* ---- atajos de teclado de los workspaces: los busca el programa xfspaces
 * ("xfspaces shortcuts --tsv"), que también los traduce */

static void
xfspaces_open_shortcut_settings (GtkMenuItem *item,
                                 gpointer     data)
{
  const gchar *program = g_object_get_data (G_OBJECT (item), "xfspaces-settings");
  gchar *argv[] = { (gchar *) program, NULL };
  GError *error = NULL;

  if (!g_spawn_async (NULL, argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, &error))
    {
      g_warning ("xfspaces: %s", error->message);
      g_error_free (error);
    }
}

/* Un ítem que abre la configuración de los atajos (program). */
static GtkWidget *
xfspaces_shortcut_item (const gchar *text,
                        const gchar *accel,
                        const gchar *program)
{
  GtkWidget *item = gtk_menu_item_new_with_label (text);
  guint key = 0;
  GdkModifierType mods = 0;

  if (accel != NULL)
    gtk_accelerator_parse (accel, &key, &mods);
  if (key != 0)
    gtk_accel_label_set_accel (GTK_ACCEL_LABEL (gtk_bin_get_child (GTK_BIN (item))), key, mods);
  g_object_set_data_full (G_OBJECT (item), "xfspaces-settings", g_strdup (program), g_free);
  g_signal_connect (item, "activate", G_CALLBACK (xfspaces_open_shortcut_settings), NULL);
  return item;
}

/* Llena el submenú con los atajos, por grupo y con la tecla a la derecha. */
static void
xfspaces_fill_shortcuts (GtkMenuItem *parent,
                         gpointer     data)
{
  GtkWidget *menu = gtk_menu_item_get_submenu (parent);
  gchar *program = xfspaces_find_program ();
  gchar *argv[] = { program, "shortcuts", "--tsv", NULL };
  gchar *out = NULL, *group = NULL;
  GList *children, *li;
  gboolean any = FALSE;

  children = gtk_container_get_children (GTK_CONTAINER (menu));
  for (li = children; li != NULL; li = li->next)
    gtk_widget_destroy (li->data);
  g_list_free (children);

  if (program != NULL
      && g_spawn_sync (NULL, argv, NULL, G_SPAWN_STDERR_TO_DEV_NULL, NULL, NULL, &out, NULL,
                       NULL, NULL) && out != NULL)
    {
      gchar **lines = g_strsplit (out, "\n", -1);
      gchar **line;

      for (line = lines; *line != NULL; line++)
        {
          /* tipo, grupo, etiqueta y atajo */
          gchar **f = g_strsplit (*line, "\t", 4);

          if (g_strv_length (f) == 4)
            {
              if (g_strcmp0 (group, f[1]) != 0)
                {
                  GtkWidget *title = gtk_menu_item_new_with_label (f[1]);

                  if (group != NULL)
                    gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
                  gtk_widget_set_sensitive (title, FALSE);
                  gtk_menu_shell_append (GTK_MENU_SHELL (menu), title);
                  g_free (group);
                  group = g_strdup (f[1]);
                }
              gtk_menu_shell_append (GTK_MENU_SHELL (menu), xfspaces_shortcut_item (
                f[2], f[3], g_strcmp0 (f[0], "command") == 0 ? SHORTCUTS_COMMANDS
                                                             : SHORTCUTS_XFWM4));
              any = TRUE;
            }
          g_strfreev (f);
        }
      g_strfreev (lines);
    }
  if (!any)
    {
      GtkWidget *none = gtk_menu_item_new_with_label (_("There are no workspace shortcuts."));

      gtk_widget_set_sensitive (none, FALSE);
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), none);
    }
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
  gtk_menu_shell_append (GTK_MENU_SHELL (menu),
                         xfspaces_shortcut_item (_("Configure shortcuts…"), NULL, SHORTCUTS_XFWM4));
  gtk_widget_show_all (menu);
  g_free (group);
  g_free (out);
  g_free (program);
}

/* "Atajos de workspaces", con su submenú: se llena al pasar el mouse, así
 * muestra siempre los atajos actuales. */
GtkWidget *
xfspaces_shortcuts_item (void)
{
  GtkWidget *item = gtk_menu_item_new_with_mnemonic (_("Workspace _shortcuts"));

  gtk_menu_item_set_submenu (GTK_MENU_ITEM (item), gtk_menu_new ());
  g_signal_connect (item, "select", G_CALLBACK (xfspaces_fill_shortcuts), NULL);
  return item;
}

/* "Configuración de los workspaces…", en el menú del panel y en el de cada
 * ícono. */
GtkWidget *
xfspaces_workspace_settings_item (Xfspaces *xs)
{
  GtkWidget *item = gtk_menu_item_new_with_mnemonic (_("_Workspace settings…"));

  g_signal_connect (item, "activate", G_CALLBACK (xfspaces_open_workspace_settings), xs);
  return item;
}

static void
xfspaces_properties_activate (GtkMenuItem *item,
                              Xfspaces    *xs)
{
  xfspaces_configure (xs->plugin, xs);
}

/* Al final del menú de la ventana, lo del plugin en el menú del panel (el
 * del clic derecho fuera de los íconos): Configuración de los workspaces… y
 * Propiedades. */
void
xfspaces_properties_menu_item (Xfspaces  *xs,
                               GtkWidget *menu)
{
  GtkWidget *item;

  /* con su ícono, como en el menú del panel (GtkImageMenuItem, igual que él) */
  G_GNUC_BEGIN_IGNORE_DEPRECATIONS
  item = gtk_image_menu_item_new_with_mnemonic (_("_Properties"));
  gtk_image_menu_item_set_image (GTK_IMAGE_MENU_ITEM (item),
                                 gtk_image_new_from_icon_name ("document-properties",
                                                               GTK_ICON_SIZE_MENU));
  G_GNUC_END_IGNORE_DEPRECATIONS

  g_signal_connect (item, "activate", G_CALLBACK (xfspaces_properties_activate), xs);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), xfspaces_shortcuts_item ());
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), xfspaces_workspace_settings_item (xs));
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), item);
  gtk_widget_show_all (menu);
}

/* Un ítem que fija la aplicación de la ventana a n (un workspace o
 * ASSIGNED_STICKY) o, al desmarcarlo, la olvida. */
static GtkWidget *
xfspaces_assign_item (const gchar *text,
                      const gchar *tooltip,
                      gboolean     active,
                      const gchar *app,
                      WnckWindow  *window,
                      gint         n)
{
  GtkWidget *item = gtk_check_menu_item_new_with_label (text);

  gtk_check_menu_item_set_active (GTK_CHECK_MENU_ITEM (item), active);
  g_object_set_data_full (G_OBJECT (item), "xfspaces-app", g_strdup (app), g_free);
  g_object_set_data (G_OBJECT (item), "xfspaces-ws", GINT_TO_POINTER (n));
  g_object_set_data_full (G_OBJECT (item), "xfspaces-window", g_object_ref (window),
                          g_object_unref);
  gtk_widget_set_tooltip_text (item, tooltip);
  g_signal_connect (item, "toggled", G_CALLBACK (xfspaces_assign_toggled), NULL);
  return item;
}

/* En el menú de la ventana, para su aplicación: "Abrir siempre en este
 * workspace" (no en las que están en todos) y "Siempre visible". */
void
xfspaces_assign_menu_item (Xfspaces   *xs,
                           GtkWidget  *menu,
                           WnckWindow *window,
                           gint        n)
{
  const gchar *app = xfspaces_app_name (window);
  gchar *program = xfspaces_find_program ();
  WnckWorkspace *other;
  gint assigned;
  gchar *text;

  if (program == NULL || app == NULL
      || wnck_window_get_window_type (window) != WNCK_WINDOW_NORMAL)
    {
      g_free (program);
      return;
    }
  g_free (program);

  assigned = xfspaces_assigned_workspace (app);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());

  if (!wnck_window_is_pinned (window))
    {
      other = assigned >= 0 && assigned != n ? wnck_screen_get_workspace (xs->screen, assigned)
                                             : NULL;
      text = other != NULL
             ? g_strdup_printf (_("Always open on this workspace (now: %s)"),
                                wnck_workspace_get_name (other))
             : assigned == ASSIGNED_STICKY
             ? g_strdup (_("Always open on this workspace (now: always visible)"))
             : g_strdup (_("Always open on this workspace"));
      gtk_menu_shell_append (GTK_MENU_SHELL (menu), xfspaces_assign_item (
        text, _("The application's first window will open on this workspace, even if you "
                "launch it from another one or it starts on its own at login."),
        assigned == n, app, window, n));
      g_free (text);
    }

  gtk_menu_shell_append (GTK_MENU_SHELL (menu), xfspaces_assign_item (
    _("Always visible (on all workspaces)"),
    _("This window and the ones the application opens will be shown on all workspaces. "
      "Unlike the option at the top of the menu, the application is remembered."),
    assigned == ASSIGNED_STICKY, app, window, ASSIGNED_STICKY));
  gtk_widget_show_all (menu);
}
