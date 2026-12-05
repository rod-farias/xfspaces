project('xfspaces', 'c',
  # la versión está en el archivo VERSION (tools/bump-version.sh)
  version: files('VERSION'),
  license: 'GPL-2.0-or-later',
  default_options: ['warning_level=2'],
)

# El plugin del panel. El programa xfspaces (Python) lo instala install.sh.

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

shared_module('xfspaces',
  'panel-plugin/xfspaces-plugin.c',
  dependencies: deps,
  c_args: ['-Wno-unused-parameter'],
  install: true,
  install_dir: get_option('libdir') / 'xfce4' / 'panel' / 'plugins',
)

install_data('panel-plugin/xfspaces.desktop',
  install_dir: get_option('datadir') / 'xfce4' / 'panel' / 'plugins',
)

subdir('po')
