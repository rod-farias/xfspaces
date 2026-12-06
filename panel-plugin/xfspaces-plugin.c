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
 * Junto al selector muestra el estado de xfspaces, como el ícono de Generic
 * Monitor al que reemplaza: un pin, atenuado si el daemon está en pausa, con
 * el estado de cada característica en el tooltip ("xfspaces tooltip") y el
 * menú de xfspaces ("xfspaces menu") al hacer clic. El selector se puede
 * ocultar (show-pager); entonces el pin se muestra siempre.
 *
 * "Propiedades" abre "xfspaces preferences": las opciones de xfspaces (las
 * del menú del ícono de Generic Monitor) y las de este selector. El diálogo
 * escribe en xfconf y el plugin se actualiza al ver el cambio.
 *
 * Solo X11, como xfspaces (usa libwnck).
 */

#include <math.h>
#include <stdlib.h>
#include <string.h>

#include <glib/gi18n-lib.h>
#include <gtk/gtk.h>
#include <gdk/gdkx.h>
#include <libxfce4panel/libxfce4panel.h>
#include <xfconf/xfconf.h>
#define WNCK_I_KNOW_THIS_IS_UNSTABLE
#include <libwnck/libwnck.h>

#define PANEL_CHANNEL        "xfce4-panel"
#define WORKSPACE_SETTINGS   "xfwm4-workspace-settings"
/* donde se cambian los atajos: los del gestor de ventanas y los de comandos */
#define SHORTCUTS_XFWM4      "xfwm4-settings"
#define SHORTCUTS_COMMANDS   "xfce4-keyboard-settings"

/* Valores por defecto del selector nativo (en X11). */
#define DEFAULT_SCROLLING    TRUE
#define DEFAULT_WRAP         FALSE
#define DEFAULT_MINIATURE    TRUE
#define DEFAULT_ROWS         1
/* lo mínimo que mide una fila (columna en un panel vertical) de workspaces:
 * con más filas de las que caben así, se usan las que caben */
#define MIN_LINE_BUTTONS     20
#define MIN_LINE_MINI        24
#define DEFAULT_NUMBERING    FALSE
/* Propias de este plugin. */
#define DEFAULT_SHOW_STATUS  TRUE
#define DEFAULT_SHOW_PAGER   TRUE    /* sin selector, el pin se muestra siempre */
#define DEFAULT_BUTTON_WIDTH 0       /* 0: el del nombre más largo */
#define MAX_BUTTON_WIDTH     1000
/* Giro del texto de los botones en un panel vertical: 270 (de arriba hacia
 * abajo, como el selector nativo), 90 (de abajo hacia arriba) o 0. */
#define DEFAULT_LABEL_ANGLE  270
#define DEFAULT_CUSTOM_STYLE FALSE   /* FALSE: el estilo del tema */
#define DEFAULT_SEPARATORS   FALSE   /* líneas entre los botones y en los bordes */
#define DEFAULT_MINI_NAMES   TRUE    /* el nombre dentro de cada miniatura */
#define DEFAULT_MINI_BG      TRUE    /* el fondo de pantalla en cada miniatura */
/* Dónde va el nombre en las miniaturas y en la vista de íconos: automático,
 * en línea (en las miniaturas, encima de ellas; en la de íconos, a su
 * izquierda), arriba o abajo. Automático, en un panel horizontal: arriba si
 * caben el nombre y NAME_AUTO_ROOM píxeles bajo él; si no (un panel
 * delgado), en línea. En uno vertical, arriba: la franja alarga el workspace
 * a lo largo del panel, que no tiene límite. */
typedef enum { NAME_POS_AUTO, NAME_POS_INLINE, NAME_POS_TOP, NAME_POS_BOTTOM } XfspacesNamePos;
static const gchar *name_positions[] = { "auto", "inline", "top", "bottom" };
#define NAME_AUTO_ROOM       16
/* Vista de íconos: como las miniaturas, pero con un ícono por aplicación en
 * vez de las ventanas a escala, y sin fondo de pantalla. Manda sobre
 * miniature-view, como el botón único. */
#define DEFAULT_ICON_VIEW    FALSE
#define DEFAULT_ICONS_ROW    FALSE   /* panel horizontal: los íconos en una fila */
#define DEFAULT_HIDE_PINNED  FALSE   /* sin las ventanas que están en todos los workspaces */
#define DEFAULT_WINDOW_MENU  TRUE    /* clic derecho en un ícono: el menú de su ventana */
#define DEFAULT_ICONS_DRAG   TRUE    /* arrastrar un ícono a otro workspace */
#define DEFAULT_HIDE_MINIMIZED FALSE /* sin las ventanas minimizadas (si no, atenuadas) */
#define MINIMIZED_ALPHA      0.45
/* Avisos: un punto en la esquina de los workspaces (que no son el activo) con
 * una ventana que pide atención (urgente, o que pide el foco). En la vista de
 * íconos va sobre el ícono de esa aplicación. */
#define DEFAULT_ATTENTION    TRUE
#define ATTENTION_FALLBACK   "#f57900"  /* si el tema no tiene warning_color */
/* Workspaces automáticos (del daemon): el vacío del final se muestra como un
 * "+" angosto, a lo largo del panel. */
#define SPARE_LENGTH         18
#define SPARE_ALPHA          0.6
/* Separación: relleno a los lados de cada workspace (izquierda y derecha en un
 * panel horizontal, arriba y abajo en uno vertical). Sin la propiedad, en la
 * vista de íconos es ICONS_PADDING y en las demás no se agrega nada. */
#define ICONS_PADDING        6
#define MAX_PADDING          50
#define MINI_ICON_MAX        22      /* tamaño de esos íconos: a lo más */
#define MINI_ICON_MIN        8       /* y al menos; si no caben así, no van */
#define MINI_ICON_GAP        2
/* Las ventanas siempre visibles van al final de cada workspace, tras una
 * línea tenue con este espacio de más; y, con íconos de PINNED_MARK_MIN
 * píxeles o más, con una esquina marcada abajo a la izquierda. */
#define MINI_ICON_SEP        4
#define PINNED_MARK_MIN      16

/* Fondos de pantalla, como los guarda xfdesktop 4.20. */
#define DESKTOP_CHANNEL      "xfce4-desktop"
#define BG_IMAGE_MAX         1024    /* lado mayor de las imágenes en memoria */
enum { BG_COLOR_SOLID, BG_COLOR_HORIZ, BG_COLOR_VERT, BG_COLOR_TRANSPARENT };
enum { BG_IMAGE_NONE, BG_IMAGE_CENTERED, BG_IMAGE_TILED, BG_IMAGE_STRETCHED,
       BG_IMAGE_SCALED, BG_IMAGE_ZOOMED, BG_IMAGE_SPANNING };
/* La imagen de xfdesktop sin last-image depende de cómo se compiló: la de
 * Xubuntu o la de XFCE. */
static const gchar *default_backdrops[] = {
  "/usr/share/xfce4/backdrops/xubuntu-wallpaper.png",
  "/usr/share/backgrounds/xfce/xfce-x.svg",
  "/usr/share/backgrounds/xfce/xfce-shapes.svg",
};
/* Botón único: manda sobre miniature-view (que es del selector nativo). */
#define DEFAULT_SINGLE       FALSE
#define CLICK_NEXT           "next"  /* clic: ir al siguiente workspace */
#define CLICK_LIST           "list"  /* clic: la lista de workspaces */

/* Los separadores: líneas de 1 px del color de la letra del panel, tenue, un
 * poco más cortas que el panel. */
#define SEPARATOR_ALPHA      0.25
#define SEPARATOR_MARGIN     4
/* Entre miniaturas, el espacio a lo largo del panel: 1 px, o con separador,
 * la línea con 1 px libre a cada lado. */
#define MINI_GAP             1
#define MINI_GAP_SEPARATOR   3

/* Estilo personalizado de los botones: fondo, fondo con el mouse encima, letra
 * y color de la letra, para el botón del workspace activo y para los demás. Cada uno es una cadena en
 * xfconf ("<estado>-<atributo>"); vacía, ese atributo queda como en el tema. */
enum { STYLE_ACTIVE, STYLE_INACTIVE, N_STYLE_STATES };
enum { STYLE_BACKGROUND, STYLE_HOVER, STYLE_FONT, STYLE_COLOR, N_STYLE_ATTRS };
static const gchar *style_states[N_STYLE_STATES] = { "active", "inactive" };
static const gchar *style_attrs[N_STYLE_ATTRS] = {
  "background", "hover-background", "font", "color" };

/* El pin de estado, el mismo del ícono de Generic Monitor. */
#define STATUS_ICON          "view-pin-symbolic"
#define STATUS_OPACITY_OFF   0.35
/* Respaldo del monitor del archivo de PID: detecta un daemon que murió sin
 * borrarlo. */
#define STATUS_POLL_SECONDS  3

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

/* Cómo se muestra un nombre que no cabe: el texto completo con la letra
 * del panel o más chica; si no, solo el número (con la numeración activa)
 * o el nombre acortado. */
typedef enum { NAME_FULL, NAME_NUMBER, NAME_SHORT } XfspacesNameForm;
static const gdouble name_scales[] = { 1.0, 0.85, 0.7 };

typedef struct
{
  XfcePanelPlugin *plugin;
  XfconfChannel   *channel;
  gchar           *base;          /* /plugins/plugin-N */

  WnckHandle      *handle;
  WnckScreen      *screen;
  gint             layout_token;  /* dueño del _NET_DESKTOP_LAYOUT (vista de botones) */

  GtkWidget       *box;           /* el pin de estado y el selector */
  GtkWidget       *pager;         /* GtkGrid de botones, o GtkDrawingArea de miniaturas */
  GSList          *buttons;       /* botones, en el orden de los workspaces */
  guint            rebuild_id;
  GSList          *child_watches; /* diálogos de Propiedades abiertos */

  /* estado de xfspaces */
  GtkWidget       *status;        /* botón con el pin */
  GtkWidget       *status_image;
  gint             daemon_active; /* -1: aún no se sabe */
  gchar           *pid_file;
  GFileMonitor    *pid_monitor;
  guint            poll_id;
  gchar           *tooltip;       /* salida de "xfspaces tooltip" */
  gchar           *auto_file;     /* workspaces automáticos: cuántos son fijos */
  GFileMonitor    *auto_monitor;
  gint             auto_fixed;    /* 0: desactivados (o xfspaces en pausa) */
  gint             spare;         /* el "+" de los automáticos: después del último
                                   * workspace (su número sería el siguiente), o -1 */
  gint             create_count;  /* el "+" pidió un workspace: los que había, o 0 */
  WnckWindow      *create_window; /* …y la ventana que va a él, o NULL */
  gboolean         create_go;     /* …y si se va a él */
  guint            create_timeout;
  GCancellable    *tooltip_cancel;/* != NULL: hay una consulta en curso */

  /* configuración */
  gboolean         scrolling;
  gboolean         wrap;
  gboolean         miniature;
  guint            rows;
  guint            lines;         /* las filas que se usan: las que caben */
  gboolean         numbering;
  gboolean         show_status;
  gboolean         show_pager;
  guint            button_width;  /* píxeles; 0: automático */
  guint            label_angle;   /* en panel vertical: 270, 90 o 0 */
  gboolean         custom_style;
  gboolean         separators;
  gboolean         mini_names;    /* el nombre dentro de cada miniatura (sin
                                   * él, con la numeración, solo el número) */
  gboolean         mini_wallpaper;/* el fondo de pantalla en cada miniatura */
  gboolean         icon_view;     /* vista de íconos */
  gboolean         icons_row;     /* en ella, panel horizontal: todo en una fila */
  gboolean         hide_pinned;   /* y sin las ventanas siempre visibles */
  gboolean         window_menu;   /* y con el menú de la ventana en el clic derecho */
  gboolean         icons_drag;    /* y arrastrando un ícono se mueve su ventana */
  gboolean         hide_minimized;/* y sin las ventanas minimizadas */
  gboolean         attention;     /* avisos de las ventanas que piden atención */
  gint             padding;       /* separación de los botones; -1: la del tema */
  gint             icons_padding; /* separación en la vista de íconos; -1: la por defecto */
  gboolean         mini_icons;    /* se dibujan íconos (= icon_view) */
  GArray          *row_rects;     /* en una fila: x y ancho de cada workspace */
  GArray          *row_left;      /* y el ancho de su nombre, a la izquierda */
  XfspacesNamePos  name_pos;      /* dónde va el nombre (la opción) */
  XfspacesNamePos  name_place;    /* y dónde quedó (último dibujo; nunca AUTO) */
  gint             name_band;     /* alto de la franja del nombre, arriba o abajo
                                   * (último dibujo), o 0 */
  gint             name_left;     /* íconos en cuadrícula, en línea: el ancho del
                                   * nombre a su izquierda (último dibujo) */
  XfconfChannel   *desktop;       /* xfce4-desktop, para los fondos */
  GHashTable      *bg_images;     /* ruta -> GdkPixbuf reducido (NULL: no se pudo) */
  GPtrArray       *bg_surfaces;   /* por workspace: su fondo al tamaño de la miniatura */
  gint             bg_w, bg_h, bg_scale;
  gboolean         single;        /* botón único con el workspace activo */
  gboolean         click_list;    /* su clic muestra la lista (si no, el siguiente) */
  GtkWidget       *single_button;
  GtkWidget       *single_stack;  /* un nombre por workspace: mide lo del más largo */
  GtkWidget       *single_plus;   /* el "+" del vacío, junto al botón único */
  XfspacesNameForm label_form;    /* texto horizontal que no cabe en los botones: */
  gdouble          label_scale;   /* la forma y el tamaño de letra en que cabe */
  guint            fit_id;

  /* miniaturas: el mouse encima y el arrastre de una ventana a otro workspace */
  gint             hover_ws;      /* -1: ninguno */
  gint             press_ws;      /* -1: sin botón apretado */
  WnckWindow      *press_window;  /* la ventana bajo el clic (puntero débil) */
  gdouble          press_x, press_y;
  gdouble          drag_x, drag_y;
  gboolean         dragging;
  gboolean         ws_dragging;   /* se arrastra un workspace (para reordenarlo) */
  gint             btn_from;      /* vista de botones: el botón apretado, o -1 */
  gdouble          btn_x, btn_y;  /* …y dónde (en la pantalla) */
  gint             btn_target;    /* …y sobre cuál está al arrastrar, o -1 */
  GtkWidget       *sep_start;     /* en los bordes del plugin, y entre el pin */
  GtkWidget       *sep_status;    /* y el selector */
  GtkWidget       *sep_end;
  gchar           *style[N_STYLE_STATES][N_STYLE_ATTRS];
  GtkCssProvider  *css;           /* estilo personalizado (de toda la pantalla,
                                   * acotado al nombre de la grilla) */
} Xfspaces;

static void xfspaces_queue_rebuild (Xfspaces *xs);
static void xfspaces_status_icon_size (Xfspaces *xs);

/* ------------------------------------------------------------ configuración */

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
  if (xs->label_angle != 0 && xs->label_angle != 90)
    xs->label_angle = DEFAULT_LABEL_ANGLE;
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

/* ¿Se ven los botones de abajo hacia arriba (el primer workspace abajo)? */
static gboolean
xfspaces_bottom_to_top (Xfspaces *xs)
{
  return xs->show_pager && !xs->miniature && !xs->single && !xs->icon_view
         && xs->label_angle == 90
         && xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_VERTICAL;
}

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

static gchar *xfspaces_find_program (void);

/* Lleva el workspace from al lugar to, con todo lo suyo: lo hace el programa
 * xfspaces ("xfspaces reorder"), que pausa el daemon mientras tanto. */
static void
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

/* La letra de cada estado: la del layout (la del panel) o, con el estilo
 * personalizado, la elegida para ese estado (lo que no diga, como el tamaño,
 * queda como el del panel). */
static void
xfspaces_state_fonts (Xfspaces              *xs,
                      PangoLayout           *layout,
                      PangoFontDescription **fonts)
{
  guint st;

  for (st = 0; st < N_STYLE_STATES; st++)
    {
      const gchar *custom = xs->custom_style ? xs->style[st][STYLE_FONT] : NULL;

      fonts[st] = pango_font_description_copy (
        pango_context_get_font_description (pango_layout_get_context (layout)));
      if (custom != NULL && *custom != '\0')
        {
          PangoFontDescription *chosen = pango_font_description_from_string (custom);

          pango_font_description_merge (fonts[st], chosen, TRUE);
          pango_font_description_free (chosen);
        }
    }
}

/* ¿El nombre es su propio número (como los workspaces automáticos)? Entonces
 * con la numeración no se repite: "4", no "4 - 4". */
static gboolean
xfspaces_name_is_number (const gchar *name,
                         gint         number)
{
  gchar digits[16];

  g_snprintf (digits, sizeof digits, "%d", number + 1);
  return g_strcmp0 (name, digits) == 0;
}

/* El texto del botón de un workspace en esa forma (acortado es el completo:
 * el "…" lo pone la etiqueta). */
static gchar *
xfspaces_label_text (Xfspaces         *xs,
                     WnckWorkspace    *workspace,
                     XfspacesNameForm  form)
{
  const gchar *name = wnck_workspace_get_name (workspace);
  gint number = wnck_workspace_get_number (workspace);

  if (form == NAME_NUMBER)
    return g_strdup_printf ("%d", number + 1);
  if (name == NULL || *name == '\0')
    {
      gchar *fallback = g_strdup_printf (_("Workspace %d"), number + 1);
      gchar *text = xs->numbering ? g_strdup_printf ("%d - %s", number + 1, fallback)
                                  : g_strdup (fallback);

      g_free (fallback);
      return text;
    }
  return xs->numbering && !xfspaces_name_is_number (name, number)
         ? g_strdup_printf ("%d - %s", number + 1, name) : g_strdup (name);
}

