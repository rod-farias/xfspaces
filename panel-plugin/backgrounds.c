#include "xfspaces-plugin.h"

/* Los fondos de pantalla de las miniaturas.
 *
 * Se leen de xfce4-desktop como lo hace xfdesktop 4.20: la clave es
 * /backdrop/screen0/monitor<conector>/workspace<n>/, sin heredar de otro
 * workspace (lo que falta toma el valor por defecto), y con
 * single-workspace-mode todos usan el workspace single-workspace-number. */

/* La imagen de xfdesktop sin last-image depende de cómo se compiló: la de
 * Xubuntu o la de XFCE. */
static const gchar *default_backdrops[] = {
  "/usr/share/xfce4/backdrops/xubuntu-wallpaper.png",
  "/usr/share/backgrounds/xfce/xfce-x.svg",
  "/usr/share/backgrounds/xfce/xfce-shapes.svg",
};

void
xfspaces_unref0 (gpointer object)
{
  if (object != NULL)
    g_object_unref (object);
}

void
xfspaces_surface_free0 (gpointer surface)
{
  if (surface != NULL)
    cairo_surface_destroy (surface);
}

void
xfspaces_bg_clear (Xfspaces *xs,
                   gboolean  images)
{
  if (xs->bg_surfaces != NULL)
    g_ptr_array_set_size (xs->bg_surfaces, 0);
  if (images && xs->bg_images != NULL)
    g_hash_table_remove_all (xs->bg_images);
}

void
xfspaces_bg_changed (Xfspaces *xs)
{
  xfspaces_bg_clear (xs, FALSE);
  if (xs->pager != NULL && GTK_IS_DRAWING_AREA (xs->pager))
    gtk_widget_queue_draw (xs->pager);
}

void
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
cairo_surface_t *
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
