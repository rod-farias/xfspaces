# Ideas pendientes

Ideas para xfspaces que todavía no se empiezan. Ninguna está decidida: aquí queda qué serían, qué parte ya existe y qué habría que resolver. Están ordenadas de la más cercana a lo que ya hay a la más grande.

## Plantillas de workspace

Un workspace "de trabajo" o "de música" que se abre con sus aplicaciones de siempre.

- **Ya existe:** `xfspaces restore NOMBRE --keep` abre las aplicaciones guardadas sin olvidarlas, así que ya funciona como plantilla. En *Propiedades → Workspaces → Workspaces guardados* se hace lo mismo con *Conservarlo* marcado, y ahí se les cambia el nombre.
- **Faltaría:**
  - marcar un guardado como plantilla, para que se conserve siempre al restaurarlo y no dependa de la casilla;
  - mostrarlo en el menú como plantilla, por ejemplo *Abrir TRABAJO*, separado de los workspaces guardados para cerrar;
  - opcionalmente, abrir una plantilla al iniciar sesión.

## Guardar y restaurar todos los workspaces

Al cerrar sesión se guarda lo que había en cada workspace, y al volver a entrar se reabre cada aplicación en su lugar.

- **Ya existe:** guardar y restaurar un workspace (`xfspaces save` / `restore`, en `saved.json`; desde el menú de xfspaces, el del panel y *Propiedades → Workspaces*), que reconoce las aplicaciones por su `.desktop` o por su comando.
- **Faltaría:**
  - guardar todos a la vez, y cuándo hacerlo: al cerrar sesión, o cada cierto tiempo por si la sesión se corta;
  - restaurar cada uno en su número de workspace y no en uno vacío;
  - no chocar con la sesión de XFCE, que también puede reabrir aplicaciones, ni con las aplicaciones que se abren solas al iniciar.

## Workspaces ocultos

Un lugar donde dejar ventanas sin verlas, como el *scratchpad* de i3.

- Un atajo manda la ventana activa ahí, y otro la trae de vuelta al workspace actual (o la muestra y la oculta, como una terminal desplegable).
- **Por decidir:**
  - si es un workspace real al final, que no aparece en el selector ni con los atajos de "ir al siguiente";
  - o si las ventanas solo se minimizan y quedan marcadas.
  - Un workspace real se lleva mejor con xfwm4, pero los workspaces automáticos y la renumeración tendrían que ignorarlo.

## Distribuir ventanas (mosaico simple)

Ordenar las ventanas de un workspace lado a lado o en cuadrícula, con un atajo o como acción del workspace.

- No es un gestor en mosaico completo: se acomodan una vez cuando lo pides (o al entrar al workspace, como acción), y después se mueven a mano como siempre.
- Con libwnck alcanza para mover y redimensionar. Hay que tener en cuenta los paneles (el área de trabajo) y las ventanas que no se pueden redimensionar.

## Mejoras pequeñas, sin nada nuevo que configurar

Funcionan solas o no se notan hasta que hacen falta. Ninguna agrega opciones a Propiedades.

- **Cambiar de workspace al arrastrar un archivo.** Con un archivo tomado (desde Thunar, por ejemplo), detenerse sobre un workspace del selector cambia a él, para soltarlo en una ventana de ahí. Hoy el selector solo recibe ventanas y workspaces arrastrados. Es la que más se notaría a diario.
- **Clic del medio en el ícono de una ventana para cerrarla**, como en las pestañas del navegador (vista de íconos). Un clic sin querer podría cerrar algo, aunque la aplicación aún pregunta si hay cambios sin guardar.
- **Deshacer al quitar un workspace.** Una notificación con *Deshacer*, durante unos segundos, le devuelve su nombre, fondo, íconos, aplicaciones y acciones. Hay que guardar todo lo que cambia al renumerar.
- **Respaldo de la configuración:** `xfspaces export` e `import`, en un solo archivo, para cambiar de equipo o reinstalar.
- **Autocompletar con Tab** en bash: los comandos y los nombres de los workspaces, aplicaciones y guardados.

## Actividades, como en KDE (la más grande)

Conjuntos de workspaces, cada uno con sus nombres, fondos, íconos del escritorio, aplicaciones y acciones, entre los que se cambia de una vez. Por ejemplo, "Trabajo", con CORREO, CÓDIGO y REUNIONES, y "Casa", con MÚSICA y JUEGOS.

- **Ya existe casi todo lo que se guarda por workspace:** fondos, íconos, aplicaciones asignadas, acciones y nombres. Cambiar de actividad sería cambiar ese conjunto completo.
- **Faltaría:**
  - qué pasa con las ventanas abiertas de la actividad que se deja: ocultarlas, cerrarlas guardándolas, o moverlas a workspaces ocultos;
  - mostrar la actividad actual en el selector y en el menú.
- Depende en parte de las ideas anteriores, sobre todo de guardar todos los workspaces y de los workspaces ocultos.

## Preparación para Wayland: libxfce4windowing en vez de libwnck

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