static void xfspaces_queue_fit (Xfspaces *xs);

static void
xfspaces_workspace_label (WnckWorkspace *workspace,
                          GtkWidget     *label)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (label), "xfspaces");
  gboolean fit = g_object_get_data (G_OBJECT (label), "xfspaces-fit") != NULL;
  gchar *full = xfspaces_label_text (xs, workspace, NAME_FULL);
  gchar *text = xfspaces_label_text (xs, workspace, fit ? xs->label_form : NAME_FULL);
  PangoAttrList *attrs = NULL;

  /* el texto que no cabe, con la letra más chica que le toque */
  if (fit && xs->label_scale < 1)
    {
      attrs = pango_attr_list_new ();
      pango_attr_list_insert (attrs, pango_attr_scale_new (xs->label_scale));
    }
  gtk_label_set_attributes (GTK_LABEL (label), attrs);
  gtk_label_set_text (GTK_LABEL (label), text);
  /* si el nombre puede verse acortado o con otra forma, completo en el
   * tooltip */
  gtk_widget_set_tooltip_text (label, gtk_label_get_ellipsize (GTK_LABEL (label))
                                      != PANGO_ELLIPSIZE_NONE
                                      || g_strcmp0 (text, full) != 0 ? full : NULL);
  if (fit)
    xfspaces_queue_fit (xs);

  if (attrs != NULL)
    pango_attr_list_unref (attrs);
  g_free (text);
  g_free (full);
}

/* El ancho de text con la letra font a esa escala. */
static gint
xfspaces_text_width (PangoLayout                *layout,
                     const PangoFontDescription *font,
                     gdouble                     scale,
                     const gchar                *text)
{
  PangoFontDescription *scaled = pango_font_description_copy (font);
  gint size = pango_font_description_get_size (font), width;

  if (size <= 0)
    size = 10 * PANGO_SCALE;
  if (pango_font_description_get_size_is_absolute (font))
    pango_font_description_set_absolute_size (scaled, size * scale);
  else
    pango_font_description_set_size (scaled, (gint) (size * scale));
  pango_layout_set_font_description (layout, scaled);
  pango_layout_set_text (layout, text, -1);
  pango_layout_get_pixel_size (layout, &width, NULL);
  pango_font_description_free (scaled);
  return width;
}

/* ¿Sirven los nombres acortados con "…" en max_w? Se tienen que ver al
 * menos SHORT_MIN_CHARS letras de cada uno (si no, "CA…" dice poco) y más
 * de lo que todos tienen en común al principio, como en "Área de trabajo 1",
 * "Área de trabajo 2"… Si no, va mejor el número. */
#define SHORT_MIN_CHARS 3

static gboolean
xfspaces_short_fits (Xfspaces                    *xs,
                     PangoLayout                 *layout,
                     PangoFontDescription *const *fonts,
                     gdouble                      scale,
                     gint                         max_w)
{
  gint n, count = wnck_screen_get_workspace_count (xs->screen);
  GPtrArray *texts = g_ptr_array_new_with_free_func (g_free);
  glong common = G_MAXLONG, need;
  gboolean fits = TRUE;
  guint i, st;

  for (n = 0; n < count; n++)
    {
      WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);

      if (workspace != NULL)
        g_ptr_array_add (texts, xfspaces_label_text (xs, workspace, NAME_FULL));
    }
  /* lo que todos tienen en común al principio (con uno solo, nada) */
  if (texts->len < 2)
    common = 0;
  for (i = 1; i < texts->len; i++)
    {
      const gchar *a = texts->pdata[0], *b = texts->pdata[i];
      glong same = 0;

      for (; *a != '\0' && *b != '\0' && same < common;
           a = g_utf8_next_char (a), b = g_utf8_next_char (b), same++)
        if (g_utf8_get_char (a) != g_utf8_get_char (b))
          break;
      common = MIN (common, same);
    }
  need = MAX (common + 1, SHORT_MIN_CHARS);

  for (i = 0; i < texts->len && fits; i++)
    {
      const gchar *text = texts->pdata[i];
      gchar *shown;

      if (g_utf8_strlen (text, -1) <= need)
        shown = g_strdup (text);
      else
        {
          gchar *head = g_strndup (text, g_utf8_offset_to_pointer (text, need) - text);

          shown = g_strconcat (head, "…", NULL);
          g_free (head);
        }
      for (st = 0; st < N_STYLE_STATES && fits; st++)
        fits = xfspaces_text_width (layout, fonts[st], scale, shown) <= max_w;
      g_free (shown);
    }
  g_ptr_array_unref (texts);
  return fits;
}

/* Las etiquetas con texto que puede no caber (en un panel vertical con
 * texto horizontal, o con ancho fijo). */
static GList *
xfspaces_fit_labels (Xfspaces *xs)
{
  GList *labels = NULL, *li;
  GSList *sl;

  if (xs->single_stack != NULL)
    labels = gtk_container_get_children (GTK_CONTAINER (xs->single_stack));
  else
    for (sl = xs->buttons; sl != NULL; sl = sl->next)
      labels = g_list_append (labels, gtk_bin_get_child (GTK_BIN (sl->data)));
  for (li = labels; li != NULL; )
    {
      GList *next = li->next;

      if (li->data == NULL || g_object_get_data (G_OBJECT (li->data), "xfspaces-fit") == NULL)
        labels = g_list_delete_link (labels, li);
      li = next;
    }
  return labels;
}

/* Como en las miniaturas: todos los botones con la misma forma y la misma
 * letra, la más grande en que caben todos los nombres en cualquier estado
 * (el activo puede tener otra letra). Si nada cabe, acortados con "…". */
static gboolean
xfspaces_fit (gpointer data)
{
  Xfspaces *xs = data;
  XfspacesNameForm forms[2] = { NAME_FULL, xs->numbering ? NAME_NUMBER : NAME_SHORT };
  XfspacesNameForm form = NAME_SHORT;
  gdouble scale = name_scales[G_N_ELEMENTS (name_scales) - 1];
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  GList *labels, *li;
  PangoLayout *layout;
  gint avail = G_MAXINT, f, i;
  guint st;

  xs->fit_id = 0;
  labels = xfspaces_fit_labels (xs);
  /* lo que mide la etiqueta a lo largo del texto */
  for (li = labels; li != NULL; li = li->next)
    avail = MIN (avail, gtk_label_get_angle (li->data) == 0
                        ? gtk_widget_get_allocated_width (li->data)
                        : gtk_widget_get_allocated_height (li->data));
  if (labels == NULL || avail <= 1)
    {
      g_list_free (labels);
      return G_SOURCE_REMOVE;
    }

  layout = gtk_widget_create_pango_layout (xs->pager, NULL);
  xfspaces_state_fonts (xs, layout, fonts);
  /* acortados, si así se leen y se distinguen; si no, el número */
  if (forms[1] == NAME_SHORT
      && !xfspaces_short_fits (xs, layout, fonts, scale, avail))
    forms[1] = NAME_NUMBER;
  for (f = 0; f < 2; f++)
    for (i = 0; i < (gint) G_N_ELEMENTS (name_scales); i++)
      {
        gboolean fits = TRUE;

        /* acortado, solo con la letra más chica */
        if (forms[f] == NAME_SHORT)
          {
            if (i + 1 < (gint) G_N_ELEMENTS (name_scales))
              continue;
            form = NAME_SHORT;
            goto found;
          }
        for (li = labels; li != NULL && fits; li = li->next)
          {
            WnckWorkspace *workspace = g_object_get_data (G_OBJECT (li->data),
                                                          "xfspaces-workspace");
            gchar *text;

            if (workspace == NULL)
              continue;
            text = xfspaces_label_text (xs, workspace, forms[f]);
            for (st = 0; st < N_STYLE_STATES && fits; st++)
              fits = xfspaces_text_width (layout, fonts[st], name_scales[i], text) <= avail;
            g_free (text);
          }
        if (fits)
          {
            form = forms[f];
            scale = name_scales[i];
            goto found;
          }
      }
found:
  for (st = 0; st < N_STYLE_STATES; st++)
    pango_font_description_free (fonts[st]);
  g_object_unref (layout);

  if (form != xs->label_form || scale != xs->label_scale)
    {
      xs->label_form = form;
      xs->label_scale = scale;
      for (li = labels; li != NULL; li = li->next)
        {
          WnckWorkspace *workspace = g_object_get_data (G_OBJECT (li->data),
                                                        "xfspaces-workspace");

          if (workspace != NULL)
            xfspaces_workspace_label (workspace, li->data);
        }
      /* lo que acaba de pedir xfspaces_workspace_label: ya está hecho */
      if (xs->fit_id != 0)
        {
          g_source_remove (xs->fit_id);
          xs->fit_id = 0;
        }
    }
  g_list_free (labels);
  return G_SOURCE_REMOVE;
}

static void
xfspaces_queue_fit (Xfspaces *xs)
{
  if (xs->fit_id == 0)
    xs->fit_id = g_idle_add (xfspaces_fit, xs);
}

/* Al cambiar el tamaño, se vuelve a ver si caben. */
static void
xfspaces_fit_allocate (GtkWidget     *widget,
                       GtkAllocation *allocation,
                       Xfspaces      *xs)
{
  xfspaces_queue_fit (xs);
}

/* Marca una etiqueta de texto horizontal que puede no caber. */
static void
xfspaces_fit_label (Xfspaces      *xs,
                    GtkWidget     *label,
                    WnckWorkspace *workspace)
{
  g_object_set_data (G_OBJECT (label), "xfspaces-fit", GINT_TO_POINTER (1));
  g_object_set_data (G_OBJECT (label), "xfspaces-workspace", workspace);
  if (g_object_get_data (G_OBJECT (xs->pager), "xfspaces-fit") == NULL)
    {
      g_object_set_data (G_OBJECT (xs->pager), "xfspaces-fit", GINT_TO_POINTER (1));
      g_signal_connect (xs->pager, "size-allocate", G_CALLBACK (xfspaces_fit_allocate), xs);
    }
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

/* ------------------------------------------------------------ miniaturas
 *
 * Dibujadas aquí y no con WnckPager: WnckPager solo se muestra en vertical si
 * es dueño del layout de los workspaces (_NET_DESKTOP_LAYOUT), y si otro
 * programa lo es (p. ej. otro selector en un panel horizontal) copia ese
 * layout y en un panel vertical quedan columnas delgadas. Aquí la forma
 * depende solo del panel. */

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

static gboolean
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
static void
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

static void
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
static void
xfspaces_spare_check (Xfspaces *xs)
{
  if (xfspaces_compute_spare (xs) != xs->spare)
    xfspaces_queue_rebuild (xs);
}

/* Los workspaces de la grilla: todos menos el vacío, que va aparte. */
static gint
xfspaces_grid_count (Xfspaces *xs)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);

  return xs->spare >= 0 && xs->spare < count ? count - 1 : count;
}

/* Lo que ocupa el vacío a lo largo del panel, con su separación. */
static gint xfspaces_mini_gap (Xfspaces *xs);

static gint
xfspaces_spare_extra (Xfspaces *xs)
{
  return xs->spare >= 0 ? SPARE_LENGTH + xfspaces_mini_gap (xs) : 0;
}

static void
xfspaces_draw_plus (cairo_t            *cr,
                    const GdkRectangle *r,
                    const GdkRGBA      *color)
{
  gdouble arm = CLAMP (MIN (r->width, r->height) / 4.0, 3, 6);
  gdouble cx = floor (r->x + r->width / 2.0) + 0.5, cy = floor (r->y + r->height / 2.0) + 0.5;
  GdkRGBA c = *color;

  c.alpha *= SPARE_ALPHA;
  cairo_save (cr);
  gdk_cairo_set_source_rgba (cr, &c);
  cairo_set_line_width (cr, 1.5);
  cairo_move_to (cr, cx - arm, cy);
  cairo_line_to (cr, cx + arm, cy);
  cairo_move_to (cr, cx, cy - arm);
  cairo_line_to (cr, cx, cy + arm);
  cairo_stroke (cr);
  cairo_restore (cr);
}

/* La separación que rige, propia de cada vista: la elegida o la por
 * defecto. Las miniaturas y el botón único no llevan. */
static gint
xfspaces_padding (Xfspaces *xs)
{
  if (xs->single)
    return 0;
  if (xs->icon_view)
    return xs->icons_padding >= 0 ? MIN (xs->icons_padding, MAX_PADDING) : ICONS_PADDING;
  if (xs->miniature)
    return 0;
  return MAX (0, MIN (xs->padding, MAX_PADDING));
}

/* Lo que queda dentro de una miniatura descontando la separación, que va a
 * lo largo del panel. */
static void
xfspaces_mini_inner (Xfspaces           *xs,
                     const GdkRectangle *outer,
                     GdkRectangle       *inner)
{
  gint pad = xfspaces_padding (xs);

  *inner = *outer;
  if (xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL)
    {
      pad = MIN (pad, (outer->width - 1) / 2);
      inner->x += pad;
      inner->width -= 2 * pad;
    }
  else
    {
      pad = MIN (pad, (outer->height - 1) / 2);
      inner->y += pad;
      inner->height -= 2 * pad;
    }
}

static gint
xfspaces_mini_gap (Xfspaces *xs)
{
  return xs->separators ? MINI_GAP_SEPARATOR : MINI_GAP;
}

/* Las filas de workspaces (columnas en un panel vertical) que se usan: las
 * elegidas, si caben en el panel con su tamaño mínimo. */
static guint
xfspaces_lines (Xfspaces *xs)
{
  gint size = xfce_panel_plugin_get_size (xs->plugin);
  gint min = xs->icon_view || xs->miniature ? MIN_LINE_MINI : MIN_LINE_BUTTONS;

  return (guint) MIN ((gint) xs->rows, MAX (1, (size + 1) / (min + 1)));
}

/* ¿Vista de íconos en una fila? Solo en un panel horizontal. */
static gboolean
xfspaces_icons_row (Xfspaces *xs)
{
  return xs->icon_view && xs->icons_row
         && xfce_panel_plugin_get_mode (xs->plugin) == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL;
}

static void
xfspaces_mini_rect (Xfspaces     *xs,
                    gint          w,
                    gint          h,
                    gint          n,
                    GdkRectangle *r)
{
  gint count = MAX (1, xfspaces_grid_count (xs));
  gint lines = MIN ((gint) xs->lines, count);
  gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;

  /* el vacío: una franja angosta al final, a todo el ancho del panel; los
   * demás se reparten lo que queda */
  if (xs->spare >= 0)
    {
      if (n == xs->spare)
        {
          r->x = horizontal ? MAX (0, w - SPARE_LENGTH) : 0;
          r->y = horizontal ? 0 : MAX (0, h - SPARE_LENGTH);
          r->width = horizontal ? MIN (w, SPARE_LENGTH) : w;
          r->height = horizontal ? h : MIN (h, SPARE_LENGTH);
          return;
        }
      if (horizontal)
        w -= xfspaces_spare_extra (xs);
      else
        h -= xfspaces_spare_extra (xs);
    }

  /* en una fila, cada workspace con el ancho que necesitan sus íconos */
  if (xfspaces_icons_row (xs) && xs->row_rects != NULL && (guint) n < xs->row_rects->len)
    {
      *r = g_array_index (xs->row_rects, GdkRectangle, n);
      r->y = 0;
      r->height = h;
      return;
    }
  gint per = (count + lines - 1) / lines;
  gint line = n / per, pos = n % per;
  gint gap = xfspaces_mini_gap (xs);   /* a lo largo del panel */

  if (horizontal)
    {
      r->width = (w - (per - 1) * gap) / per;
      r->height = (h - (lines - 1)) / lines;
      r->x = pos * (r->width + gap);
      r->y = line * (r->height + 1);
    }
  else
    {
      r->width = (w - (lines - 1)) / lines;
      r->height = (h - (per - 1) * gap) / per;
      r->x = line * (r->width + 1);
      r->y = pos * (r->height + gap);
    }
}

static gint
xfspaces_mini_workspace_at (Xfspaces *xs,
                            gdouble   x,
                            gdouble   y)
{
  gint w = gtk_widget_get_allocated_width (xs->pager);
  gint h = gtk_widget_get_allocated_height (xs->pager);
  gint n, count = wnck_screen_get_workspace_count (xs->screen);
  GdkRectangle r;

  if (xs->spare >= count)
    count++;                    /* el "+" */
  for (n = 0; n < count; n++)
    {
      xfspaces_mini_rect (xs, w, h, n, &r);
      if (x >= r.x && x < r.x + r.width && y >= r.y && y < r.y + r.height)
        return n;
    }
  return -1;
}

/* ¿Se dibuja la ventana en la miniatura de ese workspace? */
static gboolean
xfspaces_mini_shows (WnckWindow    *window,
                     WnckWorkspace *workspace)
{
  WnckWindowType type = wnck_window_get_window_type (window);

  return type != WNCK_WINDOW_DESKTOP && type != WNCK_WINDOW_DOCK
         && !wnck_window_is_skip_pager (window)
         && wnck_window_is_visible_on_workspace (window, workspace);
}

/* La ventana dentro del rectángulo de su workspace, a escala de la pantalla. */
static void
xfspaces_mini_window_rect (Xfspaces           *xs,
                           WnckWindow         *window,
                           const GdkRectangle *ws,
                           GdkRectangle       *r)
{
  gdouble sx = (gdouble) ws->width / MAX (1, wnck_screen_get_width (xs->screen));
  gdouble sy = (gdouble) ws->height / MAX (1, wnck_screen_get_height (xs->screen));
  gint x, y, w, h;

  wnck_window_get_geometry (window, &x, &y, &w, &h);
  r->x = ws->x + (gint) (x * sx + 0.5);
  r->y = ws->y + (gint) (y * sy + 0.5);
  r->width = MAX (1, (gint) (w * sx + 0.5));
  r->height = MAX (1, (gint) (h * sy + 0.5));
}

