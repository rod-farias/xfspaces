#include "xfspaces-plugin.h"

/* Los nombres de los workspaces en los botones: con la letra de cada
 * estado y, si no caben, más chicos, acortados o solo el número. */

const gdouble name_scales[N_NAME_SCALES] = { 1.0, 0.85, 0.7 };

/* La letra de cada estado: la del layout (la del panel) o, con el estilo
 * personalizado, la elegida para ese estado (lo que no diga, como el tamaño,
 * queda como el del panel). */
void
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
gboolean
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

void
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

gboolean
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
void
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
