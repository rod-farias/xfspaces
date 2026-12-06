#include "xfspaces-plugin.h"

/* El estilo personalizado de los botones (Propiedades → Estilo), como CSS,
 * y los colores que se calculan para que el texto se lea. */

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
GdkRGBA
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

GdkRGBA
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
GdkRGBA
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
void
xfspaces_apply_style (Xfspaces *xs)
{
  GString *css = g_string_new (NULL);
  gchar *name, *sel;
  guint st;

  name = g_strdup_printf ("xfspaces-%s", strrchr (xs->base, '/') + 1);
  if (xs->pager != NULL && GTK_IS_GRID (xs->pager))
    gtk_widget_set_name (xs->pager, name);
  /* la caja con el ícono de estado lleva otro nombre: el estilo de los botones
   * no es para ese ícono */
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
