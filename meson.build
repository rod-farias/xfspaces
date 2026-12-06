project('xfspaces', 'c',
  # la versión está en el archivo VERSION (tools/bump-version.sh)
  version: files('VERSION'),
  license: 'GPL-2.0-or-later',
  default_options: ['warning_level=2'],
)

# El plugin del panel. El programa xfspaces (bin/ y el paquete xfspaces/, en
# Python) lo instala install.sh.

# Textos traducidos (gettext): el dominio es el nombre del proyecto.
add_project_arguments(
  '-DGETTEXT_PACKAGE="' + meson.project_name() + '"',
  '-DLOCALEDIR="' + (get_option('prefix') / get_option('localedir')) + '"',
  language: 'c')

deps = [
  dependency('libxfce4panel-2.0', version: '>= 4.16'),
  dependency('libxfconf-0'),
  dependency('libwnck-3.0', version: '>= 43'),
  dependency('gtk+-3.0'),
  dependency('gdk-x11-3.0'),
  meson.get_compiler('c').find_library('m', required: false),
]

plugin_sources = files(
  'panel-plugin/xfspaces-plugin.c',   # el plugin: construcción, panel y Propiedades
  'panel-plugin/settings.c',          # la configuración (xfconf)
  'panel-plugin/pager.c',             # el selector: armarlo, cambiar y reordenar workspaces
  'panel-plugin/buttons.c',           # vista de botones
  'panel-plugin/labels.c',            # los nombres de los botones: que quepan
  'panel-plugin/single.c',            # botón único
  'panel-plugin/miniatures.c',        # miniaturas y vista de íconos: tamaño y lugar
  'panel-plugin/mini-draw.c',         # …su dibujo y sus nombres
  'panel-plugin/mini-windows.c',      # …las ventanas o los íconos de cada workspace
  'panel-plugin/mini-events.c',       # …el mouse: clic, arrastre, tooltip
  'panel-plugin/backgrounds.c',       # los fondos de pantalla de las miniaturas
  'panel-plugin/attention.c',         # los avisos de ventanas que piden atención
  'panel-plugin/style.c',             # el estilo personalizado (CSS)
  'panel-plugin/menus.c',             # los menús: workspace de cada aplicación, atajos
  'panel-plugin/status.c',            # el ícono con el estado de xfspaces
)

shared_module('xfspaces',
  plugin_sources,
  dependencies: deps,
  c_args: ['-Wno-unused-parameter'],
  # solo se exporta lo que registra el plugin (XFCE_PANEL_PLUGIN_REGISTER)
  gnu_symbol_visibility: 'hidden',
  install: true,
  install_dir: get_option('libdir') / 'xfce4' / 'panel' / 'plugins',
)

# El ícono de xfspaces: a color (lista de plugins, Propiedades, Autoarranque)
# y simbólico (el estado, en el panel; en pausa, en la bandeja de estado). install.sh también los instala, para
# el programa sin el plugin.
install_data('icons/xfspaces.svg', 'icons/xfspaces-symbolic.svg',
  'icons/xfspaces-paused-symbolic.svg',
  install_dir: get_option('datadir') / 'icons' / 'hicolor' / 'scalable' / 'apps')

install_data('panel-plugin/xfspaces.desktop',
  install_dir: get_option('datadir') / 'xfce4' / 'panel' / 'plugins',
)

subdir('po')