static GdkRGBA xfspaces_mix (const GdkRGBA *a, const GdkRGBA *b, gdouble f);

/* ------------------------------------------------------------ miniaturas de solo íconos
 *
 * Un ícono por aplicación en cada workspace, en filas centradas, en el orden
 * en que se abrieron (así no saltan al cambiar de ventana). Cada ícono
 * representa la ventana de más arriba de su aplicación. Las siempre visibles
 * (en todos los workspaces) se pueden ocultar: si no, salen en todos. Si no
 * caben, el último lugar muestra "+N". */

/* ------------------------------------------------------------ avisos */

/* ¿Pide atención la ventana en un workspace que no es el activo? Las siempre
 * visibles ya se ven en el activo. */
static gboolean
xfspaces_window_attention (Xfspaces   *xs,
                           WnckWindow *window)
{
  WnckWorkspace *workspace;
  WnckWindowType type;

  if (!xs->attention || !wnck_window_needs_attention (window) || wnck_window_is_pinned (window))
    return FALSE;
  type = wnck_window_get_window_type (window);
  if (type == WNCK_WINDOW_DESKTOP || type == WNCK_WINDOW_DOCK)
    return FALSE;
  workspace = wnck_window_get_workspace (window);
  return workspace != NULL && workspace != wnck_screen_get_active_workspace (xs->screen);
}

/* ¿Tiene el workspace una ventana que pide atención? NULL: cualquiera. */
static gboolean
xfspaces_workspace_attention (Xfspaces      *xs,
                              WnckWorkspace *workspace)
{
  GList *li;

  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    if (xfspaces_window_attention (xs, li->data)
        && (workspace == NULL || wnck_window_get_workspace (li->data) == workspace))
      return TRUE;
  return FALSE;
}

static void
xfspaces_attention_color (GtkWidget *widget,
                          GdkRGBA   *color)
{
  if (!gtk_style_context_lookup_color (gtk_widget_get_style_context (widget),
                                       "warning_color", color))
    gdk_rgba_parse (color, ATTENTION_FALLBACK);
  color->alpha = 1;
}

/* El punto, en la esquina de arriba a la derecha del rectángulo, con un borde
 * del color de lo que tapa para que se distinga sobre cualquier fondo. */
static void
xfspaces_draw_attention (cairo_t            *cr,
                         GtkWidget          *widget,
                         const GdkRectangle *r,
                         const GdkRGBA      *under)
{
  gdouble radius = CLAMP (MIN (r->width, r->height) / 6.0, 2.5, 4.0);
  gdouble inset = MIN (r->width, r->height) >= 16 ? 2 : 0;
  gdouble x = r->x + r->width - radius - inset;
  gdouble y = r->y + radius + inset;
  GdkRGBA dot;

  xfspaces_attention_color (widget, &dot);
  cairo_save (cr);
  cairo_new_path (cr);
  cairo_arc (cr, x, y, radius + 1, 0, 2 * G_PI);
  gdk_cairo_set_source_rgba (cr, under);
  cairo_fill (cr);
  cairo_arc (cr, x, y, radius, 0, 2 * G_PI);
  gdk_cairo_set_source_rgba (cr, &dot);
  cairo_fill (cr);
  cairo_restore (cr);
}

typedef struct
{
  WnckWindow   *window;   /* NULL: el lugar del "+N" */
  GdkRectangle  r;
  gboolean      active;   /* la aplicación tiene la ventana activa */
  gboolean      minimized;/* todas sus ventanas están minimizadas */
  gboolean      attention;/* una de sus ventanas pide atención */
  gboolean      pinned;   /* sus ventanas son siempre visibles */
  gboolean      sep_before;/* el primero de las siempre visibles, tras una línea */
} XfspacesMiniIcon;

/* El lugar de la aplicación (key) con ventanas siempre visibles o no, o -1. */
static gint
xfspaces_mini_icon_find (GArray    *icons,
                         GPtrArray *keys,
                         gpointer   key,
                         gboolean   pinned)
{
  guint i;

  for (i = 0; i < keys->len; i++)
    if (keys->pdata[i] == key && g_array_index (icons, XfspacesMiniIcon, i).pinned == pinned)
      return i;
  return -1;
}

/* ¿Lleva línea antes de las siempre visibles algún ícono de la lista? */
static gboolean
xfspaces_mini_icons_sep (GArray *icons)
{
  guint i;

  for (i = 0; i < icons->len; i++)
    if (g_array_index (icons, XfspacesMiniIcon, i).sep_before)
      return TRUE;
  return FALSE;
}

/* ¿Lleva ícono la ventana en ese workspace? Como en las miniaturas, salvo
 * que, si se pide, también las minimizadas, y sin las siempre visibles si se
 * pide. */
static gboolean
xfspaces_icon_shows (Xfspaces      *xs,
                     WnckWindow    *window,
                     WnckWorkspace *workspace)
{
  WnckWindowType type = wnck_window_get_window_type (window);

  if (type == WNCK_WINDOW_DESKTOP || type == WNCK_WINDOW_DOCK
      || wnck_window_is_skip_pager (window)
      || (xs->hide_pinned && wnck_window_is_pinned (window)))
    return FALSE;
  return xs->hide_minimized ? wnck_window_is_visible_on_workspace (window, workspace)
                            : wnck_window_is_on_workspace (window, workspace);
}

/* Los íconos del workspace n, centrados en area (lo que deja su nombre).
 * Primero las aplicaciones del workspace y, tras una línea, las siempre
 * visibles (una aplicación con ventanas de las dos clases tiene dos íconos).
 * *more: cuántas aplicaciones quedaron fuera. */
