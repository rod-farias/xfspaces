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


/* ---- agregar un workspace después de uno, quitarlo o guardarlo: lo hace el
 * programa xfspaces ("insert", "remove" y "save"), que mantiene en orden lo de cada workspace
 * y pausa el daemon mientras tanto */

static void
xfspaces_run_workspace_command (const gchar *command,
                                gint         n)
{
  gchar *program = xfspaces_find_program ();
  gchar *ws = g_strdup_printf ("%d", n + 1);
  gchar *argv[] = { program, (gchar *) command, ws, NULL };
  GError *error = NULL;

  if (program != NULL
      && !g_spawn_async (NULL, argv, NULL,
                         G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
                         NULL, NULL, NULL, &error))
    {
      g_warning ("xfspaces %s: %s", command, error->message);
      g_error_free (error);
    }
  g_free (ws);
  g_free (program);
}

static void
xfspaces_insert_activate (GtkMenuItem *item,
                          Xfspaces    *xs)
{
  gint n = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (item), "xfspaces-ws"));

  if (n >= 0 && n < wnck_screen_get_workspace_count (xs->screen))
    xfspaces_run_workspace_command ("insert", n);
}

/* Pide confirmación, como el menú de xfspaces. */
static void
xfspaces_remove_activate (GtkMenuItem *item,
                          Xfspaces    *xs)
{
  gint n = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (item), "xfspaces-ws"));
  gint count = wnck_screen_get_workspace_count (xs->screen);
  WnckWorkspace *workspace, *neighbor;
  GtkWidget *dialog;
  gint answer;

  if (n < 0 || n >= count || count < 2 || xs->auto_fixed <= 0 || n < xs->auto_fixed)
    return;
  workspace = wnck_screen_get_workspace (xs->screen, n);
  neighbor = wnck_screen_get_workspace (xs->screen, n > 0 ? n - 1 : n + 1);
  dialog = gtk_message_dialog_new (NULL, GTK_DIALOG_MODAL, GTK_MESSAGE_QUESTION,
                                   GTK_BUTTONS_NONE, _("Remove «%s»?"),
                                   wnck_workspace_get_name (workspace));
  gtk_message_dialog_format_secondary_text (
    GTK_MESSAGE_DIALOG (dialog),
    _("Its windows and desktop icons go to «%s». The workspaces after it move up one "
      "place, with their names, wallpapers, icons, applications and actions; its own "
      "name, wallpaper and actions are removed. Shortcuts like \"go to workspace 3\" then "
      "go to the one that is third. You can undo it right after."),
    wnck_workspace_get_name (neighbor));
  gtk_dialog_add_buttons (GTK_DIALOG (dialog), _("_Cancel"), GTK_RESPONSE_CANCEL,
                          _("_Remove"), GTK_RESPONSE_OK, NULL);
  gtk_dialog_set_default_response (GTK_DIALOG (dialog), GTK_RESPONSE_CANCEL);
  gtk_window_set_title (GTK_WINDOW (dialog), "xfspaces");
  gtk_window_set_screen (GTK_WINDOW (dialog), gtk_widget_get_screen (GTK_WIDGET (xs->plugin)));
  gtk_window_set_position (GTK_WINDOW (dialog), GTK_WIN_POS_CENTER);
  xfce_panel_plugin_block_menu (xs->plugin);
  answer = gtk_dialog_run (GTK_DIALOG (dialog));
  gtk_widget_destroy (dialog);
  xfce_panel_plugin_unblock_menu (xs->plugin);
  /* el workspace pudo cambiar de lugar mientras se preguntaba */
  if (answer == GTK_RESPONSE_OK && n < wnck_screen_get_workspace_count (xs->screen)
      && wnck_screen_get_workspace (xs->screen, n) == workspace)
    xfspaces_run_workspace_command ("remove", n);
}

/* ¿Tiene el workspace ventanas que guardar? Las normales, no las fijas en
 * todos (como xfspaces save). */
static gboolean
xfspaces_has_windows (Xfspaces      *xs,
                      WnckWorkspace *workspace)
{
  GList *l;

  for (l = wnck_screen_get_windows (xs->screen); l != NULL; l = l->next)
    {
      WnckWindow *window = l->data;

      if (wnck_window_get_window_type (window) == WNCK_WINDOW_NORMAL
          && !wnck_window_is_pinned (window)
          && wnck_window_get_workspace (window) == workspace)
        return TRUE;
    }
  return FALSE;
}

