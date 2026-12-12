/*
 * xfspaces - Plugin del panel de Xfce para administrar xfspaces.
 *
 * Lo común a todos los archivos del plugin: la estructura Xfspaces (el
 * estado de una instancia del plugin), las constantes y las funciones que se
 * usan de un archivo a otro. Cada archivo .c dice al principio qué hace.
 */

#ifndef XFSPACES_PLUGIN_H
#define XFSPACES_PLUGIN_H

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
#define DEFAULT_SHOW_PAGER   TRUE    /* sin selector, el ícono de estado se muestra siempre */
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
#define NAME_AUTO_ROOM       16
/* Vista de íconos: como las miniaturas, pero con un ícono por aplicación en
 * vez de las ventanas a escala, y sin fondo de pantalla. Manda sobre
 * miniature-view, como el botón único. */
#define DEFAULT_ICON_VIEW    FALSE
#define DEFAULT_ICONS_ROW    FALSE   /* panel horizontal: los íconos en una fila */
#define DEFAULT_ICONS_RESERVE 0      /* espacio para tantos íconos por workspace (0: el justo) */
#define MAX_ICONS_RESERVE    30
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

/* El ícono de estado: el de xfspaces (icons/), o uno del tema si no está
 * instalado. */
#define STATUS_ICON          "xfspaces-symbolic"
#define STATUS_ICON_FALLBACK "view-grid-symbolic"
#define STATUS_DESKBAR_SIZE  24      /* en el modo escritorio (deskbar) */
#define STATUS_VERTICAL_SIZE 32      /* y en un panel vertical */
#define STATUS_OPACITY_OFF   0.35
/* Respaldo del monitor del archivo de PID: detecta un daemon que murió sin
 * borrarlo. */
#define STATUS_POLL_SECONDS  3


/* Cómo se muestra un nombre que no cabe: el texto completo con la letra
 * del panel o más chica; si no, solo el número (con la numeración activa)
 * o el nombre acortado. */
typedef enum { NAME_FULL, NAME_NUMBER, NAME_SHORT } XfspacesNameForm;
#define DRAG_OVER_DELAY      500     /* ms sobre un workspace con algo arrastrado, para ir a él */
#define N_NAME_SCALES        3       /* los tamaños de letra que se prueban */

typedef struct
{
  XfcePanelPlugin *plugin;
  XfconfChannel   *channel;
  gchar           *base;          /* /plugins/plugin-N */

  WnckHandle      *handle;
  WnckScreen      *screen;
  gint             layout_token;  /* dueño del _NET_DESKTOP_LAYOUT (vista de botones) */

  GtkWidget       *box;           /* el ícono de estado y el selector */
  GtkWidget       *pager;         /* GtkGrid de botones, o GtkDrawingArea de miniaturas */
  GSList          *buttons;       /* botones, en el orden de los workspaces */
  guint            rebuild_id;
  GSList          *child_watches; /* diálogos de Propiedades abiertos */

  /* estado de xfspaces */
  GtkWidget       *status;        /* botón con el ícono de estado */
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
  guint            icons_reserve; /* en ella, cada workspace con lugar para al menos
                                   * tantos íconos: el plugin no cambia de tamaño
                                   * al abrir o cerrar aplicaciones (0: el justo) */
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
  /* algo arrastrado desde otra aplicación sobre el selector */
  gint             over_ws;       /* el workspace en que está, o -1 */
  guint            over_timeout;  /* al cumplirse, se va a él */
  guint32          over_time;     /* la hora del último movimiento */
  GtkWidget       *sep_start;     /* en los bordes del plugin, y entre el ícono de estado */
  GtkWidget       *sep_status;    /* y el selector */
  GtkWidget       *sep_end;
  gchar           *style[N_STYLE_STATES][N_STYLE_ATTRS];
  GtkCssProvider  *css;           /* estilo personalizado (de toda la pantalla,
                                   * acotado al nombre de la grilla) */
  /* en el menú del panel: agregar un workspace después del que recibió el
   * clic derecho, o quitarlo (ocultos fuera de los workspaces) */
  GtkWidget       *insert_item;
  GtkWidget       *remove_item;
  GtkWidget       *save_item;
  GtkWidget       *workspace_sep;
} Xfspaces;

/* Vista de íconos: un ícono de un workspace. */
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

/* Tablas */
extern const gdouble name_scales[N_NAME_SCALES];

/* xfspaces-plugin.c */
void xfspaces_spawn_error (Xfspaces *xs, const gchar *message, GError *error);
void xfspaces_open_workspace_settings (GtkMenuItem *item, Xfspaces *xs);
gchar *xfspaces_find_program (void);
void xfspaces_configure (XfcePanelPlugin *plugin, Xfspaces *xs);