static GArray *
xfspaces_mini_icons (Xfspaces           *xs,
                     gint                n,
                     const GdkRectangle *area,
                     gint               *more)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  WnckWindow *active_window = wnck_screen_get_active_window (xs->screen);
  GArray *icons = g_array_new (FALSE, TRUE, sizeof (XfspacesMiniIcon));
  GPtrArray *groups = g_ptr_array_new ();     /* la clave de cada aplicación */
  GList *li;
  gint aw = area->width, ah = area->height;
  gint size = MINI_ICON_MIN, per = 1, lines, shown = 0, count, i, used_w, used_h, x0, y0;
  gint sep = -1, line = -1, sep_w = 0, attempt;

  *more = 0;
  if (workspace == NULL)
    goto out;

  /* las aplicaciones, en el orden en que se abrieron */
  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    if (xfspaces_icon_shows (xs, li->data, workspace))
      {
        gpointer key = wnck_window_get_class_group (li->data);

        gboolean pinned = wnck_window_is_pinned (li->data);

        if (key == NULL)
          key = li->data;
        if (xfspaces_mini_icon_find (icons, groups, key, pinned) < 0)
          {
            XfspacesMiniIcon icon = { NULL, { 0, 0, 0, 0 }, FALSE, TRUE, FALSE, pinned, FALSE };

            g_ptr_array_add (groups, key);
            g_array_append_val (icons, icon);
          }
      }
  /* cada una con su ventana de más arriba, prefiriendo las no minimizadas */
  for (li = wnck_screen_get_windows_stacked (xs->screen); li != NULL; li = li->next)
    if (xfspaces_icon_shows (xs, li->data, workspace))
      {
        gpointer key = wnck_window_get_class_group (li->data);
        gboolean minimized = wnck_window_is_minimized (li->data);
        gint idx;

        if (key == NULL)
          key = li->data;
        idx = xfspaces_mini_icon_find (icons, groups, key, wnck_window_is_pinned (li->data));
        if (idx >= 0)
          {
            XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, idx);

            if (icon->window == NULL || !minimized || icon->minimized)
              icon->window = li->data;
            icon->minimized &= minimized;
            icon->active |= li->data == active_window;
            icon->attention |= xfspaces_window_attention (xs, li->data);
          }
      }

  /* las siempre visibles al final, en el mismo orden */
  {
    GArray *sorted = g_array_sized_new (FALSE, TRUE, sizeof (XfspacesMiniIcon), icons->len);
    gint pass;

    for (pass = 0; pass < 2; pass++)
      for (i = 0; i < (gint) icons->len; i++)
        if (g_array_index (icons, XfspacesMiniIcon, i).pinned == (pass == 1))
          {
            if (pass == 1 && sep < 0)
              sep = sorted->len;
            g_array_append_val (sorted, g_array_index (icons, XfspacesMiniIcon, i));
          }
    g_array_unref (icons);
    icons = sorted;
    if (sep == 0)
      sep = -1;                 /* solo siempre visibles: sin línea */
  }

  count = icons->len;
  if (count == 0 || MIN (MINI_ICON_MAX, MIN (ah, aw)) < MINI_ICON_MIN)
    {
      g_array_set_size (icons, 0);
      *more = count;
      goto out;
    }
  /* primero sin el espacio de la línea; si ella queda en medio de una fila
   * y así no cabe, de nuevo con él */
  for (attempt = 0; attempt < 2; attempt++)
    {
      gint w = aw - (attempt > 0 ? MINI_ICON_SEP : 0), cells;

      if (MIN (MINI_ICON_MAX, MIN (ah, w)) < MINI_ICON_MIN)
        break;                  /* sin el espacio de la línea no caben: queda como estaba */
      /* el tamaño más grande con el que caben todos, sin bajar del mínimo */
      for (size = MIN (MINI_ICON_MAX, MIN (ah, w)); size > MINI_ICON_MIN; size--)
        {
          per = MAX (1, (w + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
          lines = MAX (1, (ah + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
          if (per * lines >= count)
            break;
        }
      per = MAX (1, (w + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
      lines = MAX (1, (ah + MINI_ICON_GAP) / (size + MINI_ICON_GAP));
      shown = per * lines >= count ? count : per * lines - 1;
      cells = shown + (shown < count ? 1 : 0);
      /* el "+N" no es una aplicación: si las siempre visibles quedaron en
       * él, no hay línea; tampoco si empiezan una fila (allí no separa nada) */
      line = sep > 0 && sep < shown && sep % MIN (per, cells) != 0 ? sep : -1;
      sep_w = line > 0 ? MINI_ICON_SEP : 0;
      if (sep_w == 0 || attempt > 0
          || MIN (per, cells) * (size + MINI_ICON_GAP) - MINI_ICON_GAP + sep_w <= aw)
        break;
    }
  *more = count - shown;
  g_array_set_size (icons, shown + (*more > 0 ? 1 : 0));
  if (*more > 0)
    {
      g_array_index (icons, XfspacesMiniIcon, shown).window = NULL;
      g_array_index (icons, XfspacesMiniIcon, shown).minimized = FALSE;
      g_array_index (icons, XfspacesMiniIcon, shown).attention = FALSE;
      g_array_index (icons, XfspacesMiniIcon, shown).pinned = FALSE;
    }
  count = icons->len;
  sep = line;
  if (sep > 0)
    g_array_index (icons, XfspacesMiniIcon, sep).sep_before = TRUE;

  /* el bloque, centrado en lo que queda bajo el nombre */
  lines = (count + per - 1) / per;
  per = MIN (per, count);
  used_w = per * size + (per - 1) * MINI_ICON_GAP + sep_w;
  used_h = lines * size + (lines - 1) * MINI_ICON_GAP;
  x0 = area->x + (area->width - used_w) / 2;
  y0 = area->y + (ah - used_h) / 2;
  for (i = 0; i < count; i++)
    {
      GdkRectangle *r = &g_array_index (icons, XfspacesMiniIcon, i).r;

      r->x = x0 + (i % per) * (size + MINI_ICON_GAP);
      /* tras la línea, en su fila */
      if (sep > 0 && i >= sep && i / per == sep / per)
        r->x += sep_w;
      r->y = y0 + (i / per) * (size + MINI_ICON_GAP);
      r->width = r->height = size;
    }

out:
  g_ptr_array_unref (groups);
  return icons;
}

static gboolean xfspaces_icons_row (Xfspaces *xs);

/* Dónde van los íconos en la miniatura ws del workspace n: con el nombre en
 * línea, a su derecha; si no, bajo él o sobre él. */
static void
xfspaces_mini_icon_area (Xfspaces           *xs,
                         gint                n,
                         const GdkRectangle *ws,
                         GdkRectangle       *area)
{
  gint left = 0, top = 0, bottom = 0;

  if (xs->name_place == NAME_POS_INLINE)
    {
      if (!xfspaces_icons_row (xs))
        left = xs->name_left;
      else if (xs->row_left != NULL && (guint) n < xs->row_left->len)
        left = g_array_index (xs->row_left, gint, n);
    }
  else if (xs->name_place == NAME_POS_BOTTOM)
    bottom = xs->name_band;
  else
    top = xs->name_band;
  area->x = ws->x + left + 1;
  area->y = ws->y + top + 1;
  area->width = ws->width - left - 2;
  area->height = ws->height - top - bottom - 2;
}

/* Lo que queda para las ventanas en la miniatura ws, sin la franja del
 * nombre (si va arriba o abajo). */
static void
xfspaces_mini_content (Xfspaces           *xs,
                       const GdkRectangle *ws,
                       GdkRectangle       *content)
{
  gint band = MIN (xs->name_band, ws->height - 1);

  *content = *ws;
  if (xs->mini_icons || band <= 0)
    return;
  content->height -= band;
  if (xs->name_place == NAME_POS_TOP)
    content->y += band;
}

/* El ícono de la ventana en r, nítido también con escala de pantalla. */
static void
xfspaces_draw_window_icon (cairo_t            *cr,
                           WnckWindow         *window,
                           const GdkRectangle *r,
                           gint                scale)
{
  gint px = r->width * scale;
  GdkPixbuf *icon = px > 16 ? wnck_window_get_icon (window) : wnck_window_get_mini_icon (window);
  GdkPixbuf *scaled;

  if (icon == NULL)
    return;
  scaled = gdk_pixbuf_get_width (icon) == px && gdk_pixbuf_get_height (icon) == px
           ? g_object_ref (icon) : gdk_pixbuf_scale_simple (icon, px, px, GDK_INTERP_BILINEAR);
  cairo_save (cr);
  cairo_translate (cr, r->x, r->y);
  cairo_scale (cr, 1.0 / scale, 1.0 / scale);
  gdk_cairo_set_source_pixbuf (cr, scaled, 0, 0);
  cairo_paint (cr);
  cairo_restore (cr);
  g_object_unref (scaled);
}

static void xfspaces_cairo_color (cairo_t *cr, const GdkRGBA *c, gdouble alpha);

/* La marca de las siempre visibles: una esquina abajo a la izquierda del
 * ícono, del color de la letra, con un borde del color de lo que tapa para
 * que se distinga sobre cualquier ícono. */
static void
xfspaces_draw_pinned_mark (cairo_t            *cr,
                           const GdkRectangle *r,
                           const GdkRGBA      *under,
                           const GdkRGBA      *color)
{
  gdouble k = r->width >= 20 ? 7 : 6;
  gdouble x = r->x, y = r->y + r->height;

  cairo_save (cr);
  cairo_new_path (cr);
  cairo_move_to (cr, x - 1, y - k - 1.5);
  cairo_line_to (cr, x - 1, y + 1);
  cairo_line_to (cr, x + k + 1.5, y + 1);
  cairo_close_path (cr);
  gdk_cairo_set_source_rgba (cr, under);
  cairo_fill (cr);
  cairo_move_to (cr, x, y - k);
  cairo_line_to (cr, x, y);
  cairo_line_to (cr, x + k, y);
  cairo_close_path (cr);
  gdk_cairo_set_source_rgba (cr, color);
  cairo_fill (cr);
  cairo_restore (cr);
}

/* ¿Marcó el aviso en alguno de los íconos? */
static gboolean
xfspaces_mini_draw_icons (Xfspaces           *xs,
                          cairo_t            *cr,
                          GtkWidget          *area,
                          gint                n,
                          const GdkRectangle *ws,
                          const GdkRGBA      *fill,
                          const GdkRGBA      *text)
{
  gint more, scale = gtk_widget_get_scale_factor (area);
  GdkRectangle inner;
  GArray *icons;
  gboolean marked = FALSE;

  xfspaces_mini_icon_area (xs, n, ws, &inner);
  icons = xfspaces_mini_icons (xs, n, &inner, &more);
  guint i;

  for (i = 0; i < icons->len; i++)
    {
      XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);
      GdkRectangle *r = &icon->r;

      if (icon->window == NULL)
        {
          /* "+N", lo más grande que quepa en el lugar de un ícono */
          PangoLayout *layout = gtk_widget_create_pango_layout (area, NULL);
          PangoFontDescription *font = pango_font_description_copy (
            pango_context_get_font_description (pango_layout_get_context (layout)));
          gchar *label = g_strdup_printf ("+%d", more);
          gint tw, th, px;

          for (px = r->height; px >= 5; px--)
            {
              pango_font_description_set_absolute_size (font, px * PANGO_SCALE);
              pango_layout_set_font_description (layout, font);
              pango_layout_set_text (layout, label, -1);
              pango_layout_get_pixel_size (layout, &tw, &th);
              if (tw <= r->width + MINI_ICON_GAP && th <= r->height + MINI_ICON_GAP)
                break;
            }
          gdk_cairo_set_source_rgba (cr, text);
          cairo_move_to (cr, r->x + (r->width - tw) / 2.0, r->y + (r->height - th) / 2.0);
          pango_cairo_show_layout (cr, layout);
          g_free (label);
          pango_font_description_free (font);
          g_object_unref (layout);
          continue;
        }
      if (icon->sep_before)
        {
          /* la línea antes de las siempre visibles, en el medio del espacio */
          gdouble x = floor (r->x - (MINI_ICON_SEP + MINI_ICON_GAP) / 2.0) + 0.5;

          xfspaces_cairo_color (cr, text, 0.4);
          cairo_set_line_width (cr, 1);
          cairo_move_to (cr, x, r->y + 1);
          cairo_line_to (cr, x, r->y + r->height - 1);
          cairo_stroke (cr);
        }
      if (icon->window == xs->press_window && xs->dragging)
        continue;
      if (icon->active)
        {
          /* la aplicación activa: un fondo hacia el color de la letra (el de
           * selección no se notaría en el workspace activo) */
          GdkRGBA hl = xfspaces_mix (fill, text, 0.35);

          gdk_cairo_set_source_rgba (cr, &hl);
          cairo_rectangle (cr, r->x - 1, r->y - 1, r->width + 2, r->height + 2);
          cairo_fill (cr);
        }
      if (icon->minimized)
        {
          /* minimizada: atenuada */
          cairo_push_group (cr);
          xfspaces_draw_window_icon (cr, icon->window, r, scale);
          cairo_pop_group_to_source (cr);
          cairo_paint_with_alpha (cr, MINIMIZED_ALPHA);
        }
      else
        xfspaces_draw_window_icon (cr, icon->window, r, scale);
      if (icon->pinned && r->width >= PINNED_MARK_MIN)
        xfspaces_draw_pinned_mark (cr, r, fill, text);
      if (icon->attention)
        {
          GdkRectangle corner = { r->x + 2, r->y - 2, r->width, r->height };

          xfspaces_draw_attention (cr, area, &corner, fill);
          marked = TRUE;
        }
    }
  g_array_unref (icons);
  return marked;
}

/* La ventana de arriba bajo el punto, en el workspace n. */
static WnckWindow *
xfspaces_mini_window_at (Xfspaces *xs,
                         gint      n,
                         gdouble   x,
                         gdouble   y)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  WnckWindow *found = NULL;
  GdkRectangle ws, r;
  GList *li;

  if (workspace == NULL)
    return NULL;
  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (xs->pager),
                      gtk_widget_get_allocated_height (xs->pager), n, &r);
  xfspaces_mini_inner (xs, &r, &ws);
  if (xs->mini_icons)
    {
      gint more;
      GdkRectangle inner;
      GArray *icons;

      xfspaces_mini_icon_area (xs, n, &ws, &inner);
      icons = xfspaces_mini_icons (xs, n, &inner, &more);
      guint i;

      for (i = 0; i < icons->len; i++)
        {
          XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);

          r = icon->r;
          if (icon->window != NULL && x >= r.x - 1 && x < r.x + r.width + 1
              && y >= r.y - 1 && y < r.y + r.height + 1)
            found = icon->window;
        }
      g_array_unref (icons);
      return found;
    }
  /* de abajo hacia arriba: la última que calza es la de arriba */
  xfspaces_mini_content (xs, &ws, &ws);
  for (li = wnck_screen_get_windows_stacked (xs->screen); li != NULL; li = li->next)
    if (xfspaces_mini_shows (li->data, workspace))
      {
        xfspaces_mini_window_rect (xs, li->data, &ws, &r);
        if (x >= r.x && x < r.x + r.width && y >= r.y && y < r.y + r.height)
          found = li->data;
      }
  return found;
}

static void
xfspaces_cairo_color (cairo_t       *cr,
                      const GdkRGBA *c,
                      gdouble        alpha)
{
  cairo_set_source_rgba (cr, c->red, c->green, c->blue, c->alpha * alpha);
}


static void
xfspaces_mini_draw_window (cairo_t            *cr,
                           WnckWindow         *window,
                           const GdkRectangle *r,
                           const GdkRGBA      *fill,
                           const GdkRGBA      *border)
{
  GdkPixbuf *icon;
  gint size;

  gdk_cairo_set_source_rgba (cr, fill);
  cairo_rectangle (cr, r->x, r->y, r->width, r->height);
  cairo_fill (cr);
  if (r->width >= 3 && r->height >= 3)
    {
      xfspaces_cairo_color (cr, border, 0.8);
      cairo_set_line_width (cr, 1);
      cairo_rectangle (cr, r->x + 0.5, r->y + 0.5, r->width - 1, r->height - 1);
      cairo_stroke (cr);
    }

  /* el ícono, si cabe */
  size = MIN (16, MIN (r->width, r->height) - 2);
  icon = wnck_window_get_mini_icon (window);
  if (icon != NULL && size >= 8)
    {
      GdkPixbuf *scaled = size == gdk_pixbuf_get_width (icon) ? g_object_ref (icon)
                          : gdk_pixbuf_scale_simple (icon, size, size, GDK_INTERP_BILINEAR);

      gdk_cairo_set_source_pixbuf (cr, scaled, r->x + (r->width - size) / 2,
                                   r->y + (r->height - size) / 2);
      cairo_paint (cr);
      g_object_unref (scaled);
    }
}

/* ------------------------------------------------------------ fondos de las miniaturas
 *
 * Se leen de xfce4-desktop como lo hace xfdesktop 4.20: la clave es
 * /backdrop/screen0/monitor<conector>/workspace<n>/, sin heredar de otro
 * workspace (lo que falta toma el valor por defecto), y con
 * single-workspace-mode todos usan el workspace single-workspace-number. */

static void
xfspaces_unref0 (gpointer object)
{
  if (object != NULL)
    g_object_unref (object);
}

static void
xfspaces_surface_free0 (gpointer surface)
{
  if (surface != NULL)
    cairo_surface_destroy (surface);
}

static void
xfspaces_bg_clear (Xfspaces *xs,
                   gboolean  images)
{
  if (xs->bg_surfaces != NULL)
    g_ptr_array_set_size (xs->bg_surfaces, 0);
  if (images && xs->bg_images != NULL)
    g_hash_table_remove_all (xs->bg_images);
}

static void
xfspaces_bg_changed (Xfspaces *xs)
{
  xfspaces_bg_clear (xs, FALSE);
  if (xs->pager != NULL && GTK_IS_DRAWING_AREA (xs->pager))
    gtk_widget_queue_draw (xs->pager);
}

static void
xfspaces_desktop_changed (XfconfChannel *channel,
                          const gchar   *property,
                          const GValue  *value,
                          Xfspaces      *xs)
{
  if (!g_str_has_prefix (property, "/backdrop/"))
    return;
  /* otra imagen: las de antes ya no se usan (variety, p. ej., pone una nueva
   * cada vez) */
  xfspaces_bg_clear (xs, g_str_has_suffix (property, "/last-image"));
  xfspaces_bg_changed (xs);
}

/* La imagen reducida (a lo más BG_IMAGE_MAX), con su tamaño original en
 * "xfspaces-w" y "xfspaces-h". NULL si no se puede leer. */
static GdkPixbuf *
xfspaces_bg_image (Xfspaces    *xs,
                   const gchar *path)
{
  GdkPixbuf *pixbuf = NULL;
  gint w = 0, h = 0;

  if (g_hash_table_lookup_extended (xs->bg_images, path, NULL, (gpointer *) &pixbuf))
    return pixbuf;

  if (gdk_pixbuf_get_file_info (path, &w, &h) != NULL && w > 0 && h > 0)
    {
      pixbuf = w <= BG_IMAGE_MAX && h <= BG_IMAGE_MAX
               ? gdk_pixbuf_new_from_file (path, NULL)
               : gdk_pixbuf_new_from_file_at_scale (path, BG_IMAGE_MAX, BG_IMAGE_MAX,
                                                    TRUE, NULL);
      if (pixbuf != NULL)
        {
          g_object_set_data (G_OBJECT (pixbuf), "xfspaces-w", GINT_TO_POINTER (w));
          g_object_set_data (G_OBJECT (pixbuf), "xfspaces-h", GINT_TO_POINTER (h));
        }
    }
  g_hash_table_insert (xs->bg_images, g_strdup (path), pixbuf);
  return pixbuf;
}

static const gchar *
xfspaces_default_backdrop (void)
{
  guint i;

  for (i = 0; i < G_N_ELEMENTS (default_backdrops); i++)
    if (g_file_test (default_backdrops[i], G_FILE_TEST_IS_REGULAR))
      return default_backdrops[i];
  return NULL;
}

static gboolean
xfspaces_bg_color (Xfspaces    *xs,
                   const gchar *prefix,
                   const gchar *name,
                   GdkRGBA     *c)
{
  gchar *prop = g_strconcat (prefix, "/", name, NULL);
  GPtrArray *arr = xfconf_channel_get_arrayv (xs->desktop, prop);
  gdouble v[4] = { 1, 1, 1, 1 };   /* sin la clave: blanco, como xfdesktop */
  guint i;

  if (arr != NULL)
    {
      for (i = 0; i < arr->len && i < 4; i++)
        if (G_VALUE_HOLDS_DOUBLE ((GValue *) g_ptr_array_index (arr, i)))
          v[i] = g_value_get_double (g_ptr_array_index (arr, i));
      xfconf_array_free (arr);
    }
  g_free (prop);
  c->red = v[0]; c->green = v[1]; c->blue = v[2]; c->alpha = v[3];
  return TRUE;
}

/* Dibuja el fondo de un monitor (prefijo de sus claves) en el rectángulo r de
 * la miniatura; k es la escala de la pantalla a la miniatura y scale la de
 * los píxeles del dispositivo. */
static void
xfspaces_bg_draw_monitor (Xfspaces           *xs,
                          cairo_t            *cr,
                          const gchar        *prefix,
                          const GdkRectangle *r,
                          gint                image_style,
                          gdouble             k,
                          gint                scale)
{
  gchar *prop;
  gint color_style;
  GdkRGBA c1, c2;
  gchar *path;
  GdkPixbuf *image;

  cairo_save (cr);
  cairo_rectangle (cr, r->x, r->y, r->width, r->height);
  cairo_clip (cr);

  /* el lienzo de color */
  prop = g_strconcat (prefix, "/color-style", NULL);
  color_style = xfconf_channel_get_int (xs->desktop, prop, BG_COLOR_TRANSPARENT);
  g_free (prop);
  xfspaces_bg_color (xs, prefix, "rgba1", &c1);
  xfspaces_bg_color (xs, prefix, "rgba2", &c2);
  if (color_style == BG_COLOR_HORIZ || color_style == BG_COLOR_VERT)
    {
      cairo_pattern_t *pat = color_style == BG_COLOR_HORIZ
        ? cairo_pattern_create_linear (r->x, 0, r->x + r->width, 0)
        : cairo_pattern_create_linear (0, r->y, 0, r->y + r->height);

      cairo_pattern_add_color_stop_rgba (pat, 0, c1.red, c1.green, c1.blue, c1.alpha);
      cairo_pattern_add_color_stop_rgba (pat, 1, c2.red, c2.green, c2.blue, c2.alpha);
      cairo_set_source (cr, pat);
      cairo_paint (cr);
      cairo_pattern_destroy (pat);
    }
  else if (color_style != BG_COLOR_TRANSPARENT)
    {
      gdk_cairo_set_source_rgba (cr, &c1);
      cairo_paint (cr);
    }

  /* la imagen */
  prop = g_strconcat (prefix, "/last-image", NULL);
  path = xfconf_channel_get_string (xs->desktop, prop, NULL);
  g_free (prop);
  if (path == NULL || *path == '\0')
    {
      g_free (path);
      path = g_strdup (xfspaces_default_backdrop ());
    }
  image = image_style != BG_IMAGE_NONE && path != NULL ? xfspaces_bg_image (xs, path) : NULL;
  if (image != NULL)
    {
      gdouble iw = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (image), "xfspaces-w"));
      gdouble ih = GPOINTER_TO_INT (g_object_get_data (G_OBJECT (image), "xfspaces-h"));
      gdouble dw, dh, f;
      GdkPixbuf *scaled;
      gint pw, ph;

      switch (image_style)
        {
        case BG_IMAGE_CENTERED:
        case BG_IMAGE_TILED:
          dw = iw * k; dh = ih * k;
          break;
        case BG_IMAGE_STRETCHED:
          dw = r->width; dh = r->height;
          break;
        case BG_IMAGE_SCALED:
          f = MIN (r->width / iw, r->height / ih);
          dw = iw * f; dh = ih * f;
          break;
        default:          /* zoom, abarcar pantallas y valores desconocidos */
          f = MAX (r->width / iw, r->height / ih);
          dw = iw * f; dh = ih * f;
          break;
        }

      pw = MAX (1, (gint) (dw * scale + 0.5));
      ph = MAX (1, (gint) (dh * scale + 0.5));
      scaled = gdk_pixbuf_scale_simple (image, pw, ph, GDK_INTERP_BILINEAR);
      if (scaled != NULL)
        {
          cairo_scale (cr, 1.0 / scale, 1.0 / scale);
          if (image_style == BG_IMAGE_TILED)
            {
              gdk_cairo_set_source_pixbuf (cr, scaled, r->x * scale, r->y * scale);
              cairo_pattern_set_extend (cairo_get_source (cr), CAIRO_EXTEND_REPEAT);
            }
          else
            gdk_cairo_set_source_pixbuf (cr, scaled,
                                         (r->x + (r->width - dw) / 2) * scale,
                                         (r->y + (r->height - dh) / 2) * scale);
          cairo_paint (cr);
          g_object_unref (scaled);
        }
    }
  g_free (path);
  cairo_restore (cr);
}

/* El fondo del workspace n, de w × h, para pintarlo en su miniatura. */
static cairo_surface_t *
xfspaces_bg_render (Xfspaces *xs,
                    gint      n,
                    gint      w,
                    gint      h,
                    gint      scale)
{
  GdkScreen *gscreen = gdk_screen_get_default ();
  GdkDisplay *display = gdk_screen_get_display (gscreen);
  gint sw = MAX (1, wnck_screen_get_width (xs->screen));
  gint sh = MAX (1, wnck_screen_get_height (xs->screen));
  gdouble kx = (gdouble) w / sw, ky = (gdouble) h / sh;
  gint i, count = gdk_display_get_n_monitors (display), ws = n;
  cairo_surface_t *surface;
  cairo_t *cr;

  surface = cairo_image_surface_create (CAIRO_FORMAT_ARGB32, w * scale, h * scale);
  cairo_surface_set_device_scale (surface, scale, scale);
  cr = cairo_create (surface);

  if (xfconf_channel_get_bool (xs->desktop, "/backdrop/single-workspace-mode", FALSE))
    ws = xfconf_channel_get_int (xs->desktop, "/backdrop/single-workspace-number", 0);

  for (i = 0; i < count; i++)
    {
      GdkMonitor *monitor = gdk_display_get_monitor (display, i);
      gint factor = gdk_monitor_get_scale_factor (monitor);
      GdkRectangle geo, r;
      gchar *plug, *prefix, *prop;
      gint style;

      G_GNUC_BEGIN_IGNORE_DEPRECATIONS
      plug = gdk_screen_get_monitor_plug_name (gscreen, i);
      G_GNUC_END_IGNORE_DEPRECATIONS
      if (plug == NULL)
        continue;
      prefix = g_strdup_printf ("/backdrop/screen%d/monitor%s/workspace%d",
                                0, plug, ws);
      g_free (plug);
      prop = g_strconcat (prefix, "/image-style", NULL);
      style = xfconf_channel_get_int (xs->desktop, prop, BG_IMAGE_ZOOMED);
      g_free (prop);

      gdk_monitor_get_geometry (monitor, &geo);
      if (i == 0 && style == BG_IMAGE_SPANNING)
        {
          /* una imagen sobre todas las pantallas, con las claves del primero */
          GdkRectangle all = { 0, 0, w, h };

          xfspaces_bg_draw_monitor (xs, cr, prefix, &all, style, kx, scale);
          g_free (prefix);
          break;
        }
      r.x = (gint) (geo.x * factor * kx + 0.5);
      r.y = (gint) (geo.y * factor * ky + 0.5);
      r.width = MAX (1, (gint) ((geo.x + geo.width) * factor * kx + 0.5) - r.x);
      r.height = MAX (1, (gint) ((geo.y + geo.height) * factor * ky + 0.5) - r.y);
      xfspaces_bg_draw_monitor (xs, cr, prefix, &r, style, kx, scale);
      g_free (prefix);
    }
  cairo_destroy (cr);
  return surface;
}

/* El fondo del workspace n, de la caché (que se rehace si cambió el tamaño). */
static cairo_surface_t *
xfspaces_bg_surface (Xfspaces *xs,
                     gint      n,
                     gint      w,
                     gint      h,
                     gint      scale)
{
  if (w != xs->bg_w || h != xs->bg_h || scale != xs->bg_scale)
    {
      xfspaces_bg_clear (xs, FALSE);
      xs->bg_w = w;
      xs->bg_h = h;
      xs->bg_scale = scale;
    }
  if ((guint) n >= xs->bg_surfaces->len)
    g_ptr_array_set_size (xs->bg_surfaces, n + 1);
  if (g_ptr_array_index (xs->bg_surfaces, n) == NULL)
    g_ptr_array_index (xs->bg_surfaces, n) = xfspaces_bg_render (xs, n, w, h, scale);
  return g_ptr_array_index (xs->bg_surfaces, n);
}

/* Los colores de una miniatura en un estado (activo o no): los del tema o,
 * con el estilo personalizado, los elegidos en la pestaña Estilo. */
