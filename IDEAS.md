# Ideas pendientes

Ideas para xfspaces que todavía no se empiezan. Ninguna está decidida: aquí queda qué serían, qué parte ya existe y qué habría que resolver. Las que se descartaron están al final, con el motivo.

## Mejoras pequeñas, sin nada nuevo que configurar

Funcionan solas o no se notan hasta que hacen falta. Ninguna agrega opciones a Propiedades.

- **Clic del medio en el ícono de una ventana para cerrarla**, como en las pestañas del navegador (vista de íconos). Un clic sin querer podría cerrar algo, aunque la aplicación aún pregunta si hay cambios sin guardar.
- **Deshacer al quitar un workspace.** Una notificación con *Deshacer*, durante unos segundos, le devuelve su nombre, fondo, íconos, aplicaciones y acciones. Hay que guardar todo lo que cambia al renumerar.
- **Respaldo de la configuración:** `xfspaces export` e `import`, en un solo archivo, para cambiar de equipo o reinstalar.
- **Autocompletar con Tab** en bash: los comandos y los nombres de los workspaces, aplicaciones y guardados.

## A futuro: preparación para Wayland con libxfce4windowing en vez de libwnck

xfspaces depende de X11: usa libwnck para ventanas y workspaces, lee y cambia los ajustes de xfwm4 con xfconf, y usa propiedades de X como `_NET_WM_PID` y `_NET_STARTUP_ID`. En una sesión Wayland nada de eso funciona.

- **Qué hay:** Xfce hizo libxfce4windowing para reemplazar a libwnck. Tiene casi la misma API (pantallas, workspaces, ventanas) y funciona en X11 y en Wayland. Ya la usan el panel y xfdesktop.
- **Primer paso, útil también en X11:** juntar todo el uso de libwnck en una sola capa. Después habría que cambiar esa capa por libxfce4windowing.
- **Límites en Wayland:** el compositor decide qué puede hacer cada programa.
  - Listar, activar, crear y eliminar workspaces: `ext-workspace-v1`.
  - Listar, activar, minimizar y cerrar ventanas: `wlr-foreign-toplevel-management`.
  - Mover una ventana a otro workspace, y quizá cambiar nombres, no está en los protocolos estándar. Dependería del compositor (labwc, Wayfire o xfwl4, el compositor que prepara Xfce).
- **Habría que rehacer:**
  - los ajustes de xfwm4 (nombres y cantidad de workspaces), que pasarían al compositor;
  - el aviso de arranque de las aplicaciones, que pasaría a xdg-activation;
  - el PID de cada ventana, que en general no se puede obtener en Wayland.
- **Sin apuro:** Xfce mantendrá la sesión X11 por mucho tiempo, y su sesión Wayland todavía es experimental.

## No es una idea, pero queda pendiente: más empaquetado

Ya hay un paquete .deb (`debian/`, `tools/build-deb.sh`), que se publica en un Release de GitHub al subir un tag.

- Un PPA de Launchpad, para instalarlo y actualizarlo con apt (necesita una cuenta y una clave GPG).
- Paquetes para otras distribuciones (Arch, Fedora): `meson install` ya instala todo.
- Una página de manual (`man xfspaces`), que lintian echa de menos.

## Descartadas

- **Plantillas de workspace** (un grupo de aplicaciones que se abre cuando se quiera, desde el menú). Choca con lo que ya hace xfspaces, y el resultado sería difícil de explicar: una aplicación de la plantilla puede estar asignada a otro workspace, y se iría ahí, o estar ya abierta en otro, y según la aplicación abriría otra ventana o solo mostraría la que hay. Quien lo necesite tiene `xfspaces restore NOMBRE --keep`.
- **Distribuir ventanas** (lado a lado o en cuadrícula). Acomodar ventanas es lo que hace xfzones, el proyecto hermano: los dos moverían las mismas ventanas. xfspaces se ocupa de los workspaces, no de la posición ni el tamaño de las ventanas.
- **Guardar y restaurar todos los workspaces** al cerrar e iniciar sesión. Tiene los mismos choques que las plantillas, y además con la sesión de XFCE y las aplicaciones que se abren solas al iniciar, que también abrirían las suyas.
- **Actividades, como en KDE** (conjuntos de workspaces entre los que se cambia de una vez). Dependía de la anterior, y habría que explicar qué pasa con las ventanas abiertas de la actividad que se deja.
- **Workspaces ocultos**, como el *scratchpad* de i3. Es otro concepto que aprender, y los workspaces automáticos, la renumeración y los atajos de XFCE tendrían que tratarlo aparte.
