#include "xfspaces-plugin.h"

/* Los avisos de las ventanas que piden atención (urgentes o que piden el
 * foco): un punto en su workspace o, en la vista de íconos, en el ícono de
 * su aplicación. Solo en los workspaces que no estás viendo. */

/* ¿Pide atención la ventana en un workspace que no es el activo? Las siempre
 * visibles ya se ven en el activo. */
gboolean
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
gboolean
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

void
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
void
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

/* Botones y botón único: el aviso, sobre el botón ya dibujado. El del botón
 * único avisa de cualquier otro workspace. */
gboolean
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

void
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
