#include "xfspaces-plugin.h"

/* La configuración del plugin, en xfconf (canal xfce4-panel, en
 * /plugins/plugin-N): leerla, heredar la del selector nativo y reaccionar a
 * sus cambios. */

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

static const gchar *style_attrs[N_STYLE_ATTRS] = {
  "background", "hover-background", "font", "color" };

static const gchar *style_states[N_STYLE_STATES] = { "active", "inactive" };

static const gchar *name_positions[] = { "auto", "inline", "top", "bottom" };


static gchar *
xfspaces_prop (Xfspaces    *xs,
               const gchar *name)
{
  return g_strconcat (xs->base, "/", name, NULL);
}

/* Un número de xfconf de cualquier tipo entero (el diálogo los guarda como
 * uint; xfconf_channel_get_int no convierte y daría def). */
static gint
xfspaces_get_number (XfconfChannel *channel,
                     const gchar   *property,
                     gint           def)
{
  GValue value = G_VALUE_INIT, number = G_VALUE_INIT;
  gint result = def;

  if (!xfconf_channel_get_property (channel, property, &value))
    return def;
  g_value_init (&number, G_TYPE_INT);
  if (g_value_transform (&value, &number))
    result = g_value_get_int (&number);
  g_value_unset (&number);
  g_value_unset (&value);
  return result;
}

void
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
  GET (show_status, "show-status",       xfconf_channel_get_bool, DEFAULT_SHOW_STATUS);
  GET (show_pager,  "show-pager",        xfconf_channel_get_bool, DEFAULT_SHOW_PAGER);
  GET (button_width, "button-width",     xfconf_channel_get_uint, DEFAULT_BUTTON_WIDTH);
  GET (label_angle, "label-angle",       xfconf_channel_get_uint, DEFAULT_LABEL_ANGLE);
  GET (custom_style, "custom-style",     xfconf_channel_get_bool, DEFAULT_CUSTOM_STYLE);
  GET (separators,  "separators",        xfconf_channel_get_bool, DEFAULT_SEPARATORS);
  GET (mini_names,  "miniature-names",   xfconf_channel_get_bool, DEFAULT_MINI_NAMES);
  GET (mini_wallpaper, "miniature-wallpaper", xfconf_channel_get_bool, DEFAULT_MINI_BG);
  GET (icon_view,   "icon-view",         xfconf_channel_get_bool, DEFAULT_ICON_VIEW);
  GET (icons_row,   "icons-single-row",  xfconf_channel_get_bool, DEFAULT_ICONS_ROW);
  GET (icons_reserve, "icons-reserve",   xfconf_channel_get_uint, DEFAULT_ICONS_RESERVE);
  GET (hide_pinned, "icons-hide-pinned", xfconf_channel_get_bool, DEFAULT_HIDE_PINNED);
  GET (window_menu, "icons-window-menu", xfconf_channel_get_bool, DEFAULT_WINDOW_MENU);
  GET (icons_drag,  "icons-drag",        xfconf_channel_get_bool, DEFAULT_ICONS_DRAG);
  GET (hide_minimized, "icons-hide-minimized", xfconf_channel_get_bool, DEFAULT_HIDE_MINIMIZED);
  GET (padding,     "button-padding",    xfspaces_get_number, -1);
  GET (icons_padding, "icons-padding",   xfspaces_get_number, -1);
  GET (single,      "single-button",     xfconf_channel_get_bool, DEFAULT_SINGLE);
  GET (attention,   "attention",         xfconf_channel_get_bool, DEFAULT_ATTENTION);
#undef GET

  {
    guint st, at;

    for (st = 0; st < N_STYLE_STATES; st++)
      for (at = 0; at < N_STYLE_ATTRS; at++)
        {
          gchar *name = g_strdup_printf ("%s-%s", style_states[st], style_attrs[at]);

          p = xfspaces_prop (xs, name);
          g_free (xs->style[st][at]);
          xs->style[st][at] = xfconf_channel_get_string (xs->channel, p, NULL);
          g_free (p);
          g_free (name);
        }
  }

  p = xfspaces_prop (xs, "name-position");
  {
    gchar *pos = xfconf_channel_get_string (xs->channel, p, "auto");
    guint i;

    xs->name_pos = NAME_POS_AUTO;
    for (i = 0; i < G_N_ELEMENTS (name_positions); i++)
      if (g_strcmp0 (pos, name_positions[i]) == 0)
        xs->name_pos = i;
    g_free (pos);
  }
  g_free (p);

  p = xfspaces_prop (xs, "click-action");
  {
    gchar *action = xfconf_channel_get_string (xs->channel, p, CLICK_NEXT);

    xs->click_list = g_strcmp0 (action, CLICK_LIST) == 0;
    g_free (action);
  }
  g_free (p);

  xs->rows = CLAMP (xs->rows, 1, 50);
  /* la vista de íconos no lleva fondo de pantalla */
  xs->mini_icons = xs->icon_view;
  if (xs->icon_view)
    xs->mini_wallpaper = FALSE;
  xs->button_width = MIN (xs->button_width, MAX_BUTTON_WIDTH);
  xs->icons_reserve = MIN (xs->icons_reserve, MAX_ICONS_RESERVE);
  if (xs->label_angle != 0 && xs->label_angle != 90)
    xs->label_angle = DEFAULT_LABEL_ANGLE;
}

/* Un plugin recién agregado (sin configuración propia) copia la del primer
 * selector nativo del panel, para verse igual que él desde el principio. */
void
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

void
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