typedef struct
{
  GdkRGBA fill;        /* el workspace (opaco) */
  GdkRGBA hover;       /* el workspace con el mouse encima (opaco) */
  GdkRGBA text;        /* el nombre y los bordes de las ventanas (opaco) */
  GdkRGBA tint;        /* capa sobre el fondo de pantalla */
  GdkRGBA hover_tint;  /* y otra más con el mouse encima */
  GdkRGBA border;      /* el borde del activo */
} XfspacesMiniColors;

static GdkRGBA xfspaces_over (const GdkRGBA *top, const GdkRGBA *bottom);
static GdkRGBA xfspaces_auto_hover (const GdkRGBA *bg, const GdkRGBA *text);

static const gchar *
xfspaces_custom (Xfspaces *xs,
                 guint     st,
                 guint     at,
                 GdkRGBA  *color)
{
  const gchar *value = xs->custom_style ? xs->style[st][at] : NULL;

  if (value == NULL || *value == '\0' || (color != NULL && !gdk_rgba_parse (color, value)))
    return NULL;
  return value;
}

static void
xfspaces_mini_colors (Xfspaces            *xs,
                      guint                st,
                      const GdkRGBA       *panel,
                      const GdkRGBA       *fg,
                      const GdkRGBA       *selected,
                      XfspacesMiniColors  *c)
{
  gboolean active = st == STYLE_ACTIVE;
  GdkRGBA bg, hover, color;
  gboolean has_bg = xfspaces_custom (xs, st, STYLE_BACKGROUND, &bg) != NULL;
  gboolean has_hover = xfspaces_custom (xs, st, STYLE_HOVER, &hover) != NULL;
  gboolean has_color = xfspaces_custom (xs, st, STYLE_COLOR, &color) != NULL;

  /* el workspace: un poco distinto del panel; el activo, con el color de
   * selección del tema; o el fondo elegido, sobre el panel */
  c->fill = has_bg ? xfspaces_over (&bg, panel)
                   : active ? xfspaces_mix (panel, selected, 0.5) : xfspaces_mix (panel, fg, 0.08);
  c->text = has_color ? xfspaces_over (&color, &c->fill) : *fg;

  /* con el mouse encima: el elegido; si no, con estilo personalizado, uno
   * calculado para que el nombre se siga leyendo; con el del tema, más claro
   * hacia la letra */
  if (has_hover)
    c->hover = xfspaces_over (&hover, panel);
  else if (has_bg || has_color)
    c->hover = xfspaces_auto_hover (&c->fill, &c->text);
  else
    c->hover = xfspaces_mix (&c->fill, fg, 0.15);

  /* sobre el fondo de pantalla: el fondo elegido como capa (con su
   * transparencia); sin él, los inactivos se atenúan hacia el panel */
  if (has_bg)
    c->tint = bg;
  else
    {
      c->tint = *panel;
      c->tint.alpha = active ? 0 : 0.3;
    }
  if (has_hover)
    c->hover_tint = hover;
  else
    {
      c->hover_tint = c->text;
      c->hover_tint.alpha = 0.15;
    }

  /* el borde del activo: el color de selección o, con un fondo elegido, ese
   * fondo sin transparencia */
  c->border = *selected;
  if (has_bg)
    {
      c->border = bg;
      c->border.alpha = 1;
    }
}

/* El nombre del workspace dentro de su miniatura, centrado y sobre una franja
 * del color del workspace para que se lea encima de las ventanas. Todas las
 * miniaturas usan la misma forma: el texto completo con la letra del panel o
 * más chica; si no cabe, solo el número (con la numeración activa) o el
 * nombre acortado; si nada cabe, ninguno. */

/* Prepara el layout con el nombre del workspace n en esa forma y escala, con
 * la letra de su estado (fonts[STYLE_ACTIVE] o fonts[STYLE_INACTIVE]). */
static void
xfspaces_mini_name_layout (Xfspaces                    *xs,
                           PangoLayout                 *layout,
                           PangoFontDescription *const *fonts,
                           gint                         n,
                           XfspacesNameForm             form,
                           gdouble                      scale,
                           gint                         max_w)
{
  WnckWorkspace *workspace = wnck_screen_get_workspace (xs->screen, n);
  const gchar *name = workspace != NULL ? wnck_workspace_get_name (workspace) : NULL;
  gboolean active = workspace != NULL && workspace == wnck_screen_get_active_workspace (xs->screen);
  PangoFontDescription *font = pango_font_description_copy (fonts[active ? STYLE_ACTIVE
                                                                         : STYLE_INACTIVE]);
  gint base_size = pango_font_description_get_size (font);
  gchar *text;

  if (form == NAME_NUMBER || name == NULL || *name == '\0')
    text = g_strdup_printf ("%d", n + 1);
  else if (xs->numbering && !xfspaces_name_is_number (name, n))
    text = g_strdup_printf ("%d - %s", n + 1, name);
  else
    text = g_strdup (name);

  if (base_size <= 0)
    base_size = 10 * PANGO_SCALE;
  if (pango_font_description_get_size_is_absolute (font))
    pango_font_description_set_absolute_size (font, base_size * scale);
  else
    pango_font_description_set_size (font, (gint) (base_size * scale));
  pango_layout_set_font_description (layout, font);
  pango_layout_set_text (layout, text, -1);
  pango_layout_set_width (layout, form == NAME_SHORT ? max_w * PANGO_SCALE : -1);
  pango_layout_set_ellipsize (layout, form == NAME_SHORT ? PANGO_ELLIPSIZE_END
                                                         : PANGO_ELLIPSIZE_NONE);
  pango_font_description_free (font);
  g_free (text);
}

/* Busca la forma y la escala en que caben todos los nombres en miniaturas de
 * max_w × max_h. FALSE si ninguna. */
static gboolean
xfspaces_mini_name_fit (Xfspaces                    *xs,
                        PangoLayout                 *layout,
                        PangoFontDescription *const *fonts,
                        gint              max_w,
                        gint              max_h,
                        XfspacesNameForm *form,
                        gdouble          *scale)
{
  /* sin el nombre, solo el número */
  XfspacesNameForm forms[2] = { xs->mini_names ? NAME_FULL : NAME_NUMBER,
                                xs->numbering ? NAME_NUMBER : NAME_SHORT };
  gint count = wnck_screen_get_workspace_count (xs->screen);
  gint f, i, n, tw, th;

  if (max_w < 6 || max_h < 6)
    return FALSE;
  /* acortados solo si así se leen y se distinguen; si no, el número */
  if (forms[1] == NAME_SHORT
      && !xfspaces_short_fits (xs, layout, fonts,
                               name_scales[G_N_ELEMENTS (name_scales) - 1], max_w))
    forms[1] = NAME_NUMBER;
  for (f = 0; f < 2; f++)
    for (i = 0; i < (gint) G_N_ELEMENTS (name_scales); i++)
      {
        /* acortado solo con la letra más chica y si se alcanzan a ver unas letras */
        if (forms[f] == NAME_SHORT && i + 1 < (gint) G_N_ELEMENTS (name_scales))
          continue;
        for (n = 0; n < count; n++)
          {
            xfspaces_mini_name_layout (xs, layout, fonts, n, forms[f], name_scales[i], max_w);
            pango_layout_get_pixel_size (layout, &tw, &th);
            if (tw > max_w || th > max_h)
              break;
          }
        if (n == count)
          {
            *form = forms[f];
            *scale = name_scales[i];
            return TRUE;
          }
      }
  return FALSE;
}

/* Centrado (encima de la miniatura), arriba, abajo o a la izquierda (de los
 * íconos). */
typedef enum { NAME_AT_CENTER, NAME_AT_TOP, NAME_AT_BOTTOM, NAME_AT_LEFT } XfspacesNamePlace;

static void
xfspaces_mini_draw_name (cairo_t            *cr,
                         PangoLayout        *layout,
                         const GdkRectangle *r,
                         XfspacesNamePlace   place,
                         const GdkRGBA      *fill,
                         const GdkRGBA      *fg)
{
  gint tw, th, x, y;

  pango_layout_get_pixel_size (layout, &tw, &th);
  x = place == NAME_AT_LEFT ? r->x + 4 : r->x + (r->width - tw) / 2;
  y = place == NAME_AT_TOP ? r->y + 1
      : place == NAME_AT_BOTTOM ? r->y + r->height - th - 1
      : r->y + (r->height - th) / 2;
  xfspaces_cairo_color (cr, fill, 0.75);
  cairo_rectangle (cr, x - 2, y, tw + 4, th);
  cairo_fill (cr);
  gdk_cairo_set_source_rgba (cr, fg);
  cairo_move_to (cr, x, y);
  pango_cairo_show_layout (cr, layout);
}

static PangoLayout *xfspaces_mini_names_prepare (Xfspaces *xs, GtkWidget *area, gint w, gint h,
                                                 PangoFontDescription **fonts,
                                                 XfspacesNameForm *form, gdouble *scale);
static gint xfspaces_mini_names_height (Xfspaces *xs, PangoLayout *layout,
                                        PangoFontDescription *const *fonts,
                                        XfspacesNameForm form, gdouble scale);
static XfspacesNamePos xfspaces_name_place (Xfspaces *xs);
static gint xfspaces_mini_names_left (Xfspaces *xs, PangoLayout *layout,
                                      PangoFontDescription *const *fonts,
                                      XfspacesNameForm form, gdouble scale);

static gboolean
xfspaces_mini_draw (GtkWidget *area,
                    cairo_t   *cr,
                    Xfspaces  *xs)
{
  GtkStyleContext *ctx = gtk_widget_get_style_context (GTK_WIDGET (xs->plugin));
  GtkWidget *toplevel = gtk_widget_get_toplevel (area);
  WnckWorkspace *active = wnck_screen_get_active_workspace (xs->screen);
  WnckWindow *active_window = wnck_screen_get_active_window (xs->screen);
  gint w = gtk_widget_get_allocated_width (area);
  gint h = gtk_widget_get_allocated_height (area);
  gint n, count = wnck_screen_get_workspace_count (xs->screen);
  GdkRGBA fg, panel = { 0.2, 0.2, 0.2, 1 }, selected, *bg;
  GList *stacked = wnck_screen_get_windows_stacked (xs->screen), *li;
  PangoLayout *layout = NULL;
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  guint st;

  /* colores del panel y del tema */
  gtk_style_context_get_color (ctx, gtk_style_context_get_state (ctx), &fg);
  if (gtk_widget_is_toplevel (toplevel))
    {
      GtkStyleContext *top = gtk_widget_get_style_context (toplevel);

      gtk_style_context_get (top, gtk_style_context_get_state (top),
                             GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &bg, NULL);
      panel = *bg;
      panel.alpha = 1;
      gdk_rgba_free (bg);
    }
  if (!gtk_style_context_lookup_color (gtk_widget_get_style_context (area),
                                       "theme_selected_bg_color", &selected))
    selected = xfspaces_mix (&panel, &fg, 0.4);
  fg.alpha = 1;

  /* los nombres: la misma forma en todas las miniaturas; arriba o abajo, en
   * una franja del alto del más alto */
  xs->name_place = xfspaces_name_place (xs);
  layout = xfspaces_mini_names_prepare (xs, area, w, h, fonts, &form, &scale);
  xs->name_band = layout != NULL && xs->name_place != NAME_POS_INLINE
                  ? xfspaces_mini_names_height (xs, layout, fonts, form, scale) : 0;
  xs->name_left = layout != NULL && xs->mini_icons && xs->name_place == NAME_POS_INLINE
                  ? xfspaces_mini_names_left (xs, layout, fonts, form, scale) : 0;

  for (n = 0; n < count + (xs->spare >= count ? 1 : 0); n++)
    {
      /* el "+" (n == count) no es un workspace */
      WnckWorkspace *workspace = n < count ? wnck_screen_get_workspace (xs->screen, n) : NULL;
      gboolean is_active = workspace != NULL && workspace == active;
      gboolean hover = n == xs->hover_ws;
      XfspacesMiniColors c;
      GdkRectangle r, in, wr, content;
      GdkRGBA fill, win_fill;
      gboolean marked = FALSE;

      xfspaces_mini_rect (xs, w, h, n, &r);
      if (r.width <= 0 || r.height <= 0)
        continue;
      /* r: todo el workspace; in: sin la separación, para su contenido;
       * content: sin la franja del nombre, para las ventanas */
      xfspaces_mini_inner (xs, &r, &in);
      xfspaces_mini_content (xs, &in, &content);

      xfspaces_mini_colors (xs, is_active ? STYLE_ACTIVE : STYLE_INACTIVE,
                            &panel, &fg, &selected, &c);
      fill = hover ? c.hover : c.fill;
      gdk_cairo_set_source_rgba (cr, &fill);
      cairo_rectangle (cr, r.x, r.y, r.width, r.height);
      cairo_fill (cr);
      if (n == xs->spare)
        {
          /* el vacío: solo el "+", y el borde si es el activo */
          xfspaces_draw_plus (cr, &r, &c.text);
          if (is_active)
            {
              gdk_cairo_set_source_rgba (cr, &c.border);
              cairo_set_line_width (cr, 1);
              cairo_rectangle (cr, r.x + 0.5, r.y + 0.5, r.width - 1, r.height - 1);
              cairo_stroke (cr);
            }
          continue;
        }
      if (xs->mini_wallpaper)
        {
          /* el fondo de pantalla, teñido con su capa (la del mouse encima, si
           * está) */
          cairo_set_source_surface (cr, xfspaces_bg_surface (xs, n, content.width,
                                                             content.height,
                                                             gtk_widget_get_scale_factor (area)),
                                    content.x, content.y);
          cairo_rectangle (cr, content.x, content.y, content.width, content.height);
          cairo_fill (cr);
          gdk_cairo_set_source_rgba (cr, &c.tint);
          cairo_rectangle (cr, r.x, r.y, r.width, r.height);
          cairo_fill (cr);
          if (hover)
            {
              gdk_cairo_set_source_rgba (cr, &c.hover_tint);
              cairo_rectangle (cr, r.x, r.y, r.width, r.height);
              cairo_fill (cr);
            }
        }

      cairo_save (cr);
      cairo_rectangle (cr, r.x, r.y, r.width, r.height);
      cairo_clip (cr);
      win_fill = xfspaces_mix (&fill, &c.text, 0.25);
      if (xs->mini_icons)
        marked = xfspaces_mini_draw_icons (xs, cr, area, n, &in, &fill, &c.text);
      else for (li = stacked; li != NULL; li = li->next)
        if (xfspaces_mini_shows (li->data, workspace)
            && !(xs->dragging && li->data == xs->press_window))
          {
            GdkRGBA f = li->data == active_window ? xfspaces_mix (&fill, &selected, 0.7)
                                                  : win_fill;

            /* con fondo de pantalla, las ventanas dejan verlo un poco */
            if (xs->mini_wallpaper)
              f.alpha = 0.6;
            xfspaces_mini_window_rect (xs, li->data, &content, &wr);
            xfspaces_mini_draw_window (cr, li->data, &wr, &f, &c.text);
          }
      if (layout != NULL)
        {
          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, in.width - 4);
          xfspaces_mini_draw_name (cr, layout, &in,
                                   xs->name_place == NAME_POS_TOP ? NAME_AT_TOP
                                   : xs->name_place == NAME_POS_BOTTOM ? NAME_AT_BOTTOM
                                   : xs->mini_icons ? NAME_AT_LEFT : NAME_AT_CENTER,
                                   &fill, &c.text);
        }
      cairo_restore (cr);

      if (is_active)
        {
          /* sobre el fondo de pantalla, el borde más grueso para que se note */
          gint lw = xs->mini_wallpaper && r.width > 8 && r.height > 8 ? 2 : 1;

          gdk_cairo_set_source_rgba (cr, &c.border);
          cairo_set_line_width (cr, lw);
          cairo_rectangle (cr, r.x + lw / 2.0, r.y + lw / 2.0, r.width - lw, r.height - lw);
          cairo_stroke (cr);
        }
      /* el aviso del workspace, si no quedó en el ícono de su aplicación
       * (puede estar oculta, minimizada, o en el "+N") */
      else if (!marked && xfspaces_workspace_attention (xs, workspace))
        xfspaces_draw_attention (cr, area, &r, &fill);
    }

  /* los separadores: entre cada workspace y el siguiente de su línea, en el
   * medio del espacio entre ellos, más cortos que el panel */
  if (xs->separators)
    {
      gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;
      GdkRGBA line = fg;

      line.alpha = SEPARATOR_ALPHA;
      gdk_cairo_set_source_rgba (cr, &line);
      cairo_set_line_width (cr, 1);
      for (n = 0; n + 1 < count; n++)
        {
          GdkRectangle a, b;

          xfspaces_mini_rect (xs, w, h, n, &a);
          xfspaces_mini_rect (xs, w, h, n + 1, &b);
          if (horizontal && a.y == b.y && b.x > a.x + a.width)
            {
              gdouble x = (a.x + a.width + b.x) / 2.0;

              x = floor (x) + 0.5;
              cairo_move_to (cr, x, a.y + SEPARATOR_MARGIN);
              cairo_line_to (cr, x, a.y + a.height - SEPARATOR_MARGIN);
            }
          else if (!horizontal && a.x == b.x && b.y > a.y + a.height)
            {
              gdouble y = floor ((a.y + a.height + b.y) / 2.0) + 0.5;

              cairo_move_to (cr, a.x + SEPARATOR_MARGIN, y);
              cairo_line_to (cr, a.x + a.width - SEPARATOR_MARGIN, y);
            }
        }
      cairo_stroke (cr);
    }

  /* la ventana arrastrada, bajo el puntero */
  if (xs->dragging && xs->press_window != NULL && xs->press_ws >= 0)
    {
      GdkRectangle r, wr;
      GdkRGBA f = xfspaces_mix (&panel, &selected, 0.7);

      xfspaces_mini_rect (xs, w, h, xs->press_ws, &wr);
      xfspaces_mini_inner (xs, &wr, &r);
      xfspaces_mini_content (xs, &r, &r);
      if (xs->mini_icons)
        wr.width = wr.height = 16;    /* el ícono */
      else
        xfspaces_mini_window_rect (xs, xs->press_window, &r, &wr);
      wr.x = (gint) xs->drag_x - wr.width / 2;
      wr.y = (gint) xs->drag_y - wr.height / 2;
      cairo_push_group (cr);
      if (xs->mini_icons)
        xfspaces_draw_window_icon (cr, xs->press_window, &wr, gtk_widget_get_scale_factor (area));
      else
        xfspaces_mini_draw_window (cr, xs->press_window, &wr, &f, &fg);
      cairo_pop_group_to_source (cr);
      cairo_paint_with_alpha (cr, 0.75);
    }
  g_clear_object (&layout);
  for (st = 0; st < N_STYLE_STATES; st++)
    if (fonts[st] != NULL)
      pango_font_description_free (fonts[st]);
  return TRUE;
}