/* settings.c */
void xfspaces_load_settings (Xfspaces *xs);
void xfspaces_inherit_native_settings (Xfspaces *xs);
void xfspaces_property_changed (XfconfChannel *channel, const gchar *property, const GValue *value,
                                Xfspaces *xs);

/* pager.c */
gboolean xfspaces_bottom_to_top (Xfspaces *xs);
gboolean xfspaces_scroll_event (GtkWidget *widget, GdkEventScroll *event, Xfspaces *xs);
void xfspaces_reorder (Xfspaces *xs, gint from, gint to);
void xfspaces_active_workspace_changed (WnckScreen *screen, WnckWorkspace *previous, Xfspaces *xs);
GtkOrientation xfspaces_orientation (Xfspaces *xs);
guint xfspaces_label_angle (Xfspaces *xs);
void xfspaces_release_layout (Xfspaces *xs);
gboolean xfspaces_create_expired (gpointer data);
void xfspaces_spare_create (Xfspaces *xs, WnckWindow *window, gboolean go);
void xfspaces_spare_created (WnckScreen *screen, WnckWorkspace *workspace, Xfspaces *xs);
void xfspaces_spare_check (Xfspaces *xs);
gint xfspaces_grid_count (Xfspaces *xs);
gint xfspaces_spare_extra (Xfspaces *xs);
GtkWidget *xfspaces_separator_new (GtkOrientation panel);
gboolean xfspaces_rebuild (gpointer data);
void xfspaces_queue_rebuild (Xfspaces *xs);
void xfspaces_workspaces_changed (WnckScreen *screen, WnckWorkspace *workspace, Xfspaces *xs);

/* buttons.c */
void xfspaces_plus_clicked (GtkButton *button, Xfspaces *xs);
GtkWidget *xfspaces_plus_button_new (Xfspaces *xs);
void xfspaces_build_buttons (Xfspaces *xs);
void xfspaces_button_mark_target (Xfspaces *xs, gint target);

/* drag-over.c */
void xfspaces_drag_over_watch (Xfspaces *xs);
void xfspaces_drag_over_stop (Xfspaces *xs);

/* labels.c */
void xfspaces_state_fonts (Xfspaces *xs, PangoLayout *layout, PangoFontDescription **fonts);
gboolean xfspaces_name_is_number (const gchar *name, gint number);
void xfspaces_workspace_label (WnckWorkspace *workspace, GtkWidget *label);
gboolean xfspaces_short_fits (Xfspaces *xs, PangoLayout *layout,
                              PangoFontDescription *const *fonts, gdouble scale, gint max_w);
void xfspaces_fit_label (Xfspaces *xs, GtkWidget *label, WnckWorkspace *workspace);

/* miniatures.c */
void xfspaces_draw_plus (cairo_t *cr, const GdkRectangle *r, const GdkRGBA *color);
gint xfspaces_padding (Xfspaces *xs);
void xfspaces_mini_inner (Xfspaces *xs, const GdkRectangle *outer, GdkRectangle *inner);
gint xfspaces_mini_gap (Xfspaces *xs);
guint xfspaces_lines (Xfspaces *xs);
gboolean xfspaces_icons_row (Xfspaces *xs);
void xfspaces_mini_rect (Xfspaces *xs, gint w, gint h, gint n, GdkRectangle *r);
gint xfspaces_mini_workspace_at (Xfspaces *xs, gdouble x, gdouble y);
gboolean xfspaces_mini_shows (WnckWindow *window, WnckWorkspace *workspace);
void xfspaces_mini_window_rect (Xfspaces *xs, WnckWindow *window, const GdkRectangle *ws,
                                GdkRectangle *r);
XfspacesNamePos xfspaces_name_place (Xfspaces *xs);
void xfspaces_miniature_size (Xfspaces *xs);
void xfspaces_build_miniatures (Xfspaces *xs);

/* mini-draw.c */
void xfspaces_mini_name_layout (Xfspaces *xs, PangoLayout *layout,
                                PangoFontDescription *const *fonts, gint n, XfspacesNameForm form,
                                gdouble scale, gint max_w);
gboolean xfspaces_mini_draw (GtkWidget *area, cairo_t *cr, Xfspaces *xs);
void xfspaces_mini_set_hover (Xfspaces *xs, gint n);
void xfspaces_mini_reset (Xfspaces *xs);
PangoLayout *xfspaces_mini_names_prepare (Xfspaces *xs, GtkWidget *area, gint w, gint h,
                                          PangoFontDescription **fonts, XfspacesNameForm *form,
                                          gdouble *scale);