/* Guardar un workspace para después y cerrar sus ventanas: lo hace el programa
 * xfspaces ("save"). Pide confirmación, como el menú de xfspaces. */
static void
xfspaces_save_activate (GtkMenuItem *item,
                        Xfspaces    *xs)
{
  gint n = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (item), "xfspaces-ws"));
  WnckWorkspace *workspace;
  GtkWidget *dialog;
  gint answer;

  if (n < 0 || n >= wnck_screen_get_workspace_count (xs->screen))
    return;
  workspace = wnck_screen_get_workspace (xs->screen, n);
  dialog = gtk_message_dialog_new (NULL, GTK_DIALOG_MODAL, GTK_MESSAGE_QUESTION,
                                   GTK_BUTTONS_NONE, _("Save «%s» and close its windows?"),
                                   wnck_workspace_get_name (workspace));
  gtk_message_dialog_format_secondary_text (
    GTK_MESSAGE_DIALOG (dialog), "%s",
    _("Its applications are noted so you can open them again later, from Restore in "
      "the xfspaces menu, in Properties → Workspaces or with xfspaces restore. Only the "
      "applications are reopened: not their documents or tabs, unless the application "
      "restores them itself."));
  gtk_dialog_add_buttons (GTK_DIALOG (dialog), _("_Cancel"), GTK_RESPONSE_CANCEL,
                          _("_Save and close"), GTK_RESPONSE_OK, NULL);
  gtk_dialog_set_default_response (GTK_DIALOG (dialog), GTK_RESPONSE_OK);
  gtk_window_set_title (GTK_WINDOW (dialog), "xfspaces");
  gtk_window_set_screen (GTK_WINDOW (dialog), gtk_widget_get_screen (GTK_WIDGET (xs->plugin)));
  gtk_window_set_position (GTK_WINDOW (dialog), GTK_WIN_POS_CENTER);
  xfce_panel_plugin_block_menu (xs->plugin);
  answer = gtk_dialog_run (GTK_DIALOG (dialog));
  gtk_widget_destroy (dialog);
  xfce_panel_plugin_unblock_menu (xs->plugin);
  /* el workspace pudo cambiar de lugar mientras se preguntaba */
  if (answer == GTK_RESPONSE_OK && n < wnck_screen_get_workspace_count (xs->screen)
      && wnck_screen_get_workspace (xs->screen, n) == workspace)
    xfspaces_run_workspace_command ("save", n);
}

/* Los ítems para el workspace n (o, con n < 0, ocultos): el nombre en el
 * texto, quitar desactivado si es fijo y guardar si no tiene ventanas. */
static void
xfspaces_set_workspace_items (Xfspaces  *xs,
                              GtkWidget *insert,
                              GtkWidget *remove,
                              GtkWidget *save,
                              gint       n)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);
  WnckWorkspace *workspace = n >= 0 && n < count && n != xs->spare
                             ? wnck_screen_get_workspace (xs->screen, n) : NULL;
  gboolean removable;
  gchar *text;

  n = workspace != NULL ? n : -1;
  g_object_set_data (G_OBJECT (insert), "xfspaces-ws", GINT_TO_POINTER (n));
  g_object_set_data (G_OBJECT (remove), "xfspaces-ws", GINT_TO_POINTER (n));
  g_object_set_data (G_OBJECT (save), "xfspaces-ws", GINT_TO_POINTER (n));
  gtk_widget_set_visible (insert, workspace != NULL);
  gtk_widget_set_visible (remove, workspace != NULL);
  gtk_widget_set_visible (save, workspace != NULL);
  if (workspace == NULL)
    return;
  text = g_strdup_printf (_("Add a workspace after «%s»"), wnck_workspace_get_name (workspace));
  gtk_menu_item_set_label (GTK_MENU_ITEM (insert), text);
  g_free (text);
  text = g_strdup_printf (_("Remove «%s»…"), wnck_workspace_get_name (workspace));
  gtk_menu_item_set_label (GTK_MENU_ITEM (remove), text);
  g_free (text);
  /* solo uno automático: los fijos (y todos, sin automáticos o en pausa) se
   * quitan en Propiedades, como en el menú de xfspaces */
  removable = count > 1 && xs->auto_fixed > 0 && n >= xs->auto_fixed;
  gtk_widget_set_sensitive (remove, removable);
  gtk_widget_set_tooltip_text (remove, removable ? NULL
    : _("Only an automatic workspace can be removed from here. Fixed workspaces "
        "are removed in Properties → Workspaces."));
  text = g_strdup_printf (_("Save «%s» and close its windows…"),
                          wnck_workspace_get_name (workspace));
  gtk_menu_item_set_label (GTK_MENU_ITEM (save), text);
  g_free (text);
  gtk_widget_set_sensitive (save, xfspaces_has_windows (xs, workspace));
}