static void
xfspaces_mini_set_hover (Xfspaces *xs,
                         gint      n)
{
  if (xs->hover_ws != n)
    {
      xs->hover_ws = n;
      gtk_widget_queue_draw (xs->pager);
    }
}

/* Termina el clic o el arrastre (también si el selector se reconstruye). */
static void
xfspaces_mini_reset (Xfspaces *xs)
{
  if (xs->dragging || xs->ws_dragging)
    {
      xfce_panel_plugin_block_autohide (xs->plugin, FALSE);
      if (xs->pager != NULL && gtk_widget_get_window (xs->pager) != NULL)
        gdk_window_set_cursor (gtk_widget_get_window (xs->pager), NULL);
    }
  if (xs->press_window != NULL)
    g_object_remove_weak_pointer (G_OBJECT (xs->press_window), (gpointer *) &xs->press_window);
  xs->press_window = NULL;
  xs->press_ws = -1;
  xs->dragging = FALSE;
  xs->ws_dragging = FALSE;
}

static void xfspaces_single_menu_closed (GtkMenuShell *menu, gpointer data);

/* ---- workspace de cada aplicación (lo aplica el daemon de xfspaces) */

static gchar *xfspaces_find_program (void);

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

static void xfspaces_configure (XfcePanelPlugin *plugin, Xfspaces *xs);
static void xfspaces_open_workspace_settings (GtkMenuItem *item, Xfspaces *xs);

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
static GtkWidget *
xfspaces_shortcuts_item (void)
{
  GtkWidget *item = gtk_menu_item_new_with_mnemonic (_("Workspace _shortcuts"));

  gtk_menu_item_set_submenu (GTK_MENU_ITEM (item), gtk_menu_new ());
  g_signal_connect (item, "select", G_CALLBACK (xfspaces_fill_shortcuts), NULL);
  return item;
}

/* "Configuración de los workspaces…", en el menú del panel y en el de cada
 * ícono. */
static GtkWidget *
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
static void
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
static void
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

static gboolean
xfspaces_mini_press (GtkWidget      *area,
                     GdkEventButton *event,
                     Xfspaces       *xs)
{
  /* vista de íconos: el clic derecho en un ícono abre el menú de su ventana
   * (minimizar, mover a otro workspace, cerrar…); fuera de los íconos, el del
   * panel */
  if (event->button == 3 && event->type == GDK_BUTTON_PRESS
      && xs->mini_icons && xs->window_menu)
    {
      gint n = xfspaces_mini_workspace_at (xs, event->x, event->y);
      WnckWindow *window = n >= 0 && n != xs->spare
                           ? xfspaces_mini_window_at (xs, n, event->x, event->y) : NULL;

      if (window != NULL)
        {
          GtkWidget *menu = wnck_action_menu_new (window);

          xfspaces_assign_menu_item (xs, menu, window, n);
          xfspaces_properties_menu_item (xs, menu);
          g_signal_connect (menu, "deactivate", G_CALLBACK (xfspaces_single_menu_closed), NULL);
          xfce_panel_plugin_popup_menu (xs->plugin, GTK_MENU (menu), NULL, (GdkEvent *) event);
          return TRUE;
        }
      return FALSE;
    }

  if (event->button != 1 || event->type != GDK_BUTTON_PRESS)
    return FALSE;
  xfspaces_mini_reset (xs);
  xs->press_ws = xfspaces_mini_workspace_at (xs, event->x, event->y);
  xs->press_x = event->x;
  xs->press_y = event->y;
  if (xs->press_ws >= 0 && xs->press_ws != xs->spare)
    {
      xs->press_window = xfspaces_mini_window_at (xs, xs->press_ws, event->x, event->y);
      if (xs->press_window != NULL)
        g_object_add_weak_pointer (G_OBJECT (xs->press_window), (gpointer *) &xs->press_window);
    }
  return TRUE;
}

static gboolean
xfspaces_mini_motion (GtkWidget      *area,
                      GdkEventMotion *event,
                      Xfspaces       *xs)
{
  xfspaces_mini_set_hover (xs, xfspaces_mini_workspace_at (xs, event->x, event->y));

  /* arrastrar una ventana (no las fijas, que están en todos; en la vista de
   * íconos, si se pide) */
  if (xs->press_window != NULL && !xs->dragging
      && (!xs->mini_icons || xs->icons_drag)
      && !wnck_window_is_pinned (xs->press_window)
      && gtk_drag_check_threshold (area, (gint) xs->press_x, (gint) xs->press_y,
                                   (gint) event->x, (gint) event->y))
    {
      GdkCursor *cursor = gdk_cursor_new_from_name (gtk_widget_get_display (area), "grabbing");

      xs->dragging = TRUE;
      xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
      gdk_window_set_cursor (gtk_widget_get_window (area), cursor);
      if (cursor != NULL)
        g_object_unref (cursor);
    }
  /* desde un lugar sin ventanas (o con una que no se puede arrastrar: una
   * siempre visible, o un ícono sin el arrastre de íconos), se arrastra el
   * workspace, para reordenarlo */
  else if ((xs->press_window == NULL || wnck_window_is_pinned (xs->press_window)
            || (xs->mini_icons && !xs->icons_drag))
           && xs->press_ws >= 0 && xs->press_ws != xs->spare
           && !xs->dragging && !xs->ws_dragging && (event->state & GDK_BUTTON1_MASK)
           && gtk_drag_check_threshold (area, (gint) xs->press_x, (gint) xs->press_y,
                                        (gint) event->x, (gint) event->y))
    {
      GdkCursor *cursor = gdk_cursor_new_from_name (gtk_widget_get_display (area), "grabbing");

      xs->ws_dragging = TRUE;
      xfce_panel_plugin_block_autohide (xs->plugin, TRUE);
      gdk_window_set_cursor (gtk_widget_get_window (area), cursor);
      if (cursor != NULL)
        g_object_unref (cursor);
    }
  if (xs->dragging)
    {
      xs->drag_x = event->x;
      xs->drag_y = event->y;
      gtk_widget_queue_draw (area);
    }
  return FALSE;
}

static gboolean
xfspaces_mini_release (GtkWidget      *area,
                       GdkEventButton *event,
                       Xfspaces       *xs)
{
  gint n = xfspaces_mini_workspace_at (xs, event->x, event->y);
  WnckWorkspace *target = n >= 0 ? wnck_screen_get_workspace (xs->screen, n) : NULL;

  if (event->button != 1 || xs->press_ws < 0)
    return FALSE;

  if (xs->ws_dragging)
    {
      /* soltar un workspace en el lugar de otro lo lleva ahí (en el "+": al final) */
      gint to = n == xs->spare ? wnck_screen_get_workspace_count (xs->screen) - 1 : n;

      if (to >= 0 && to != xs->press_ws)
        xfspaces_reorder (xs, xs->press_ws, to);
    }
  else if (n >= 0 && n == xs->spare && target == NULL)
    {
      /* el "+": soltar una ventana la lleva a un workspace nuevo; un clic va a uno */
      if (xs->dragging && xs->press_window != NULL)
        xfspaces_spare_create (xs, xs->press_window, FALSE);
      else if (!xs->dragging && n == xs->press_ws)
        xfspaces_spare_create (xs, NULL, TRUE);
    }
  else if (xs->dragging)
    {
      /* soltar la ventana en otro workspace la lleva allá */
      if (target != NULL && xs->press_window != NULL && n != xs->press_ws)
        wnck_window_move_to_workspace (xs->press_window, target);
    }
  else if (target != NULL && n == xs->press_ws)
    {
      /* un clic cambia de workspace; en el activo, activa la ventana clicada */
      if (target != wnck_screen_get_active_workspace (xs->screen))
        wnck_workspace_activate (target, event->time);
      else if (xs->press_window != NULL)
        wnck_window_activate_transient (xs->press_window, event->time);
    }

  xfspaces_mini_reset (xs);
  gtk_widget_queue_draw (area);
  return TRUE;
}

static gboolean
xfspaces_mini_leave (GtkWidget        *area,
                     GdkEventCrossing *event,
                     Xfspaces         *xs)
{
  if (!xs->dragging)
    xfspaces_mini_set_hover (xs, -1);
  return FALSE;
}

/* En el workspace n, ¿hay íconos de ventanas siempre visibles? Si el punto
 * está sobre un ícono, *rect es el suyo y *pinned su ventana si es de una
 * siempre visible (si no, NULL); fuera de los íconos, *rect queda igual. */
static gboolean
xfspaces_mini_pinned_at (Xfspaces     *xs,
                         gint          n,
                         gdouble       x,
                         gdouble       y,
                         GdkRectangle *rect,
                         WnckWindow  **pinned)
{
  GdkRectangle r, ws, inner;
  gboolean any = FALSE;
  GArray *icons;
  gint more;
  guint i;

  *pinned = NULL;

  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (xs->pager),
                      gtk_widget_get_allocated_height (xs->pager), n, &r);
  xfspaces_mini_inner (xs, &r, &ws);
  xfspaces_mini_icon_area (xs, n, &ws, &inner);
  icons = xfspaces_mini_icons (xs, n, &inner, &more);
  for (i = 0; i < icons->len; i++)
    {
      XfspacesMiniIcon *icon = &g_array_index (icons, XfspacesMiniIcon, i);

      r = icon->r;
      any |= icon->pinned;
      if (x >= r.x - 1 && x < r.x + r.width + 1 && y >= r.y - 1 && y < r.y + r.height + 1)
        {
          *pinned = icon->window != NULL && icon->pinned ? icon->window : NULL;
          *rect = r;
          rect->x--;
          rect->y--;
          rect->width += 2;
          rect->height += 2;
        }
    }
  g_array_unref (icons);
  return any;
}

static gboolean
xfspaces_mini_query_tooltip (GtkWidget  *area,
                             gint        x,
                             gint        y,
                             gboolean    keyboard_mode,
                             GtkTooltip *tooltip,
                             Xfspaces   *xs)
{
  gint n = xfspaces_mini_workspace_at (xs, x, y);
  WnckWorkspace *workspace = n >= 0 ? wnck_screen_get_workspace (xs->screen, n) : NULL;
  const gchar *name;
  GdkRectangle r;
  gchar *text;

  if (xs->dragging || (workspace == NULL && n != xs->spare))
    return FALSE;
  name = workspace != NULL ? wnck_workspace_get_name (workspace) : NULL;
  if (n == xs->spare)
    text = g_strdup (_("New workspace: click to go to it, or drag a window here"));
  else
    text = xfspaces_name_is_number (name, n) ? g_strdup (name)
           : name != NULL && *name != '\0' ? g_strdup_printf ("%d - %s", n + 1, name)
                                         : g_strdup_printf (_("Workspace %d"), n + 1);
  /* así el tooltip cambia al pasar a otra miniatura */
  xfspaces_mini_rect (xs, gtk_widget_get_allocated_width (area),
                      gtk_widget_get_allocated_height (area), n, &r);
  if (xs->mini_icons && workspace != NULL)
    {
      /* sobre el ícono de una siempre visible, lo dice. Si el workspace
       * tiene alguna, el área del tooltip es el ícono bajo el puntero (o
       * solo el puntero, entre ellos), para que cambie al pasar a otro. */
      GdkRectangle ir = { x, y, 1, 1 };
      WnckWindow *pinned;

      if (xfspaces_mini_pinned_at (xs, n, x, y, &ir, &pinned))
        r = ir;
      if (pinned != NULL)
        {
          WnckClassGroup *group = wnck_window_get_class_group (pinned);
          const gchar *app = group != NULL ? wnck_class_group_get_name (group) : NULL;
          gchar *line = g_strdup_printf (_("%s: always visible, on all workspaces"),
                                         app != NULL && *app != '\0' ? app
                                         : wnck_window_get_name (pinned));
          gchar *both = g_strconcat (text, "\n", line, NULL);

          g_free (text);
          g_free (line);
          text = both;
        }
    }
  gtk_tooltip_set_text (tooltip, text);
  g_free (text);
  gtk_tooltip_set_tip_area (tooltip, &r);
  return TRUE;
}

/* Prepara los nombres de las miniaturas en un área de w × h: la letra de
 * cada estado en fonts y la forma y escala en que caben todos. NULL si no se
 * muestran o no caben; si no, el layout y fonts los libera quien llama. */
static PangoLayout *
xfspaces_mini_names_prepare (Xfspaces              *xs,
                             GtkWidget             *area,
                             gint                   w,
                             gint                   h,
                             PangoFontDescription **fonts,
                             XfspacesNameForm      *form,
                             gdouble               *scale)
{
  gint count = wnck_screen_get_workspace_count (xs->screen);
  PangoLayout *layout;
  GdkRectangle r;
  gint max_w, max_h;
  guint st;

  if ((!xs->mini_names && !xs->numbering) || count <= 0)
    return NULL;

  layout = gtk_widget_create_pango_layout (area, NULL);
  xfspaces_state_fonts (xs, layout, fonts);

  if (xfspaces_icons_row (xs))
    {
      /* en una fila cada workspace se ensancha: solo cuenta el alto */
      max_w = G_MAXINT / (4 * PANGO_SCALE);
      max_h = h - 2;
    }
  else
    {
      GdkRectangle outer;

      xfspaces_mini_rect (xs, w, h, 0, &outer);
      xfspaces_mini_inner (xs, &outer, &r);
      max_w = r.width - 4;
      max_h = r.height - 2;
    }
  /* arriba o abajo, el nombre deja lugar para los íconos o las ventanas (en
   * línea van al lado o debajo) */
  if (xfspaces_name_place (xs) != NAME_POS_INLINE)
    max_h -= MINI_ICON_MIN + 2;
  /* en línea en un panel vertical, el nombre deja a su lado una columna de
   * íconos de NAME_AUTO_ROOM píxeles y su margen (en uno horizontal el
   * workspace se alarga) */
  else if (xs->mini_icons && xfspaces_orientation (xs) == GTK_ORIENTATION_VERTICAL)
    max_w -= NAME_AUTO_ROOM + 4;

  if (!xfspaces_mini_name_fit (xs, layout, fonts, max_w, max_h, form, scale))
    {
      for (st = 0; st < N_STYLE_STATES; st++)
        g_clear_pointer (&fonts[st], pango_font_description_free);
      g_clear_object (&layout);
    }
  return layout;
}

/* El alto que ocupan los nombres sobre los íconos. */
static gint
xfspaces_mini_names_height (Xfspaces                    *xs,
                            PangoLayout                 *layout,
                            PangoFontDescription *const *fonts,
                            XfspacesNameForm             form,
                            gdouble                      scale)
{
  gint n, th, top = 0, count = wnck_screen_get_workspace_count (xs->screen);

  for (n = 0; n < count; n++)
    {
      xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
      pango_layout_get_pixel_size (layout, NULL, &th);
      top = MAX (top, th + 1);
    }
  return top;
}

/* Íconos en cuadrícula con el nombre en línea: el ancho que ocupan los
 * nombres a la izquierda (el del más largo, con su margen). */
static gint
xfspaces_mini_names_left (Xfspaces                    *xs,
                          PangoLayout                 *layout,
                          PangoFontDescription *const *fonts,
                          XfspacesNameForm             form,
                          gdouble                      scale)
{
  gint n, tw, left = 0, count = wnck_screen_get_workspace_count (xs->screen);

  for (n = 0; n < count; n++)
    {
      xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
      pango_layout_get_pixel_size (layout, &tw, NULL);
      left = MAX (left, tw + 6);
    }
  return left;
}

/* El alto de los nombres con la letra del panel, o 0 si no se muestran. */
static gint
xfspaces_names_full_height (Xfspaces *xs)
{
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  PangoLayout *layout;
  gint top;
  guint st;

  if ((!xs->mini_names && !xs->numbering) || wnck_screen_get_workspace_count (xs->screen) <= 0)
    return 0;
  layout = gtk_widget_create_pango_layout (xs->pager != NULL ? xs->pager
                                                             : GTK_WIDGET (xs->plugin), NULL);
  xfspaces_state_fonts (xs, layout, fonts);
  top = xfspaces_mini_names_height (xs, layout, fonts,
                                    xs->mini_names ? NAME_FULL : NAME_NUMBER, 1);
  for (st = 0; st < N_STYLE_STATES; st++)
    pango_font_description_free (fonts[st]);
  g_object_unref (layout);
  return top;
}

/* Dónde va el nombre: la opción. Automático, en un panel horizontal: arriba
 * si en cada fila cabe el nombre con NAME_AUTO_ROOM píxeles bajo él; si no,
 * en línea. En uno vertical, arriba. En el modo escritorio (deskbar), como
 * siempre: arriba de los íconos, encima de las miniaturas. */