gint xfspaces_mini_names_height (Xfspaces *xs, PangoLayout *layout,
                                 PangoFontDescription *const *fonts, XfspacesNameForm form,
                                 gdouble scale);

/* mini-windows.c */
gboolean xfspaces_mini_icons_sep (GArray *icons);
GArray *xfspaces_mini_icons (Xfspaces *xs, gint n, const GdkRectangle *area, gint *more);
void xfspaces_mini_icon_area (Xfspaces *xs, gint n, const GdkRectangle *ws, GdkRectangle *area);
void xfspaces_mini_content (Xfspaces *xs, const GdkRectangle *ws, GdkRectangle *content);
void xfspaces_draw_window_icon (cairo_t *cr, WnckWindow *window, const GdkRectangle *r, gint scale);
gboolean xfspaces_mini_draw_icons (Xfspaces *xs, cairo_t *cr, GtkWidget *area, gint n,
                                   const GdkRectangle *ws, const GdkRGBA *fill,
                                   const GdkRGBA *text);
WnckWindow *xfspaces_mini_window_at (Xfspaces *xs, gint n, gdouble x, gdouble y);
void xfspaces_cairo_color (cairo_t *cr, const GdkRGBA *c, gdouble alpha);
void xfspaces_mini_draw_window (cairo_t *cr, WnckWindow *window, const GdkRectangle *r,
                                const GdkRGBA *fill, const GdkRGBA *border);

/* mini-events.c */
gboolean xfspaces_mini_press (GtkWidget *area, GdkEventButton *event, Xfspaces *xs);
gboolean xfspaces_mini_motion (GtkWidget *area, GdkEventMotion *event, Xfspaces *xs);
gboolean xfspaces_mini_release (GtkWidget *area, GdkEventButton *event, Xfspaces *xs);
gboolean xfspaces_mini_leave (GtkWidget *area, GdkEventCrossing *event, Xfspaces *xs);
gboolean xfspaces_mini_query_tooltip (GtkWidget *area, gint x, gint y, gboolean keyboard_mode,
                                      GtkTooltip *tooltip, Xfspaces *xs);

/* backgrounds.c */
void xfspaces_unref0 (gpointer object);
void xfspaces_surface_free0 (gpointer surface);
void xfspaces_bg_clear (Xfspaces *xs, gboolean images);
void xfspaces_bg_changed (Xfspaces *xs);
void xfspaces_desktop_changed (XfconfChannel *channel, const gchar *property, const GValue *value,
                               Xfspaces *xs);
cairo_surface_t *xfspaces_bg_surface (Xfspaces *xs, gint n, gint w, gint h, gint scale);

/* attention.c */
gboolean xfspaces_window_attention (Xfspaces *xs, WnckWindow *window);
gboolean xfspaces_workspace_attention (Xfspaces *xs, WnckWorkspace *workspace);
void xfspaces_attention_color (GtkWidget *widget, GdkRGBA *color);
void xfspaces_draw_attention (cairo_t *cr, GtkWidget *widget, const GdkRectangle *r,
                              const GdkRGBA *under);
gboolean xfspaces_button_draw_attention (GtkWidget *button, cairo_t *cr, WnckWorkspace *workspace);
void xfspaces_attention_watch (Xfspaces *xs);

/* menus.c */
GtkWidget *xfspaces_shortcuts_item (void);
GtkWidget *xfspaces_workspace_settings_item (Xfspaces *xs);
void xfspaces_properties_menu_item (Xfspaces *xs, GtkWidget *menu);
void xfspaces_assign_menu_item (Xfspaces *xs, GtkWidget *menu, WnckWindow *window, gint n);
void xfspaces_workspace_menu_items (Xfspaces *xs, GtkWidget *menu, gint n);
void xfspaces_panel_menu_items (Xfspaces *xs);
void xfspaces_add_action_widget (Xfspaces *xs, GtkWidget *widget);

/* single.c */
void xfspaces_single_menu_closed (GtkMenuShell *menu, gpointer data);
void xfspaces_build_single (Xfspaces *xs);

/* style.c */
GdkRGBA xfspaces_over (const GdkRGBA *top, const GdkRGBA *bottom);
GdkRGBA xfspaces_mix (const GdkRGBA *a, const GdkRGBA *b, gdouble f);
GdkRGBA xfspaces_auto_hover (const GdkRGBA *bg, const GdkRGBA *text);
void xfspaces_apply_style (Xfspaces *xs);

/* status.c */
void xfspaces_status_icon_size (Xfspaces *xs);
void xfspaces_build_status (Xfspaces *xs);

#endif /* XFSPACES_PLUGIN_H */