static void
xfspaces_new_workspace_items (Xfspaces   *xs,
                              GtkWidget **insert,
                              GtkWidget **remove,
                              GtkWidget **save)
{
  *insert = gtk_menu_item_new_with_label ("");
  *remove = gtk_menu_item_new_with_label ("");
  *save = gtk_menu_item_new_with_label ("");
  g_signal_connect (*insert, "activate", G_CALLBACK (xfspaces_insert_activate), xs);
  g_signal_connect (*remove, "activate", G_CALLBACK (xfspaces_remove_activate), xs);
  g_signal_connect (*save, "activate", G_CALLBACK (xfspaces_save_activate), xs);
}

/* En el menú de una ventana (vista de íconos): para su workspace n. */
void
xfspaces_workspace_menu_items (Xfspaces  *xs,
                               GtkWidget *menu,
                               gint       n)
{
  GtkWidget *insert, *remove, *save;

  xfspaces_new_workspace_items (xs, &insert, &remove, &save);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), gtk_separator_menu_item_new ());
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), insert);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), remove);
  gtk_menu_shell_append (GTK_MENU_SHELL (menu), save);
  gtk_widget_show_all (menu);
  xfspaces_set_workspace_items (xs, insert, remove, save, n);
}

/* En el menú del panel: se ajustan al workspace del clic derecho (ver
 * xfspaces_add_action_widget). */
void
xfspaces_panel_menu_items (Xfspaces *xs)
{
  xfspaces_new_workspace_items (xs, &xs->insert_item, &xs->remove_item, &xs->save_item);
  xs->workspace_sep = gtk_separator_menu_item_new ();
  xfce_panel_plugin_menu_insert_item (xs->plugin, GTK_MENU_ITEM (xs->insert_item));
  xfce_panel_plugin_menu_insert_item (xs->plugin, GTK_MENU_ITEM (xs->remove_item));
  xfce_panel_plugin_menu_insert_item (xs->plugin, GTK_MENU_ITEM (xs->save_item));
  xfce_panel_plugin_menu_insert_item (xs->plugin, GTK_MENU_ITEM (xs->workspace_sep));
  xfspaces_set_workspace_items (xs, xs->insert_item, xs->remove_item, xs->save_item, -1);
  gtk_widget_set_visible (xs->workspace_sep, FALSE);
}

/* El workspace bajo el clic en un widget del plugin, o -1 (el ícono de
 * estado, el "+", fuera de las miniaturas). */
static gint
xfspaces_workspace_under (Xfspaces       *xs,
                          GtkWidget      *widget,
                          GdkEventButton *event)
{
  gint n = g_slist_index (xs->buttons, widget);

  if (n >= 0)
    return n;
  if (widget == xs->single_button)
    {
      WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);

      return active != NULL ? wnck_workspace_get_number (active) : -1;
    }
  if (widget == xs->pager && !GTK_IS_GRID (widget))
    return xfspaces_mini_workspace_at (xs, event->x, event->y);
  return -1;
}

static gboolean
xfspaces_action_press (GtkWidget      *widget,
                       GdkEventButton *event,
                       Xfspaces       *xs)
{
  if (event->button == 3 && event->type == GDK_BUTTON_PRESS && xs->insert_item != NULL)
    {
      gint n = xfspaces_workspace_under (xs, widget, event);

      xfspaces_set_workspace_items (xs, xs->insert_item, xs->remove_item, xs->save_item, n);
      gtk_widget_set_visible (xs->workspace_sep,
                              gtk_widget_get_visible (xs->insert_item));
    }
  return FALSE;
}

/* Un widget que abre el menú del panel con el clic derecho: antes, se anota
 * a qué workspace se le hizo, para agregar uno después, quitarlo o guardarlo. */
void
xfspaces_add_action_widget (Xfspaces  *xs,
                            GtkWidget *widget)
{
  g_signal_connect (widget, "button-press-event", G_CALLBACK (xfspaces_action_press), xs);
  xfce_panel_plugin_add_action_widget (xs->plugin, widget);
}
