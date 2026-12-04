project('xfspaces-panel-plugin', 'c',
  version: '0.1.0',
  license: 'GPL-2.0-or-later',
  default_options: ['warning_level=2'],
)

# El plugin del panel. El programa xfspaces (Python) lo instala install.sh.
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