static XfspacesNamePos
xfspaces_name_place (Xfspaces *xs)
{
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);
  gint lines, line;

  if (mode == XFCE_PANEL_PLUGIN_MODE_DESKBAR)
    return xs->mini_icons ? NAME_POS_TOP : NAME_POS_INLINE;
  if (xs->name_pos != NAME_POS_AUTO)
    return xs->name_pos;
  if (mode == XFCE_PANEL_PLUGIN_MODE_VERTICAL)
    return NAME_POS_TOP;
  lines = xfspaces_icons_row (xs) ? 1 : MAX (1, MIN ((gint) xs->lines,
                                                     xfspaces_grid_count (xs)));
  line = (xfce_panel_plugin_get_size (xs->plugin) - (lines - 1)) / lines;
  return line - 2 >= xfspaces_names_full_height (xs) + NAME_AUTO_ROOM
         ? NAME_POS_TOP : NAME_POS_INLINE;
}

/* En una fila: el ancho de cada workspace es el de sus íconos y el de su
 * nombre (a su lado, o el mayor si va arriba o abajo), y al menos el alto
 * del panel. Cambia el ancho del plugin. */
static void
xfspaces_icons_row_layout (Xfspaces *xs)
{
  gint h = gtk_widget_get_allocated_height (xs->pager);
  gint n, x = 0, count = xfspaces_grid_count (xs);
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  PangoLayout *layout;
  gboolean inline_name = xfspaces_name_place (xs) == NAME_POS_INLINE;
  gint band = 0;
  guint st;

  if (h <= 1)
    h = xfce_panel_plugin_get_size (xs->plugin);
  if (xs->row_rects == NULL)
    {
      xs->row_rects = g_array_new (FALSE, TRUE, sizeof (GdkRectangle));
      xs->row_left = g_array_new (FALSE, TRUE, sizeof (gint));
    }
  g_array_set_size (xs->row_rects, 0);
  g_array_set_size (xs->row_left, 0);

  layout = xfspaces_mini_names_prepare (xs, xs->pager, G_MAXINT / 4, h, fonts, &form, &scale);
  if (layout != NULL && !inline_name)
    band = xfspaces_mini_names_height (xs, layout, fonts, form, scale);

  for (n = 0; n < count; n++)
    {
      GdkRectangle big = { 0, 1, G_MAXINT / 4, h - 2 - band }, r = { x, 0, h, h };
      gint more, left = 0, icons_w = 0, name_w = 0;
      GArray *icons = xfspaces_mini_icons (xs, n, &big, &more);

      if (icons->len > 0)
        icons_w = (gint) icons->len * (g_array_index (icons, XfspacesMiniIcon, 0).r.width
                                       + MINI_ICON_GAP) - MINI_ICON_GAP;
      if (xfspaces_mini_icons_sep (icons))
        icons_w += MINI_ICON_SEP;
      g_array_unref (icons);
      if (layout != NULL)
        {
          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale, G_MAXINT / (4 * PANGO_SCALE));
          pango_layout_get_pixel_size (layout, &name_w, NULL);
          if (inline_name)
            left = name_w + (icons_w > 0 ? 6 : 8);    /* el nombre y su margen */
        }
      /* nombre, íconos y márgenes; al menos un cuadrado */
      r.width = inline_name ? MAX (h, left + icons_w + (icons_w > 0 ? 6 : 0))
                            : MAX (h, MAX (name_w + 8, icons_w + 6));
      r.width += 2 * xfspaces_padding (xs);
      g_array_append_val (xs->row_rects, r);
      g_array_append_val (xs->row_left, left);
      x += r.width + xfspaces_mini_gap (xs);
    }

  if (layout != NULL)
    {
      for (st = 0; st < N_STYLE_STATES; st++)
        pango_font_description_free (fonts[st]);
      g_object_unref (layout);
    }
  gtk_widget_set_size_request (xs->pager, MAX (1, x - xfspaces_mini_gap (xs))
                                          + xfspaces_spare_extra (xs), -1);
}

/* En la vista de íconos en cuadrícula, el largo de cada workspace a lo
 * largo del panel: el que necesitan las aplicaciones del workspace que más
 * tiene, en las filas (o columnas) de íconos que caben en el ancho across
 * del workspace, y su nombre. Todos los workspaces miden lo mismo. */
static gint
xfspaces_icons_grid_length (Xfspaces *xs,
                            gint      across)
{
  gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;
  gint n, apps = 0, name_w = 0, top = 0, len, size, fit, need;
  gboolean sep = FALSE;        /* algún workspace lleva la línea de las siempre visibles */
  gint count = xfspaces_grid_count (xs);
  gint lines = MAX (1, MIN ((gint) xs->lines, count));
  gint per = MAX (1, (count + lines - 1) / lines);
  PangoFontDescription *fonts[N_STYLE_STATES] = { NULL, NULL };
  XfspacesNameForm form = NAME_FULL;
  gdouble scale = 1;
  PangoLayout *layout;
  guint st;

  /* la aplicación más numerosa: con un área enorme caben todas */
  for (n = 0; n < count; n++)
    {
      GdkRectangle big = { 0, 0, G_MAXINT / 4, G_MAXINT / 4 };
      gint more;
      GArray *icons = xfspaces_mini_icons (xs, n, &big, &more);

      apps = MAX (apps, (gint) icons->len);
      sep |= xfspaces_mini_icons_sep (icons);
      g_array_unref (icons);
    }

  /* el nombre: en un panel horizontal, entero; en uno vertical, lo que
   * quepa en el ancho */
  layout = horizontal
           ? xfspaces_mini_names_prepare (xs, xs->pager, G_MAXINT / 4,
                                          across * lines + (lines - 1), fonts, &form, &scale)
           : xfspaces_mini_names_prepare (xs, xs->pager, across * lines + (lines - 1),
                                          G_MAXINT / 4, fonts, &form, &scale);
  if (layout != NULL)
    {
      /* en línea no ocupa alto: va a la izquierda */
      if (xfspaces_name_place (xs) != NAME_POS_INLINE)
        top = xfspaces_mini_names_height (xs, layout, fonts, form, scale);
      for (n = 0; n < count; n++)
        {
          gint tw;

          xfspaces_mini_name_layout (xs, layout, fonts, n, form, scale,
                                     G_MAXINT / (4 * PANGO_SCALE));
          pango_layout_get_pixel_size (layout, &tw, NULL);
          name_w = MAX (name_w, tw + 8);
        }
      for (st = 0; st < N_STYLE_STATES; st++)
        pango_font_description_free (fonts[st]);
      g_object_unref (layout);
    }

  if (horizontal)
    {
      /* alto fijo: tantas filas de íconos como quepan bajo el nombre */
      gint ah = across - top - 2;

      size = MIN (MINI_ICON_MAX, ah);
      fit = MAX (1, (ah + MINI_ICON_GAP) / (MAX (1, size) + MINI_ICON_GAP));
      n = (apps + fit - 1) / fit;
      need = n > 0 ? n * size + (n - 1) * MINI_ICON_GAP + 6 + (sep ? MINI_ICON_SEP : 0) : 0;
      /* el nombre, arriba o abajo de los íconos o a su izquierda */
      len = top > 0 || name_w == 0 ? MAX (across, MAX (need, name_w))
                                   : MAX (across, name_w - 2 + need);
    }
  else
    {
      /* ancho fijo: tantas columnas como quepan, y las filas que hagan
       * falta; con el nombre en línea, en lo que queda a su lado */
      gint aw = across - 2 - (top == 0 && name_w > 0 ? name_w - 2 : 0)
                - (sep ? MINI_ICON_SEP : 0);

      size = MIN (MINI_ICON_MAX, aw);
      fit = MAX (1, (aw + MINI_ICON_GAP) / (MAX (1, size) + MINI_ICON_GAP));
      n = MAX (1, (apps + fit - 1) / fit);
      need = top + n * size + (n - 1) * MINI_ICON_GAP + 4;
      len = MAX (need, across / 2);
    }
  len += 2 * xfspaces_padding (xs);
  return per * len + (per - 1) * xfspaces_mini_gap (xs) + xfspaces_spare_extra (xs);
}

static void xfspaces_miniature_size (Xfspaces *xs);

/* Cambió algo de las ventanas o los workspaces. */
static void
xfspaces_mini_changed (GtkWidget *area)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (area), "xfspaces");

  /* en la vista de íconos el tamaño depende de las aplicaciones */
  if (xs != NULL && xs->pager == area && xs->icon_view)
    xfspaces_miniature_size (xs);
  if (xs != NULL && xs->pager == area)
    xfspaces_spare_check (xs);
  gtk_widget_queue_draw (area);
}

/* Las miniaturas se vuelven a dibujar cuando cambia algo de una ventana. */
static void
xfspaces_mini_watch_window (WnckWindow *window,
                            GtkWidget  *area)
{
  static const gchar *signals[] = {
    "geometry-changed", "state-changed", "workspace-changed", "icon-changed" };
  guint i;

  for (i = 0; i < G_N_ELEMENTS (signals); i++)
    g_signal_connect_object (window, signals[i], G_CALLBACK (xfspaces_mini_changed),
                             area, G_CONNECT_SWAPPED);
}

static void
xfspaces_mini_window_opened (WnckScreen *screen,
                             WnckWindow *window,
                             GtkWidget  *area)
{
  xfspaces_mini_watch_window (window, area);
  xfspaces_mini_changed (area);
}

/* Tamaño de las miniaturas: proporcional a la pantalla, como el nativo. */
static void
xfspaces_miniature_size (Xfspaces *xs)
{
  XfcePanelPluginMode mode = xfce_panel_plugin_get_mode (xs->plugin);
  gint size = xfce_panel_plugin_get_size (xs->plugin);
  gint n = xfspaces_grid_count (xs);
  gint cols = MAX (1, ((gint) xs->lines + n - 1) / (gint) xs->lines);
  gint extra = xfspaces_spare_extra (xs);
  gdouble ratio = (gdouble) wnck_screen_get_width (xs->screen)
                  / MAX (1, wnck_screen_get_height (xs->screen));

  if (xs->pager == NULL || !GTK_IS_DRAWING_AREA (xs->pager))
    return;

  if (xfspaces_icons_row (xs))
    {
      xfspaces_icons_row_layout (xs);
      return;
    }
  if (xs->icon_view && mode != XFCE_PANEL_PLUGIN_MODE_DESKBAR)
    {
      gint lines = MAX (1, MIN ((gint) xs->lines, n));
      gint across = mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL
                    ? gtk_widget_get_allocated_height (xs->pager)
                    : gtk_widget_get_allocated_width (xs->pager);

      if (across <= 1)
        across = size;
      across = (across - (lines - 1)) / lines;
      if (mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
        gtk_widget_set_size_request (xs->pager, xfspaces_icons_grid_length (xs, across), -1);
      else
        gtk_widget_set_size_request (xs->pager, -1, xfspaces_icons_grid_length (xs, across));
      return;
    }
  /* y la separación a los lados de cada uno, a lo largo del panel */
  /* (y, con separadores, el espacio para ellos) */
  if (mode == XFCE_PANEL_PLUGIN_MODE_HORIZONTAL)
    {
      /* con el nombre arriba o abajo, la miniatura es lo que queda bajo él */
      gint line = size / xs->lines, band = 0;

      if (xfspaces_name_place (xs) != NAME_POS_INLINE)
        band = xfspaces_names_full_height (xs);
      if (line - band - 2 < MINI_ICON_MIN)
        band = 0;
      gtk_widget_set_size_request (xs->pager, (gint) ((line - band) * ratio * cols)
                                            + 2 * xfspaces_padding (xs) * cols
                                            + (cols - 1) * (xfspaces_mini_gap (xs) - MINI_GAP)
                                            + extra, -1);
    }
  else if (mode == XFCE_PANEL_PLUGIN_MODE_VERTICAL)
    {
      /* con el nombre arriba o abajo, cada workspace se alarga en su franja */
      gint band = xfspaces_name_place (xs) != NAME_POS_INLINE
                  ? xfspaces_names_full_height (xs) : 0;

      gtk_widget_set_size_request (xs->pager, -1, (gint) (size / xs->lines / ratio * cols)
                                                + band * cols
                                                + 2 * xfspaces_padding (xs) * cols
                                                + (cols - 1) * (xfspaces_mini_gap (xs) - MINI_GAP)
                                                + extra);
    }
  else
    gtk_widget_set_size_request (xs->pager, -1, (gint) (size / cols / ratio * xs->lines));
}

static void
xfspaces_build_miniatures (Xfspaces *xs)
{
  static const gchar *screen_signals[] = {
    "window-closed", "window-stacking-changed", "active-window-changed",
    "active-workspace-changed" };
  GList *li;
  guint i;

  /* el layout, como en la vista de botones: para los atajos de teclado */
  xs->layout_token = wnck_screen_try_set_workspace_layout (xs->screen, xs->layout_token,
                                                           xfspaces_icons_row (xs) ? 1 : xs->lines,
                                                           0);

  xs->pager = gtk_drawing_area_new ();
  g_object_set_data (G_OBJECT (xs->pager), "xfspaces", xs);
  gtk_widget_add_events (xs->pager, GDK_BUTTON_PRESS_MASK | GDK_BUTTON_RELEASE_MASK
                                    | GDK_POINTER_MOTION_MASK | GDK_LEAVE_NOTIFY_MASK
                                    | GDK_SCROLL_MASK | GDK_SMOOTH_SCROLL_MASK);
  gtk_widget_set_has_tooltip (xs->pager, TRUE);
  g_signal_connect (xs->pager, "draw", G_CALLBACK (xfspaces_mini_draw), xs);
  g_signal_connect (xs->pager, "button-press-event", G_CALLBACK (xfspaces_mini_press), xs);
  g_signal_connect (xs->pager, "button-release-event", G_CALLBACK (xfspaces_mini_release), xs);
  g_signal_connect (xs->pager, "motion-notify-event", G_CALLBACK (xfspaces_mini_motion), xs);
  g_signal_connect (xs->pager, "leave-notify-event", G_CALLBACK (xfspaces_mini_leave), xs);
  g_signal_connect (xs->pager, "query-tooltip", G_CALLBACK (xfspaces_mini_query_tooltip), xs);
  xfce_panel_plugin_add_action_widget (xs->plugin, xs->pager);

  for (i = 0; i < G_N_ELEMENTS (screen_signals); i++)
    g_signal_connect_object (xs->screen, screen_signals[i], G_CALLBACK (xfspaces_mini_changed),
                             xs->pager, G_CONNECT_SWAPPED);
  g_signal_connect_object (xs->screen, "window-opened",
                           G_CALLBACK (xfspaces_mini_window_opened), xs->pager, 0);
  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    xfspaces_mini_watch_window (li->data, xs->pager);
  for (li = wnck_screen_get_workspaces (xs->screen); li != NULL; li = li->next)
    g_signal_connect_object (li->data, "name-changed", G_CALLBACK (xfspaces_mini_changed),
                             xs->pager, G_CONNECT_SWAPPED);

  gtk_box_pack_start (GTK_BOX (xs->box), xs->pager, FALSE, FALSE, 0);
  xfspaces_miniature_size (xs);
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

static GtkWidget *
xfspaces_separator_new (GtkOrientation panel)
{
  GtkWidget *sep = gtk_separator_new (GTK_ORIENTATION_VERTICAL);

  gtk_style_context_add_class (gtk_widget_get_style_context (sep), "xfspaces-separator");
  xfspaces_orient_separator (sep, panel);
  return sep;
}

/* Botones y botón único: el aviso, sobre el botón ya dibujado. El del botón
 * único avisa de cualquier otro workspace. */
static gboolean
xfspaces_button_draw_attention (GtkWidget     *button,
                                cairo_t       *cr,
                                WnckWorkspace *workspace)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (button), "xfspaces");
  GdkRectangle r = { 0, 0, gtk_widget_get_allocated_width (button),
                     gtk_widget_get_allocated_height (button) };
  GtkWidget *toplevel = gtk_widget_get_toplevel (button);
  GdkRGBA under = { 0.2, 0.2, 0.2, 1 }, *bg;

  if (xs == NULL || !xfspaces_workspace_attention (xs, workspace))
    return FALSE;
  if (gtk_widget_is_toplevel (toplevel))
    {
      GtkStyleContext *top = gtk_widget_get_style_context (toplevel);

      gtk_style_context_get (top, gtk_style_context_get_state (top),
                             GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &bg, NULL);
      under = *bg;
      under.alpha = 1;
      gdk_rgba_free (bg);
    }
  xfspaces_draw_attention (cr, button, &r, &under);
  return FALSE;
}

/* Botones y botón único: se vuelven a dibujar cuando una ventana empieza o
 * deja de pedir atención, o cambia de workspace. (Las miniaturas ya lo hacen.) */
/* También: si una ventana entra al vacío o lo deja, el "+" cambia. */
static void
xfspaces_pager_changed (GtkWidget *pager)
{
  Xfspaces *xs = g_object_get_data (G_OBJECT (pager), "xfspaces");

  if (xs != NULL && xs->pager == pager)
    xfspaces_spare_check (xs);
  gtk_widget_queue_draw (pager);
}

static void
xfspaces_attention_watch_window (WnckWindow *window,
                                 GtkWidget  *pager)
{
  g_signal_connect_object (window, "state-changed", G_CALLBACK (xfspaces_pager_changed),
                           pager, G_CONNECT_SWAPPED);
  g_signal_connect_object (window, "workspace-changed", G_CALLBACK (xfspaces_pager_changed),
                           pager, G_CONNECT_SWAPPED);
}

static void
xfspaces_attention_window_opened (WnckScreen *screen,
                                  WnckWindow *window,
                                  GtkWidget  *pager)
{
  xfspaces_attention_watch_window (window, pager);
  xfspaces_pager_changed (pager);
}

static void
xfspaces_attention_watch (Xfspaces *xs)
{
  GList *li;

  g_object_set_data (G_OBJECT (xs->pager), "xfspaces", xs);
  g_signal_connect_object (xs->screen, "window-opened",
                           G_CALLBACK (xfspaces_attention_window_opened), xs->pager, 0);
  g_signal_connect_object (xs->screen, "window-closed", G_CALLBACK (xfspaces_pager_changed),
                           xs->pager, G_CONNECT_SWAPPED);
  g_signal_connect_object (xs->screen, "active-workspace-changed",
                           G_CALLBACK (gtk_widget_queue_draw), xs->pager, G_CONNECT_SWAPPED);
  for (li = wnck_screen_get_windows (xs->screen); li != NULL; li = li->next)
    xfspaces_attention_watch_window (li->data, xs->pager);
}

/* ---- el "+" de los workspaces automáticos */

static void
xfspaces_plus_clicked (GtkButton *button,
                       Xfspaces  *xs)
{
  xfspaces_spare_create (xs, NULL, TRUE);
}

/* Un botón "+" atenuado, del ancho de su texto: crea un workspace y va a él. */
static GtkWidget *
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

static void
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

/* ---- botón único */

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

static void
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

static void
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

/* ------------------------------------------------------------ estilo de los botones */

/* Un fondo: el de un estado, o el que tiene con el mouse encima. */
static void
xfspaces_css_background (GString     *css,
                         const gchar *selector,
                         const gchar *value)
{
  GdkRGBA rgba;
  gchar *color;

  if (value == NULL || !gdk_rgba_parse (&rgba, value))
    return;
  color = gdk_rgba_to_string (&rgba);
  g_string_append_printf (css, "%s { background-color: %s; background-image: none; }\n",
                          selector, color);
  g_free (color);
}

/* La letra y su color, en la etiqueta: algunos temas le dan color propio y no
 * lo hereda del botón. */
static void
xfspaces_css_label (GString     *css,
                    const gchar *selector,
                    const gchar *font,
                    const gchar *color)
{
  PangoFontDescription *desc;
  PangoFontMask mask;
  GdkRGBA rgba;
  GString *rule = g_string_new (NULL);

  if (color != NULL && gdk_rgba_parse (&rgba, color))
    {
      gchar *c = gdk_rgba_to_string (&rgba);
      g_string_append_printf (rule, " color: %s;", c);
      g_free (c);
    }

  if (font != NULL && *font != '\0')
    {
      desc = pango_font_description_from_string (font);
      mask = pango_font_description_get_set_fields (desc);

      if ((mask & PANGO_FONT_MASK_FAMILY) && pango_font_description_get_family (desc) != NULL)
        {
          gchar *family = g_strescape (pango_font_description_get_family (desc), NULL);
          g_string_append_printf (rule, " font-family: \"%s\";", family);
          g_free (family);
        }
      if ((mask & PANGO_FONT_MASK_SIZE) && pango_font_description_get_size (desc) > 0)
        {
          gchar size[G_ASCII_DTOSTR_BUF_SIZE];

          g_ascii_dtostr (size, sizeof (size),
                          (gdouble) pango_font_description_get_size (desc) / PANGO_SCALE);
          g_string_append_printf (rule, " font-size: %s%s;", size,
                                  pango_font_description_get_size_is_absolute (desc)
                                  ? "px" : "pt");
        }
      if (mask & PANGO_FONT_MASK_WEIGHT)
        g_string_append_printf (rule, " font-weight: %d;",
                                CLAMP ((gint) pango_font_description_get_weight (desc), 100, 900));
      if (mask & PANGO_FONT_MASK_STYLE)
        g_string_append_printf (rule, " font-style: %s;",
                                pango_font_description_get_style (desc) == PANGO_STYLE_ITALIC
                                ? "italic"
                                : pango_font_description_get_style (desc) == PANGO_STYLE_OBLIQUE
                                ? "oblique" : "normal");
      if (mask & PANGO_FONT_MASK_VARIANT)
        g_string_append_printf (rule, " font-variant: %s;",
                                pango_font_description_get_variant (desc) == PANGO_VARIANT_SMALL_CAPS
                                ? "small-caps" : "normal");
      if (mask & PANGO_FONT_MASK_STRETCH)
        {
          static const gchar *stretches[] = {
            "ultra-condensed", "extra-condensed", "condensed", "semi-condensed", "normal",
            "semi-expanded", "expanded", "extra-expanded", "ultra-expanded" };
          guint stretch = pango_font_description_get_stretch (desc);

          if (stretch < G_N_ELEMENTS (stretches))
            g_string_append_printf (rule, " font-stretch: %s;", stretches[stretch]);
        }
      pango_font_description_free (desc);
    }

  if (rule->len > 0)
    g_string_append_printf (css, "%s {%s }\n", selector, rule->str);
  g_string_free (rule, TRUE);
}

/* ---- fondo automático con el mouse encima */

/* Luminancia relativa (WCAG) de un color opaco. */
static gdouble
xfspaces_luminance (const GdkRGBA *c)
{
  gdouble ch[3] = { c->red, c->green, c->blue }, l[3];
  guint i;

  for (i = 0; i < 3; i++)
    l[i] = ch[i] <= 0.03928 ? ch[i] / 12.92 : pow ((ch[i] + 0.055) / 1.055, 2.4);
  return 0.2126 * l[0] + 0.7152 * l[1] + 0.0722 * l[2];
}

static gdouble
xfspaces_contrast (const GdkRGBA *a,
                   const GdkRGBA *b)
{
  gdouble la = xfspaces_luminance (a), lb = xfspaces_luminance (b);

  return (MAX (la, lb) + 0.05) / (MIN (la, lb) + 0.05);
}

/* top sobre bottom (opaco): el color que se ve. */
static GdkRGBA
xfspaces_over (const GdkRGBA *top,
               const GdkRGBA *bottom)
{
  GdkRGBA r;

  r.red   = top->red   * top->alpha + bottom->red   * (1 - top->alpha);
  r.green = top->green * top->alpha + bottom->green * (1 - top->alpha);
  r.blue  = top->blue  * top->alpha + bottom->blue  * (1 - top->alpha);
  r.alpha = 1;
  return r;
}

static GdkRGBA
xfspaces_mix (const GdkRGBA *a,
              const GdkRGBA *b,
              gdouble        f)
{
  GdkRGBA r;

  r.red   = a->red   + (b->red   - a->red)   * f;
  r.green = a->green + (b->green - a->green) * f;
  r.blue  = a->blue  + (b->blue  - a->blue)  * f;
  r.alpha = 1;
  return r;
}

/* El fondo con el mouse encima, calculado para que la letra se siga leyendo y
 * el cambio se note. Primero se mezcla el fondo hacia el opuesto de la letra
 * (más oscuro si la letra es clara), lo que aumenta el contraste; si así el
 * cambio no se notaría (el fondo ya es casi negro o blanco), hacia la letra.
 * Vale el primero que se distinga del fondo (1,2:1) sin que la letra baje de
 * 4,5:1 (o de lo que ya tenía, si era menos). */
static GdkRGBA
xfspaces_auto_hover (const GdkRGBA *bg,
                     const GdkRGBA *text)
{
  static const GdkRGBA black = { 0, 0, 0, 1 }, white = { 1, 1, 1, 1 };
  static const struct { gboolean to_text; gdouble f; } tries[] = {
    { FALSE, 0.3 }, { FALSE, 0.5 }, { TRUE, 0.25 }, { TRUE, 0.18 }, { TRUE, 0.12 } };
  const GdkRGBA *opposite = xfspaces_luminance (text) > 0.18 ? &black : &white;
  gdouble min_text = MIN (4.5, xfspaces_contrast (bg, text));
  guint i;

  for (i = 0; i < G_N_ELEMENTS (tries); i++)
    {
      GdkRGBA h = xfspaces_mix (bg, tries[i].to_text ? text : opposite, tries[i].f);

      if (xfspaces_contrast (&h, bg) >= 1.2 && xfspaces_contrast (&h, text) >= min_text)
        return h;
    }
  return xfspaces_mix (bg, opposite, 0.5);
}

/* El fondo y la letra (opacos, como se ven) de un botón sin el mouse encima:
 * los personalizados o, si no hay, los del tema, sobre el fondo del panel. */
static void
xfspaces_seen_colors (Xfspaces    *xs,
                      GtkWidget   *button,
                      const gchar *custom_bg,
                      const gchar *custom_color,
                      GdkRGBA     *bg,
                      GdkRGBA     *text)
{
  static const GdkRGBA black = { 0, 0, 0, 1 };
  GtkWidget *toplevel = gtk_widget_get_toplevel (button);
  GtkWidget *label = gtk_bin_get_child (GTK_BIN (button));
  GtkStyleContext *ctx;
  GdkRGBA *rgba, panel = black, b, t;

  if (gtk_widget_is_toplevel (toplevel))
    {
      ctx = gtk_widget_get_style_context (toplevel);
      gtk_style_context_get (ctx, gtk_style_context_get_state (ctx),
                             GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &rgba, NULL);
      /* un panel transparente deja ver el escritorio: se supone oscuro */
      panel = xfspaces_over (rgba, &black);
      gdk_rgba_free (rgba);
    }

  if (custom_bg == NULL || !gdk_rgba_parse (&b, custom_bg))
    {
      ctx = gtk_widget_get_style_context (button);
      gtk_style_context_get (ctx, gtk_style_context_get_state (ctx) & ~GTK_STATE_FLAG_PRELIGHT,
                             GTK_STYLE_PROPERTY_BACKGROUND_COLOR, &rgba, NULL);
      b = *rgba;
      gdk_rgba_free (rgba);
    }
  *bg = xfspaces_over (&b, &panel);

  if (custom_color == NULL || !gdk_rgba_parse (&t, custom_color))
    {
      ctx = gtk_widget_get_style_context (label != NULL ? label : button);
      gtk_style_context_get_color (ctx, gtk_style_context_get_state (ctx)
                                        & ~GTK_STATE_FLAG_PRELIGHT, &t);
    }
  *text = xfspaces_over (&t, bg);
}

/* Aplica el estilo personalizado a los botones (o lo quita). La grilla lleva
 * un nombre propio de este plugin, así el CSS no toca a nadie más. */
static void
xfspaces_apply_style (Xfspaces *xs)
{
  GString *css = g_string_new (NULL);
  gchar *name, *sel;
  guint st;

  name = g_strdup_printf ("xfspaces-%s", strrchr (xs->base, '/') + 1);
  if (xs->pager != NULL && GTK_IS_GRID (xs->pager))
    gtk_widget_set_name (xs->pager, name);
  /* la caja con el pin lleva otro nombre: el estilo de los botones no es para el pin */
  sel = g_strdup_printf ("%s-box", name);
  gtk_widget_set_name (xs->box, sel);
  g_free (sel);

  if (xs->separators)
    {
      /* el color de la letra del panel, tenue */
      GtkStyleContext *ctx = gtk_widget_get_style_context (GTK_WIDGET (xs->plugin));
      GdkRGBA fg;
      gchar *color;

      gtk_style_context_get_color (ctx, gtk_style_context_get_state (ctx), &fg);
      fg.alpha *= SEPARATOR_ALPHA;
      color = gdk_rgba_to_string (&fg);
      g_string_append_printf (css,
                              "#%s-box separator.xfspaces-separator {"
                              " background-color: %s; background-image: none;"
                              " min-width: 1px; min-height: 1px; border: none;"
                              " box-shadow: none; }\n",
                              name, color);
      g_free (color);
    }

  /* la separación elegida, como relleno de los botones a lo largo del panel
   * (sin elegir, el del tema) */
  if (xs->padding >= 0 && !xs->single && !xs->icon_view && !xs->miniature)
    {
      gboolean horizontal = xfspaces_orientation (xs) == GTK_ORIENTATION_HORIZONTAL;

      g_string_append_printf (css, "#%s button { padding-%s: %dpx; padding-%s: %dpx; }\n",
                              name, horizontal ? "left" : "top", xfspaces_padding (xs),
                              horizontal ? "right" : "bottom", xfspaces_padding (xs));
    }

  if (xs->custom_style)
    for (st = 0; st < N_STYLE_STATES; st++)
      {
        const gchar *state = st == STYLE_ACTIVE ? ":checked" : ":not(:checked)";

        /* Con el mouse encima: el fondo elegido para eso o, si no hay, uno
         * calculado (más abajo). */
        sel = g_strdup_printf ("#%s button%s:not(:hover)", name, state);
        xfspaces_css_background (css, sel, xs->style[st][STYLE_BACKGROUND]);
        g_free (sel);

        sel = g_strdup_printf ("#%s button%s:hover", name, state);
        xfspaces_css_background (css, sel, xs->style[st][STYLE_HOVER]);
        g_free (sel);

        sel = g_strdup_printf ("#%s button%s label", name, state);
        xfspaces_css_label (css, sel, xs->style[st][STYLE_FONT], xs->style[st][STYLE_COLOR]);
        g_free (sel);
      }

  if (xs->css == NULL)
    {
      /* un nivel sobre APPLICATION: libxfce4panel pone su propio relleno a
       * cada botón con esa prioridad, y en un empate gana el del botón */
      xs->css = gtk_css_provider_new ();
      gtk_style_context_add_provider_for_screen (gtk_widget_get_screen (GTK_WIDGET (xs->plugin)),
                                                 GTK_STYLE_PROVIDER (xs->css),
                                                 GTK_STYLE_PROVIDER_PRIORITY_APPLICATION + 1);
    }
  gtk_css_provider_load_from_data (xs->css, css->str, -1, NULL);

  /* Fondo automático con el mouse encima, para los estados sin uno elegido.
   * Se calcula con el estilo de arriba ya cargado, a partir de un botón en
   * ese estado. */
  if (xs->custom_style)
    {
      gboolean added = FALSE;

      for (st = 0; st < N_STYLE_STATES; st++)
        {
          const gchar *state = st == STYLE_ACTIVE ? ":checked" : ":not(:checked)";
          GtkWidget *sample = NULL;
          GdkRGBA bg, text, hover;
          gchar *color, *text_color;
          GSList *li;

          if (xs->style[st][STYLE_HOVER] != NULL && *xs->style[st][STYLE_HOVER] != '\0')
            continue;
          if (xs->single_button != NULL)
            sample = st == STYLE_ACTIVE ? xs->single_button : NULL;
          for (li = xs->buttons; li != NULL && sample == NULL; li = li->next)
            if (gtk_toggle_button_get_active (li->data) == (st == STYLE_ACTIVE))
              sample = li->data;
          if (sample == NULL)
            continue;

          xfspaces_seen_colors (xs, sample, xs->style[st][STYLE_BACKGROUND],
                                xs->style[st][STYLE_COLOR], &bg, &text);
          hover = xfspaces_auto_hover (&bg, &text);
          color = gdk_rgba_to_string (&hover);
          text_color = gdk_rgba_to_string (&text);
          g_string_append_printf (css,
                                  "#%s button%s:hover { background-color: %s;"
                                  " background-image: none; }\n",
                                  name, state, color);
          /* la letra del tema podría cambiar con el mouse encima: queda la
           * misma con la que se calculó el fondo */
          if (xs->style[st][STYLE_COLOR] == NULL || *xs->style[st][STYLE_COLOR] == '\0')
            g_string_append_printf (css, "#%s button%s:hover label { color: %s; }\n",
                                    name, state, text_color);
          g_free (color);
          g_free (text_color);
          added = TRUE;
        }
      if (added)
        gtk_css_provider_load_from_data (xs->css, css->str, -1, NULL);
    }

  g_string_free (css, TRUE);
  g_free (name);
}

static gboolean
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
  /* sin selector, el pin es lo único que queda del plugin: no se oculta */
  gtk_widget_set_visible (xs->status, xs->show_status || !xs->show_pager);

  /* separadores en los bordes del plugin y entre el pin y el selector */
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

  xfspaces_apply_style (xs);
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
static void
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

static void
xfspaces_open_workspace_settings (GtkMenuItem *item,
                                  Xfspaces    *xs)
{
  GError *error = NULL;

  if (!g_spawn_command_line_async (WORKSPACE_SETTINGS, &error))
    {
      xfspaces_spawn_error (xs, _("Could not open the workspace settings"), error);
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

/* ------------------------------------------------------------ estado de xfspaces */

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

  /* en pausa, el mismo pin atenuado, como el ícono de Generic Monitor */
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

static void
xfspaces_status_icon_size (Xfspaces *xs)
{
  gtk_image_set_pixel_size (GTK_IMAGE (xs->status_image),
                            xfce_panel_plugin_get_icon_size (xs->plugin));
}

static void
xfspaces_build_status (Xfspaces *xs)
{
  GFile *file;

  xs->status = xfce_panel_create_button ();
  gtk_widget_set_has_tooltip (xs->status, TRUE);
  g_signal_connect (xs->status, "query-tooltip",
                    G_CALLBACK (xfspaces_status_query_tooltip), xs);
  g_signal_connect (xs->status, "enter-notify-event", G_CALLBACK (xfspaces_status_enter), xs);
  g_signal_connect (xs->status, "clicked", G_CALLBACK (xfspaces_status_clicked), xs);
  xfce_panel_plugin_add_action_widget (xs->plugin, xs->status);

  xs->status_image = gtk_image_new_from_icon_name (STATUS_ICON, GTK_ICON_SIZE_BUTTON);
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
                                   _("The xfspaces program was not found. "
                                     "Install it with install.sh."));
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
  /* orden: separador, pin, separador, selector (lo agrega rebuild), separador */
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
}

XFCE_PANEL_PLUGIN_REGISTER (xfspaces_construct);
