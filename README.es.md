# xfspaces

[![CI](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml/badge.svg)](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml)

[English](README.md) | **Español**

Mejoras de workspaces para XFCE, sin modificar XFCE: un pequeño daemon que agrega lo que le falta al escritorio.

- **Workspace de cada aplicación.** Una aplicación se abre siempre en su workspace, aunque la lances desde otro y te cambies mientras carga, o se inicie sola al iniciar sesión. O siempre visible, en todos los workspaces: en XFCE, la opción *"Siempre en el espacio de trabajo visible"* del menú de una ventana se pierde al cerrarla; con xfspaces, cada ventana nueva de esa aplicación se abre ya marcada.
- **Abrir donde se lanzó.** Si lanzas una aplicación y te cambias de workspace mientras carga, su ventana se abre en el workspace donde la lanzaste, no en el que estás viendo.
- **Fondos por workspace.** Los servicios de fondos de pantalla (Variety, WallpaperDownloader, wallutils, tus propios scripts) ponen la misma imagen en todos los workspaces. xfspaces decide dónde se aplica cada fondo nuevo: en algunos workspaces, por turnos, o solo en el que estás viendo.
- **Atajos de workspaces.** Encuentra los atajos de teclado de XFCE relacionados con los workspaces (ir a uno, mover la ventana, agregar o quitar workspaces…) y los muestra en sus menús y en Propiedades.
- **Volver al workspace anterior.** `xfspaces back`, en un atajo de teclado, te lleva al workspace en que estabas antes; si lo vuelves a apretar, de vuelta a donde estabas.
- **Íconos por workspace.** XFCE muestra los mismos archivos en el escritorio de todos los workspaces. Con xfspaces, cada workspace tiene los suyos: lo que dejas en el escritorio de CASA no aparece en TRABAJO.
- **Workspaces automáticos.** Un "+" al final del selector crea un workspace nuevo, y los vacíos del final se quitan cuando sales de ellos. Tus primeros workspaces (CASA, TRABAJO…) quedan fijos. No hay un workspace vacío esperando al final, así que los atajos de XFCE nunca se detienen en uno.
- **Acciones de los workspaces.** Al quedarte en un workspace: no molestar, una distribución del teclado, una salida de audio, pausar la música, o tus propios comandos al entrar y al salir. Todo salvo los comandos vuelve a como estaba al salir.
- **Ir y mover, como en i3.** El atajo del workspace en que estás te devuelve al anterior; mover una ventana a otro workspace te lleva con ella; `xfspaces urgent` te lleva a la ventana que pide atención. Opcional: xfspaces se queda con los atajos del mismo XFCE, con las mismas teclas.
- **El nombre del workspace en pantalla.** Al cambiar, el nombre del workspace al que llegas, un momento en el centro de la pantalla.
- **Pantalla completa en su propio workspace.** Como en macOS: una ventana que pasa a pantalla completa se va a un workspace vacío, y vuelve al salir de pantalla completa.
- **Quitar un workspace del medio.** XFCE solo puede quitar el último. xfspaces quita cualquiera: sus ventanas y sus íconos del escritorio pasan al anterior, y los que siguen suben un lugar con todo lo suyo (nombres, fondos, íconos, aplicaciones asignadas, acciones). También **agrega uno en el medio**, después del actual, y los que siguen bajan un lugar con lo suyo.
- **Una lista de tus workspaces** en *Propiedades → Workspaces*, como la de XFCE pero mejor: les cambias el nombre, agregas, quitas y reordenas cualquiera (con botones o arrastrando), ves qué tiene cada uno, y funciona junto con los workspaces automáticos.
- **Reordenar workspaces arrastrándolos** en el selector, con todo lo suyo. XFCE no puede hacerlo.
- **Guardar un workspace para después.** Como *Guardar escritorio para más tarde* de ChromeOS: se anotan sus aplicaciones y se cierran sus ventanas; después se vuelven a abrir en un workspace vacío.
- **La ventana activa de cada workspace.** Al volver a un workspace, la ventana que usabas ahí recupera el foco, aunque mientras tanto hayas activado en otro una ventana siempre visible (que si no quedaría encima, tapándola).

Cada característica se activa por separado. El workspace de cada aplicación, abrir donde se lanzó, la ventana activa de cada workspace y las acciones de los workspaces vienen activados (las acciones no hacen nada hasta que eliges alguna); los fondos y los íconos por workspace, y los workspaces automáticos, desactivados.

La interfaz está escrita en inglés y traducida con gettext; sigue el idioma de tu escritorio (ver [Traducciones](#traducciones)).

La versión la muestra `xfspaces --version`, y los cambios de cada versión están en [CHANGELOG.md](CHANGELOG.md) (en inglés).

## Requisitos

- XFCE en una sesión **X11** (no funciona en Wayland)
- Python 3 con PyGObject y libwnck 3: paquetes `python3-gi` y `gir1.2-wnck-3.0`
- Para las traducciones: `gettext` (`msgfmt`)
- Opcional, para el ícono en la bandeja de estado: `gir1.2-ayatanaappindicator3-0.1`
- Opcional, para compilar el plugin del panel: `meson`, `ninja-build` y los paquetes `-dev` de xfce4-panel, libxfce4ui, xfconf, libwnck y GTK 3

```sh
sudo apt install python3-gi gir1.2-wnck-3.0 gettext
# ícono en la bandeja de estado:
sudo apt install gir1.2-ayatanaappindicator3-0.1
# plugin del panel:
sudo apt install build-essential meson ninja-build \
    libxfce4panel-2.0-dev libxfce4ui-2-dev libxfconf-0-dev libwnck-3-dev libgtk-3-dev
```

## Instalación

Hay dos formas: el **paquete .deb** (Ubuntu 24.04 o posterior, Debian 13 o posterior, y las distribuciones basadas en ellos), que instala xfspaces para todos los usuarios del equipo, o **install.sh** desde esta carpeta, que lo instala solo para ti, en `~/.local`. Usa solo una de las dos.

### El paquete .deb

Descarga `xfspaces_VERSIÓN_amd64.deb` de la página de [Releases](https://github.com/rod-farias/xfspaces/releases) e instálalo:

```sh
sudo apt install ./xfspaces_*_amd64.deb
```

Instala el programa (`/usr/bin/xfspaces`, con sus módulos en `/usr/lib/xfspaces/`), el plugin del panel, los íconos, las traducciones, *Configuración de xfspaces* en el menú de aplicaciones y la entrada de Autoarranque para todos los usuarios (`/etc/xdg/autostart/xfspaces.desktop`; cada uno puede desactivarla en *Propiedades → xfspaces* o en *Autoarranque de aplicaciones*). Trae las dependencias que necesita, y recomienda la del ícono en la bandeja de estado.

Después de instalarlo:

- inicia xfspaces con `xfspaces start`, o cierra la sesión y vuelve a entrar;
- para usar el selector, reinicia el panel (`xfce4-panel -r`) y agrégalo en *Panel → Añadir nuevos elementos… → xfspaces*; después puedes quitar el *Selector de áreas de trabajo* de XFCE.

Una versión nueva se instala igual, sobre la anterior. **Si antes usabas install.sh**, ejecuta `./install.sh --remove` después de instalar el paquete: solo quita la copia de `~/.local`, deja el plugin en el panel y tu configuración, e inicia el xfspaces del paquete.

Para armar el paquete tú mismo: `tools/build-deb.sh` lo deja en `dist/` (necesita `dpkg-dev`, `debhelper` y los paquetes para compilar el plugin del panel; `dpkg-checkbuilddeps` dice cuáles faltan).

### Desde esta carpeta (install.sh)

```sh
./install.sh            # instala y arranca el daemon
./install.sh --panel    # lo mismo, y además agrega el plugin al panel
```

Se detiene si está instalado el paquete .deb. El instalador:

- copia el programa a `~/.local/bin/xfspaces` y sus módulos a `~/.local/lib/xfspaces/`;
- instala las traducciones en `~/.local/share/locale` y el ícono de xfspaces en `~/.local/share/icons`;
- agrega *Configuración de xfspaces* (Propiedades) al menú de aplicaciones y al *Gestor de configuración* de XFCE: `~/.local/share/applications/xfspaces-preferences.desktop`;
- crea la entrada de Autoarranque `~/.config/autostart/xfspaces.desktop`, respetándola si la habías desactivado;
- inicia el daemon en la sesión actual;
- si están los paquetes para compilarlo, compila el plugin del panel y lo instala en `~/.local` (si faltan, dice cuáles y sigue con lo demás);
- con `--panel`, agrega el plugin al panel en lugar del selector de workspaces de XFCE: en su mismo lugar y con su misma configuración (si no hay selector, lo pone al principio del primer panel). Para hacerlo cierra el panel un momento y lo vuelve a abrir, y antes guarda un respaldo de su configuración en `~/.config/xfspaces/panel-backup-*.txt`.

Se puede ejecutar de nuevo sin problema: actualiza el programa y no duplica el plugin. Si tenías el ícono de *Generic Monitor* de una versión anterior (`xfspaces genmon`, que ya no existe), lo quita del panel: el plugin lo reemplaza.

**Si tenías instalado `sticky-windows`** (el nombre anterior del proyecto), el instalador lo migra solo: conserva tu lista de aplicaciones fijas (pasan a *Aplicaciones* como siempre visibles), y mueve los respaldos del panel; su ícono del panel se quita, como el de Generic Monitor.

## Uso

### El menú de xfspaces

Se abre con un clic en el ícono de xfspaces, en el plugin del panel o en la bandeja de estado. Es corto, con lo que más se usa arriba:

- **Pausar xfspaces** (o **Reanudar xfspaces**).
- Los comandos del workspace actual: **Ir a un workspace vacío**, **Agregar un workspace después de este** y **Quitar este workspace…** (solo en un workspace automático: ver [Quitar un workspace del medio](#quitar-un-workspace-del-medio)); después, **Guardar este workspace y cerrar sus ventanas…** y **Restaurar**, con los guardados en un submenú (ver [Guardar un workspace para después](#guardar-un-workspace-para-después)).
- Una casilla por característica, para activarla o desactivarla: **Workspace de cada aplicación**, **Workspaces automáticos**, **Íconos por workspace**, **Fondos por workspace** y **Acciones por workspace**.
- **Atajos de workspaces** y **Propiedades…**

Todo lo que se cambia rige al instante, sin reiniciar nada. Al pasar el mouse sobre el ícono del plugin se ve el estado de cada característica y el workspace de cada aplicación.

Las opciones de cada característica (el modo de los fondos, la lista de aplicaciones, los íconos comunes…), y las del selector, están en **Propiedades**: al final del menú de xfspaces (*Propiedades…*), con clic derecho en el plugin → *Propiedades*, en el menú de aplicaciones y el *Gestor de configuración* de XFCE (*Configuración de xfspaces*), o con `xfspaces preferences`. No hace falta el plugin del panel: sin él, falta solo la pestaña *Selector*.

### El plugin del panel

Un selector de workspaces como el *Selector de áreas de trabajo* de XFCE: un clic cambia de workspace y la rueda del mouse los recorre. Agrégalo con `./install.sh --panel` o en *Panel → Añadir nuevos elementos… → xfspaces*. Al agregarlo copia la configuración del selector de XFCE que ya tengas, así que se ve igual desde el principio.

A su izquierda, el ícono de xfspaces (cuatro workspaces, el activo relleno) muestra el estado: del color del texto del panel si está activo, atenuado si está en pausa. Se puede ocultar en *Propiedades → Selector*, salvo si también ocultas el selector: entonces el ícono es todo el plugin.

### El ícono en la bandeja de estado

El ícono de xfspaces también puede ir en la bandeja de estado del panel (el *Complemento de bandeja de estado*, donde están los íconos de la red y el volumen), con o sin el plugin del panel. Actívalo en *Propiedades → xfspaces → Mostrar el ícono en la bandeja de estado* o con `xfspaces tray on`. Un clic abre el menú de xfspaces y el clic del medio pausa o reanuda xfspaces; el ícono muestra cuál (el workspace activo relleno, o los cuatro vacíos en pausa). Es un pequeño proceso aparte (`xfspaces tray`) con su propia entrada de Autoarranque, así que también parte con la sesión. Necesita el paquete `gir1.2-ayatanaappindicator3-0.1`.

Los dos íconos son independientes: *Mostrar el ícono junto al selector* (el del plugin) y *Mostrar el ícono en la bandeja de estado*.

El menú del plugin (clic derecho en el plugin; en la vista de íconos, fuera de los íconos) tiene, si haces clic derecho en un workspace, **Agregar un workspace después de «NOMBRE»**, **Quitar «NOMBRE»…** (solo en un workspace automático; ver [Quitar un workspace del medio](#quitar-un-workspace-del-medio)) y **Guardar «NOMBRE» y cerrar sus ventanas…** (ver [Guardar un workspace para después](#guardar-un-workspace-para-después)); también están en el menú de cada ícono. Tiene además **Propiedades**, **Atajos de workspaces** (ver abajo) y **Configuración de los workspaces…**, que abre *Propiedades → Workspaces* para agregar, quitar, renombrar u ordenar los workspaces.

#### Vistas

Se elige en *Propiedades → Selector → Apariencia*:

| Vista | Qué muestra | Opciones propias |
|---|---|---|
| **Botones** | Un botón con el nombre de cada workspace | Ancho fijo o automático; en un panel vertical, texto horizontal o girado |
| **Miniaturas** | Cada workspace en miniatura, con sus ventanas; arrastrar una ventana a otra miniatura la mueve de workspace | El nombre del workspace dentro de la miniatura; su fondo de pantalla |
| **Íconos** | Un ícono por aplicación en cada workspace, en el orden en que se abrieron; la aplicación activa se resalta | Ver abajo |
| **Botón único** | Solo el workspace activo | Al hacer clic: pasar al siguiente o mostrar la lista de workspaces |

En un panel en modo escritorio (*deskbar*, un panel vertical ancho), los workspaces van uno debajo del otro, como en un panel vertical, a todo el ancho y con el texto horizontal; el ícono de xfspaces va arriba, de su tamaño habitual. En un panel vertical ancho tampoco pasa de 32 px.

En la vista de **íconos**:

- El tamaño se ajusta a la cantidad de aplicaciones y a las filas de íconos que caben. En un panel horizontal se pueden poner **todos en una sola fila**: cada workspace se ensancha según sus aplicaciones y el nombre va a la izquierda.
- Para que el selector no cambie de tamaño (y mueva lo demás del panel) cada vez que se abre o se cierra una aplicación, *Reservar espacio para íconos* guarda lugar para esa cantidad de íconos en cada workspace; solo crece cuando un workspace tiene más.
- Los íconos de las ventanas **siempre visibles** y los de las **minimizadas** se muestran de fábrica y se pueden ocultar (si no se ocultan, las minimizadas se ven atenuadas). Las siempre visibles van al final de cada workspace, tras una línea tenue, con una esquina marcada abajo a la izquierda (en íconos de 16 píxeles o más); al pasar el mouse sobre una, lo dice. Si no caben todos, el último lugar muestra "+N".
- **Clic derecho en un ícono** abre el menú de su ventana (minimizar, mover a otro workspace, cerrar…) y, al final, *Abrir siempre en este workspace*, *Siempre visible (en todos los workspaces)*, *Atajos de workspaces*, *Configuración de los workspaces…* y *Propiedades*. Se puede desactivar.
- **Arrastrar un ícono** a otro workspace mueve su ventana. Se puede desactivar.
- Viene con 6 píxeles de separación entre los workspaces.

#### Opciones comunes

- **Mostrar el nombre del workspace** (miniaturas e íconos) y **el número** (con el nombre, solo, o en los botones).
- **Posición del texto** (miniaturas e íconos): *En línea* (encima de la miniatura, o a la izquierda de los íconos), *Arriba*, *Abajo* o *Automático*: arriba si cabe en el alto del panel, en línea en un panel delgado; en un panel vertical, arriba.
- **Filas** de workspaces (columnas en un panel vertical). Si no caben —cada una necesita 24 píxeles en miniaturas e íconos y 20 en botones—, se usan las que caben y el diálogo lo avisa.
- **Separación entre workspaces:** un relleno a sus lados, propio de los botones y de la vista de íconos. Las miniaturas no llevan: miden en proporción a la pantalla.
- **Separadores:** líneas tenues entre los workspaces y en los bordes del plugin.
- **Rueda del mouse** para cambiar de workspace, y si después del último se vuelve al primero.
- **Marcar los workspaces con ventanas que piden atención** (activado de fábrica): cuando una ventana de otro workspace pide atención (un mensaje nuevo, una descarga terminada, un diálogo que quiere el foco), su workspace muestra un puntito del color de advertencia del tema, en la esquina de arriba a la derecha. En la vista de íconos el punto va sobre el ícono de esa aplicación; con el botón único, sobre el botón (y junto al workspace en su lista). Desaparece al ir a ese workspace o cuando la ventana deja de pedirla. Las ventanas siempre visibles no cuentan.
- **Estilo** (pestaña aparte): el del sistema o uno personalizado para el selector (botones, miniaturas e íconos), con fondo (con transparencia), fondo con el mouse encima (elegido, o calculado para que el texto se siga leyendo), letra y color de la letra distintos para el workspace activo y los demás.

#### Nombres que no caben

Si un nombre no cabe (en un panel vertical, con ancho fijo, en una miniatura), se achica la letra, igual en todos los workspaces. Si aún no cabe, se acorta con "…"; y si así no se lee (menos de tres letras) o no se distinguen —como «Área de trabajo 1», «Área de trabajo 2»—, se muestra el número. El nombre completo aparece al pasar el mouse. Con nombres largos o que terminan en número, el diálogo lo advierte bajo *Mostrar el nombre del workspace*: se leen mejor nombres cortos y distintos desde el comienzo, como CASA o TRABAJO.

#### Propiedades

| Pestaña | Qué tiene |
|---|---|
| **Selector** | El selector (solo con el plugin del panel): mostrarlo, la vista y sus opciones, el ícono de xfspaces a su lado, y abajo, sus colores y su letra |
| **Workspaces** | La lista de tus workspaces, los workspaces automáticos (y el nombre de los nuevos), el nombre en pantalla, la pantalla completa en su propio workspace, recordar la ventana activa de cada workspace y los workspaces guardados (ver abajo) |
| **Aplicaciones** | El workspace de cada aplicación y abrir donde se lanzó (ver abajo) |
| **Escritorio** | Los íconos del escritorio por workspace y, abajo, los fondos por workspace |
| **Acciones** | Lo que pasa al quedarte en cada workspace (ver abajo) |
| **Atajos** | Los atajos de teclado de los workspaces, y pasárselos a xfspaces (ver abajo) |
| **xfspaces** | xfspaces activo o en pausa, iniciarlo con la sesión, y el ícono de xfspaces en la bandeja de estado; al pie, la versión, el sitio del proyecto y sobre qué funciona |

### Workspace de cada aplicación

| Quieres…                          | Haz esto                                                                  |
|-----------------------------------|---------------------------------------------------------------------------|
| Que una app se abra en un workspace | En la vista de íconos, clic derecho en su ícono → *Abrir siempre en este workspace*; o *Propiedades → Aplicaciones → Agregar*; o `xfspaces assign <app> <workspace>` |
| Que una app se abra siempre visible (en todos los workspaces) | En la vista de íconos, clic derecho en su ícono → *Siempre visible (en todos los workspaces)* (también fija esa ventana); o en *Propiedades → Aplicaciones*, *Siempre visible* en vez de un workspace; o `xfspaces assign <app> siempre` |
| Cambiarle el workspace | *Propiedades → Aplicaciones*, o el mismo clic derecho en el otro workspace |
| Que vuelva a abrirse donde la lances | Desmarca esa opción, *Propiedades → Aplicaciones → Olvidar*, o `xfspaces assign forget <app>` |
| Solo algunas ventanas de una aplicación, por su título (una app web, un documento) | *Propiedades → Aplicaciones*: la aplicación y *Con el título*; o `xfspaces assign <app> <workspace> --title <texto>` (se olvida con `xfspaces assign forget <app> --title <texto>`) |

- **Siempre visible:** todas las ventanas nuevas de la aplicación se abren fijas.
- **Un workspace:** solo se lleva la primera ventana de la aplicación; las siguientes quedan donde las abras (una segunda ventana de Firefox en otro workspace, por ejemplo). Se puede cambiar en *Propiedades → Aplicaciones → Solo la primera ventana de cada aplicación*: desmarcada, todas las ventanas nuevas de esas aplicaciones van a su workspace, también las que abras a propósito en otro. El diálogo pide confirmarlo y deja una advertencia.
- **El menú de la ventana no cuenta:** marcar o desmarcar *"Siempre en el espacio de trabajo visible"* en el menú de una ventana vale solo para esa ventana. Lo que se recuerda es la lista de *Aplicaciones*.
- **Al iniciar sesión:** si una aplicación se abrió antes que el daemon, igual se lleva a su workspace si su proceso arrancó hace menos de un minuto. Así, reiniciar el daemon no mueve las ventanas que ya tenías.
- **Por título:** una regla con título vale para las ventanas de la aplicación cuyo título contiene ese texto (da igual si en mayúsculas o minúsculas), y va antes que la regla de toda la aplicación. El título suele cambiar después de abrirse la ventana (un navegador lo pone al cargar la página), así que se sigue mirando durante 15 segundos: si en ese rato pasa a cumplirla, la ventana va al workspace de esa regla. La aplicación también se puede dar por la instancia de su clase: las apps web de Chromium tienen una propia (`crx_…`).
- El workspace que estás viendo no cambia.

### Abrir donde se lanzó

Se activa o desactiva en *Propiedades → Aplicaciones* o con `xfspaces launch on|off`.

- Funciona también con una ventana nueva de una aplicación que ya estaba abierta (por ejemplo, Thunar desde el menú), si la lanzas desde el panel, un menú o un lanzador.
- Solo actúa si la ventana aparece hasta un minuto después de lanzar la aplicación.
- Solo con su primera ventana: si después abres otra (por ejemplo, Ctrl+N en Firefox) en el workspace donde estás, se queda ahí.
- Las aplicaciones que tienen su propio workspace van a ese.

### Atajos de workspaces

xfspaces lee los atajos de teclado de XFCE (canal `xfce4-keyboard-shortcuts`) y muestra los relacionados con los workspaces: los del gestor de ventanas (ir a un workspace, al de arriba o al de la izquierda…, mover la ventana, agregar o quitar workspaces, siempre en el workspace visible) y los comandos que usan workspaces (`wmctrl`, `xdotool`, `xfspaces`). Los workspaces se muestran con su nombre; los atajos de workspaces que no existen se cuentan, pero no se listan.

Están en:

- el submenú *Atajos de workspaces* del menú de xfspaces, del menú del plugin y del menú de cada ícono (vista de íconos), con la tecla a la derecha; un clic en uno abre la configuración donde se cambia;
- la pestaña *Atajos* de Propiedades, con botones a los atajos del gestor de ventanas y a los de aplicaciones. Ahí, en *Comandos de xfspaces*, los atajos de `back`, `urgent`, `new` y `new --move` se ponen sin ir a la configuración de XFCE: *Cambiar…* espera la nueva combinación de teclas (avisa si ya la usa otro atajo) y el botón de la papelera lo quita;
- `xfspaces shortcuts`.

Los demás se cambian en el mismo XFCE: *Configuración → Gestor de ventanas → Teclado*, o *Configuración → Teclado → Atajos de aplicaciones* para los comandos. De una forma u otra es la misma configuración de XFCE: lo que pone xfspaces aparece también ahí.

### Volver al workspace anterior

`xfspaces back` va al workspace en que estabas antes del actual, esté donde esté: si lo vuelves a usar, regresa. Está pensado para un atajo de teclado. Lo más simple: *Propiedades → Atajos → Comandos de xfspaces → Cambiar…*, o `xfspaces back --bind`, que usa la primera tecla libre de Super+Tab, Super+Retroceso, Super+Escape, Ctrl+Super+Tab y Alt+Super+Tab (XFCE usa Super+Tab de fábrica para cambiar entre las ventanas de una aplicación); una tecla está ocupada si la usa cualquier atajo del gestor de ventanas o de aplicaciones, personalizado o de fábrica. A mano: en *Configuración → Teclado → Atajos de aplicaciones → Añadir*, el comando `xfspaces back` y una tecla. Después el atajo aparece como *Volver al workspace anterior* entre los atajos de workspaces.

Si el atajo no hace nada, probablemente `~/.local/bin` no está en el `PATH` de tu sesión: escribe la ruta completa, `/home/tú/.local/bin/xfspaces back` (XFCE no expande `~` en los atajos).

El workspace anterior lo anota el daemon: no funciona mientras xfspaces está en pausa, y recién iniciado no hay ninguno hasta que cambies una vez.

### Ir, mover y atención, como en i3

Tres comandos para atajos de teclado:

| Comando | Qué hace |
|---------|----------|
| `xfspaces go WS` | Va a un workspace (por nombre o número, o `next`, `prev`). **Si ya estás en él, vuelve al anterior** (`workspace_auto_back_and_forth` de i3): una sola tecla va y vuelve. |
| `xfspaces move WS --follow` | Lleva la ventana activa a un workspace **y va con ella**. Sin `--follow`, te quedas, como en XFCE. |
| `xfspaces urgent` | Va a la ventana que pide atención (la marcada con un punto en el selector); si son varias, la de más arriba. |

Para usar los dos primeros con las teclas que ya tienes, **xfspaces puede quedarse con los atajos de XFCE**: en *Propiedades → Atajos*, *El atajo del workspace en que estás te devuelve al anterior* convierte cada atajo "ir al workspace N" del gestor de ventanas en `xfspaces go N`, y *Mover la ventana con su atajo te lleva con ella* convierte "mover la ventana al workspace N" (y al siguiente o al anterior) en `xfspaces move N --follow`. Las mismas teclas; al desactivarlos vuelven al gestor de ventanas como estaban. Si tienes los atajos del gestor de ventanas para agregar un workspace junto al actual o quitar el actual, un tercer interruptor, *Agregar un workspace junto al actual o quitar el actual deja en orden lo de cada workspace*, los convierte en `xfspaces insert` y `xfspaces remove` (con los del gestor de ventanas, los fondos, íconos del escritorio, aplicaciones y acciones de los workspaces siguientes quedan en su lugar antiguo). También `xfspaces shortcuts go on|off`, `xfspaces shortcuts move on|off` y `xfspaces shortcuts manage on|off`. "Ir al workspace de la izquierda" y similares quedan en el gestor de ventanas.

Para `urgent`, *Propiedades → Atajos → Comandos de xfspaces → Cambiar…*, o `xfspaces urgent --bind` (la primera tecla libre de Super+U, Ctrl+Super+U y Alt+Super+U).

### Fondos por workspace

Actívalos o desactívalos en el menú de xfspaces (*Fondos por workspace*), y elige un modo en *Propiedades → Escritorio* o con `xfspaces wallpaper`. Al volver a activarlos desde el menú, conservan el modo que tenían.

| Modo | Qué pasa con cada fondo nuevo de un servicio externo | Comando |
|---|---|---|
| **Desactivado** | Se aplica en todos los workspaces, como siempre | `xfspaces wallpaper off` |
| **Por workspace** | Se aplica en todos, salvo en los workspaces *fijos*, que conservan su fondo | `xfspaces wallpaper per-workspace CASA` |
| **Intercalado** | Se aplica en un solo workspace, por turnos: el 1º cambio en uno, el 2º en el siguiente… | `xfspaces wallpaper interleave` (todos) o `… interleave CASA TRABAJO` |
| **Solo el workspace visible** | Se aplica solo en el workspace que estás viendo | `xfspaces wallpaper visible` |

Los workspaces se indican por nombre (como aparecen en el panel) o por número, contando desde 1.

En todos los modos se respetan los cambios que haces tú: si cambias el fondo de un workspace en *Configuración → Escritorio*, o si usas la rotación automática de xfdesktop en un workspace, xfspaces no los toca. Así puedes, por ejemplo, dejar que Variety rote en TRABAJO y que CASA rote su propia carpeta de fotos.

Detalles:

- Al activar los fondos por workspace, xfspaces desmarca *"Aplicar a todos los espacios de trabajo"* en *Configuración → Escritorio*; sin eso, XFCE muestra un solo fondo en todos.
- En modo intercalado, cada workspace cambia con menos frecuencia: con 2 workspaces y Variety cada 10 minutos, cada uno cambia cada 20.
- En modo intercalado, el botón *"Siguiente"* de Variety puede cambiar el fondo de un workspace que no estás viendo. El modo *solo el workspace visible* no tiene ese efecto.
- Muchos servicios (Variety entre ellos) borran la imagen anterior al poner una nueva. xfspaces guarda una copia de cada fondo en uso en `~/.local/share/xfspaces/wallpapers/`, para que ningún workspace quede en blanco. No borres esa carpeta mientras uses la característica.

### Íconos por workspace

Actívalos en el menú de xfspaces (*Íconos por workspace*), en *Propiedades → Escritorio* o con `xfspaces icons on`. Los íconos que ya están en el escritorio quedan en el workspace en que estás al activarlos; los demás workspaces empiezan vacíos.

Desde entonces, cada workspace tiene su propio escritorio: lo que guardes, crees o arrastres al escritorio queda en el workspace en que estás.

| Quieres…                                   | Haz esto                                                          |
|--------------------------------------------|-------------------------------------------------------------------|
| Un ícono en todos los workspaces           | *Propiedades → Escritorio → Íconos de escritorio comunes a todos los workspaces*, o `xfspaces icons share NOMBRE` |
| Que vuelva a ser solo del workspace actual | Desmárcalo en esa misma lista, o `xfspaces icons unshare NOMBRE`  |
| Ver cuántos íconos guarda cada workspace   | `xfspaces icons`                                                  |
| Volver a tener todo junto                  | Desmarca *Íconos por workspace* en el menú de xfspaces, o `xfspaces icons off`: todos los íconos vuelven al escritorio |

Detalles:

- Para que se vean los íconos, en *Configuración → Escritorio → Íconos* el tipo de ícono debe ser *"Archivos e iniciadores"*.
- **Los archivos no se copian ni se borran: se mueven.** Los íconos de los otros workspaces quedan en `~/.local/share/xfspaces/desktops/1`, `…/2`, etc. (uno por workspace, numerados como en el panel). Si buscas un archivo que no ves, está ahí.
- **Un archivo abierto no se mueve.** Si tienes abierto un documento del escritorio (o hay una descarga en curso hacia él) y cambias de workspace, se queda a la vista en todos hasta que lo cierres; en el siguiente cambio vuelve a su workspace.
- Si dos workspaces tienen un archivo con el mismo nombre y uno de ellos está abierto, el otro aparece como `nombre (2)`. Nunca se pisa un archivo.
- La posición de cada ícono se conserva.
- Los archivos ocultos (los que empiezan con punto) no se mueven.
- Si eliminas un workspace, sus íconos pasan al escritorio del workspace en que estás.
- Si pausas xfspaces, el escritorio se queda con los íconos del workspace en que estabas, y los nuevos se suman a ese workspace.

### Workspaces automáticos

Actívalos en el menú de xfspaces (*Workspaces automáticos*), en *Propiedades → Workspaces* o con `xfspaces auto on`. Los workspaces que tienes en ese momento quedan como **fijos** (nunca se agregan ni se quitan).

Desde entonces, el selector muestra un **"+"** después del último workspace. No es un workspace: no hay uno vacío esperando al final, así que los atajos "workspace siguiente / anterior" del mismo XFCE, la rueda del mouse y cualquier otra herramienta nunca se detienen en uno vacío.

- **Un clic en el "+"** crea un workspace al final y te lleva a él. **Arrastrar una ventana hasta él** (vistas de miniaturas e íconos) crea uno y lleva la ventana, sin llevarte a ti.
- **Cuando los workspaces del final quedan vacíos** y no estás en ellos, se quitan después de 3 segundos. Nunca se quita el que estás viendo: uno nuevo se queda mientras estás en él, y se va cuando lo dejas vacío.

| Quieres…                                   | Haz esto                                                    |
|--------------------------------------------|-------------------------------------------------------------|
| Cambiar cuántos son fijos                  | En la lista de *Propiedades → Workspaces*, *Hacer fijo* o *Hacer automático*; o `xfspaces auto fixed N` |
| Cambiar cómo se llaman (de fábrica, AUTO 4) | *Propiedades → Workspaces → Nombre de los automáticos*, o `xfspaces auto prefix TEXTO`: con `NUEVO_`, NUEVO_4; sin texto, solo el número |
| Ir a un workspace nuevo                    | Clic en el "+", menú de xfspaces → *Ir a un workspace vacío*, o `xfspaces new` |
| Llevar la ventana activa a un workspace nuevo | `xfspaces new --move` (para un atajo de teclado)         |
| Dejar de usarlos                           | Desmarca *Workspaces automáticos* en el menú de xfspaces, o `xfspaces auto off`: los workspaces que haya se quedan |

Detalles:

- **Un workspace cuenta como usado** mientras tiene ventanas (también minimizadas; no las siempre visibles), íconos propios en el escritorio (con los íconos por workspace activados) o una aplicación lanzada desde él que todavía está cargando.
- **Solo se quitan los vacíos del final.** Uno que queda vacío en medio se mantiene hasta que los que siguen también estén vacíos. Así ningún workspace cambia de número, y su fondo, sus íconos y sus aplicaciones asignadas quedan donde estaban.
- **Los workspaces nuevos se llaman "AUTO" y su número** ("AUTO 4", "AUTO 5"…), no "Área de trabajo 4". El prefijo se cambia en *Propiedades → Workspaces*; vacío, se llaman solo con su número ("4"). Al cambiar el prefijo, los que se llamaban así pasan al nuevo; los que renombraste a mano conservan su nombre. Si quitas, agregas o reordenas workspaces y un automático cambia de número, su nombre también cambia (AUTO5 pasa a AUTO4). En el selector el "+" es angosto; con el botón único, va a su lado (y *+ Workspace nuevo* al final de su lista).
- **Para agregar o quitar workspaces a mano**, usa la lista de *Propiedades → Workspaces*, que trabaja junto con los automáticos. En la configuración de workspaces de XFCE, desactívalos primero: si no, xfspaces vuelve a ajustarlos en unos segundos.
- **Un workspace que se vuelve a crear conserva su fondo** de la última vez que existió, si tenía uno propio (xfdesktop lo guarda por número).
- `xfspaces new` también funciona sin workspaces automáticos: va al último workspace si está vacío, o agrega uno. Con ellos, siempre usa uno después de los fijos.

### La ventana activa de cada workspace

X tiene un solo orden de apilamiento para todos los workspaces: una ventana siempre visible que activas en un workspace queda encima también en los demás, y xfwm4 le deja el foco al volver. xfspaces recuerda la última ventana que activaste en cada workspace y, al volver, si el foco está en una siempre visible (o en ninguna), se lo devuelve a esa ventana y la trae al frente. No hace nada si:

- xfwm4 ya enfocó una ventana de ese workspace (por ejemplo, la que llevaste contigo al cambiar);
- lo último que activaste ahí fue la misma ventana siempre visible;
- esa ventana se cerró, se minimizó o pasó a otro workspace.

Viene activado; para desactivarlo, *Propiedades → Workspaces → Recordar la ventana activa de cada workspace*.

### El nombre del workspace en pantalla

Al cambiar de workspace, su nombre aparece un momento (0,7 segundos) en el centro del monitor donde está el puntero, con un punto por cada workspace y el actual destacado. No recibe clics ni el foco. Viene activado; se desactiva en *Propiedades → Workspaces → Mostrar el nombre del workspace en pantalla*.

### Pantalla completa en su propio workspace

Con *Propiedades → Workspaces → Las ventanas a pantalla completa van a su propio workspace* (desactivado de fábrica), una ventana que pasa a pantalla completa (un video, un juego, una presentación) se va a un workspace vacío al final, y tú con ella: el resto de tus ventanas se queda donde estaba. Al salir de pantalla completa vuelve a su workspace, y tú con ella si la estabas mirando. Si la cierras a pantalla completa, vuelves a su workspace.

- Si el último workspace no está vacío, se agrega uno al final; cuando la ventana vuelve, se quita (con los workspaces automáticos, se encargan ellos).
- Si la ventana estaba sola en su workspace, se queda ahí.
- Las ventanas que ya estaban a pantalla completa al arrancar el daemon (por ejemplo, después de reinstalar) no se mueven.

### Guardar un workspace para después

Se anotan las aplicaciones de un workspace y se cierran sus ventanas, después de pedir confirmación:

- el workspace actual, desde el menú de xfspaces (*Guardar este workspace y cerrar sus ventanas…*) o con `xfspaces save`;
- cualquier workspace, con clic derecho sobre él en el selector (*Guardar «NOMBRE» y cerrar sus ventanas…*), con el botón *Guardar* bajo la lista de *Propiedades → Workspaces*, o con `xfspaces save WS`.

La opción está desactivada en un workspace sin ventanas. Después, *Restaurar* en el menú de xfspaces o `xfspaces restore NOMBRE` las vuelve a abrir en un workspace vacío (con `--here`, en el actual) y te lleva a él; lo guardado se olvida (con `--keep`, se conserva).

**Workspaces guardados**, en *Propiedades → Workspaces*, los muestra, cada uno con su fecha y sus aplicaciones (al pasar el mouse se ve de qué workspace vino y el título que tenía cada ventana). Ahí cambias el nombre de uno con un clic, lo restauras (*Restaurar*, en un workspace vacío, o *Restaurar aquí*) o lo olvidas con el botón de la papelera. Con *Conservarlo* marcado, sigue en la lista después de restaurarlo: sirve para volver a abrir las mismas aplicaciones otra vez. La lista se actualiza sola si guardas o restauras desde los menús o la terminal.


- **Solo se vuelven a abrir las aplicaciones**, no lo que tenían abierto: un navegador abre una ventana nueva, salvo que restaure su sesión por su cuenta. Es lo mismo que lanzarlas de nuevo desde el menú, en el mismo workspace.
- Cada aplicación se reconoce por su `.desktop` (por la clase de la ventana, como lo hacen los paneles); una sin `.desktop` se vuelve a abrir con el mismo comando y la misma carpeta que su proceso.
- Un lanzamiento por ventana: dos ventanas de Thunar dan dos ventanas.
- Cerrar una ventana es como cerrarla tú: una aplicación con cambios sin guardar pregunta.
- `xfspaces saved` los muestra; `xfspaces saved forget NOMBRE` olvida uno. Se guardan en `~/.config/xfspaces/saved.json`. El nombre es el del workspace (o `--name NOMBRE`); `--keep-open` guarda sin cerrar.

### Tus workspaces (la lista)

*Propiedades → Workspaces → Tus workspaces* reemplaza la configuración de workspaces de XFCE (*Configuración → Espacios de trabajo*), que solo agrega o quita al final y no los ordena:

- **Cada fila** muestra el número y el nombre, que cambias con un clic, y debajo lo que tiene: ventanas, aplicaciones que abren ahí, fondo fijo, íconos del escritorio y acciones.
- **Los botones** agregan uno después del elegido, lo quitan (con confirmación), lo suben y bajan, o lo guardan para después y cierran sus ventanas (ver [Guardar un workspace para después](#guardar-un-workspace-para-después)). También puedes arrastrarlo por su asa. Cada uno se lleva lo suyo, como se explica abajo.
- **Con los workspaces automáticos,** los fijos van arriba y los automáticos debajo de una línea, sin botones: aparecen y desaparecen solos. *Hacer fijo* (en un automático) y *Hacer automático* (en el último fijo) cambian dónde va la línea.
- **La lista se actualiza sola** si cambias algo desde el selector, el menú, la terminal o la configuración de XFCE.
- *Opciones de XFCE…* abre la configuración de XFCE, para los márgenes.

### Quitar un workspace del medio

Desde la lista de *Propiedades → Workspaces*, el menú de xfspaces (*Quitar este workspace…*), con clic derecho sobre él en el selector (*Quitar «NOMBRE»…*) o con `xfspaces remove` (el actual) o `xfspaces remove WS`. Siempre pide confirmación, salvo desde la terminal. XFCE solo quita el último workspace; xfspaces quita cualquiera.

El menú de xfspaces y el selector solo quitan un workspace **automático**: en uno fijo (o con los workspaces automáticos desactivados, cuando todos son fijos) la opción está desactivada, para que un clic no quite un workspace que armaste. Esos se quitan desde la lista de *Propiedades → Workspaces* o con `xfspaces remove`.

Qué pasa al quitar uno:

- **Sus ventanas y sus íconos del escritorio** pasan al workspace anterior (al siguiente, si es el primero), y vas a él si estabas en el quitado.
- **Los workspaces que siguen suben un lugar** con todo lo que xfspaces y XFCE guardan por número: sus ventanas, nombres, fondos, íconos del escritorio, aplicaciones asignadas, acciones y fondos fijos o intercalados. Con los workspaces automáticos, si era uno fijo, queda uno fijo menos.
- **Su propio nombre, fondo y acciones se pierden.** Las aplicaciones asignadas a él abren ahora en el que recibió sus ventanas.
- **Los atajos van por número:** "ir al workspace 3" lleva después al que quede tercero.
- xfspaces se pausa un momento mientras lo hace (para que nada reaccione a los cambios a medias) y vuelve a arrancar. Si se corta a la mitad (se cierra la sesión, se apaga el computador), se termina la próxima vez que arranque xfspaces: el plan queda en `~/.local/state/xfspaces/renumber.json`.

**Agregar un workspace en el medio** funciona igual: *Agregar un workspace después de este* en el menú de xfspaces, *Agregar un workspace después de «NOMBRE»* con clic derecho sobre uno en el selector, `xfspaces insert` (después del actual) o `xfspaces insert WS`. El workspace nuevo queda vacío y se llama con su número; los que siguen bajan un lugar con todo lo suyo. Con los workspaces automáticos, si se agrega entre los fijos o justo después del último, queda uno fijo más.

### Reordenar workspaces

**Arrastra un workspace en el selector** hasta el lugar de otro: el botón (vista de botones), o la miniatura desde un lugar sin ventanas (vistas de miniaturas e íconos; arrastrar una ventana sigue moviendo la ventana). El workspace toma ese lugar y los de en medio se corren uno, cada uno con todo lo suyo: ventanas, nombre, fondo, íconos del escritorio, aplicaciones asignadas y acciones. Mientras arrastras un botón, se marca el lugar donde va a quedar; soltarlo en el "+" lo lleva al final. También `xfspaces reorder WS POSICIÓN` (POSICIÓN contando desde 1).

Como al quitar uno, xfspaces se pausa un momento mientras lo hace, retoma un cambio cortado, y los atajos como "ir al workspace 3" llevan después al que quede tercero. Con los workspaces automáticos, los fijos son siempre los primeros N: llevar uno después de ellos lo vuelve automático, y el que toma su lugar pasa a ser fijo.

### Acciones de los workspaces

En *Propiedades → Acciones*, elige un workspace y lo que pasa cuando te quedas en él:

| Acción | Al entrar | Al salir |
|--------|-----------|----------|
| **No molestar** | Las notificaciones no se muestran (quedan en el registro de notificaciones) | Vuelve a como estaba |
| **Pausar la música y los videos** | Los reproductores compatibles con MPRIS (Spotify, VLC, el navegador…) se pausan | Los que pausó xfspaces siguen, si no los tocaste |
| **Distribución del teclado** | Su código, como `us`, `es` o `us(intl)` con una variante | Vuelve a como estaba |
| **Salida de audio** | La que elijas (si está conectada: por ejemplo, unos audífonos) | Vuelve a como estaba |
| **Tus propios comandos** | El comando *Al entrar* | El comando *Al salir* |

Cada una necesita un programa; si falta, la acción aparece desactivada en Propiedades y dice qué hace falta:

| Acción | Necesita |
|--------|----------|
| No molestar | xfce4-notifyd (las notificaciones de XFCE) |
| Distribución del teclado | `setxkbmap` |
| Salida de audio | `pactl` (PulseAudio, o PipeWire con pipewire-pulse) o `wpctl` (PipeWire con WirePlumber) |
| Pausar la música, tus propios comandos | Nada más |

Detalles:

- **Con los workspaces automáticos, solo los fijos tienen acciones.** Los automáticos aparecen y desaparecen, y su número no identifica nada: Propiedades muestra solo los fijos, y las acciones guardadas de un workspace que dejó de ser fijo se conservan, pero no se aplican (`xfspaces actions` las marca como inactivas). Sin workspaces automáticos, todos pueden tener acciones.
- **Se aplican cuando te quedas**: medio segundo después de llegar. Pasar por varios workspaces seguidos (con la rueda del mouse) no dispara nada en los que pasas.
- **Lo que cambias tú se respeta.** Si, estando en el workspace, cambias a mano la distribución, la salida de audio o no molestar, xfspaces no lo deshace al salir.
- Al pasar de un workspace con no molestar (o una distribución) a otro que también la tiene, se mantiene; lo de antes vuelve al llegar a uno sin ella.
- **Al pausar xfspaces** (o desactivar las acciones) también vuelve todo a como estaba. Cómo estaba se guarda en `$XDG_RUNTIME_DIR/xfspaces-actions.json`, así que un daemon reiniciado todavía lo sabe.
- Al iniciar sesión se aplican las del workspace en que empiezas (con su comando *Al entrar*).
- **Tus propios comandos** se ejecutan con `sh`, desde tu carpeta personal, sin esperarlos. Reciben `XFSPACES_WORKSPACE` y `XFSPACES_WORKSPACE_NAME` (el workspace del comando), `XFSPACES_EVENT` (`enter` o `leave`), y `XFSPACES_FROM`, `XFSPACES_TO` con sus `_NAME` (números contando desde 1). Si uno falla, el registro de xfspaces lo dice. xfspaces no puede deshacer lo que hacen: eso va en *Al salir*. Por ejemplo, `nmcli connection up vpn-trabajo` al entrar y `nmcli connection down vpn-trabajo` al salir.
- `xfspaces actions` las muestra; `xfspaces actions on|off` las activa o desactiva.

### Activar o desactivar xfspaces

- **De forma permanente:** *Propiedades → xfspaces → Iniciar xfspaces al iniciar sesión*, `xfspaces autostart on|off`, o la casilla **"xfspaces"** de *Configuración → Sesión e inicio → Autoarranque de aplicaciones* (las tres son la misma opción). El cambio rige desde el próximo inicio de sesión. Sin ella, xfspaces empieza en pausa: el plugin del panel sigue funcionando como selector, y *Reanudar xfspaces* en el menú de xfspaces inicia lo demás.
- **Solo en esta sesión:** *Pausar xfspaces* en el menú de xfspaces, el botón *Pausar* / *Reanudar* de *Propiedades → xfspaces* (que también dice si xfspaces está activo), el clic del medio en el ícono de la bandeja, o `xfspaces stop` y `xfspaces start`. En pausa, las ventanas no se mueven a su workspace y no cambian los fondos, los íconos del escritorio, las acciones ni los workspaces automáticos; el selector sigue funcionando.
- **Una característica:** con su casilla en el menú de xfspaces, en Propiedades, o con `xfspaces assign on|off`, `xfspaces launch on|off`, `xfspaces wallpaper off`, `xfspaces icons on|off`, `xfspaces auto on|off` y `xfspaces actions on|off`. *Abrir donde se lanzó* está solo en *Propiedades → Aplicaciones* y en el comando.

### Comandos

```
xfspaces status                          estado del daemon y de cada característica
xfspaces start | stop | toggle           controla el daemon en esta sesión
xfspaces daemon                          ejecuta el daemon en primer plano (útil para depurar)
xfspaces autostart [on | off]            inicia xfspaces con la sesión o no
xfspaces menu                            abre el menú de xfspaces
xfspaces tray on | off                   muestra / oculta el ícono en la bandeja de estado del panel
xfspaces preferences                     abre las opciones en un diálogo
xfspaces back                            vuelve al workspace anterior
xfspaces back --bind                     le asigna un atajo de teclado (la primera tecla libre)
xfspaces --version                       muestra la versión

xfspaces assign on | off                 activa / desactiva el workspace de cada aplicación
xfspaces assign list                     muestra las aplicaciones y su workspace
xfspaces assign APP WS                   APP se abre siempre en WS
xfspaces assign APP siempre              APP se abre siempre visible (en todos los workspaces)
xfspaces assign forget APP               APP se abre donde se lance
xfspaces assign APP WS --title TEXTO     solo las ventanas de APP cuyo título contiene TEXTO

xfspaces launch on | off                 activa / desactiva abrir cada aplicación donde se lanzó

xfspaces wallpaper                       muestra el modo de fondos
xfspaces wallpaper off                   desactiva los fondos por workspace
xfspaces wallpaper per-workspace [WS…]   los WS indicados quedan fijos
xfspaces wallpaper interleave [WS…]      por turnos entre los WS (o todos)
xfspaces wallpaper visible               solo en el workspace visible

xfspaces icons                           estado de los íconos por workspace
xfspaces icons on | off                  activa / desactiva (off los junta todos)
xfspaces icons share NOMBRE              NOMBRE se ve en todos los workspaces
xfspaces icons unshare NOMBRE            NOMBRE vuelve a ser del workspace actual

xfspaces auto                            estado de los workspaces automáticos
xfspaces auto on | off                   activa / desactiva los workspaces automáticos
xfspaces auto fixed N                    los primeros N workspaces son fijos
xfspaces new [--move]                    va a un workspace vacío (con --move, llevando la ventana activa)

xfspaces go WS | next | prev             va a un workspace (si estás en él, vuelve al anterior)
xfspaces move WS | next | prev [--follow]  lleva la ventana activa (con --follow, vas con ella)
xfspaces urgent [--bind]                 va a la ventana que pide atención

xfspaces save [WS] [--name NOMBRE] [--keep-open]  guarda las aplicaciones de un workspace y cierra sus ventanas
xfspaces saved                           muestra los workspaces guardados
xfspaces saved forget NOMBRE             olvida uno
xfspaces restore NOMBRE [--here] [--keep]  vuelve a abrir sus aplicaciones en un workspace vacío

xfspaces remove [WS]                     quita un workspace (el actual) de cualquier lugar de la lista
xfspaces insert [WS]                     agrega un workspace vacío después de uno (el actual)
xfspaces reorder WS POSICIÓN             lleva un workspace a otro lugar (también arrastrándolo en el selector)

xfspaces actions                         muestra las acciones de cada workspace
xfspaces actions on | off                activa / desactiva las acciones de los workspaces

xfspaces shortcuts                       muestra los atajos de teclado de XFCE relacionados con los workspaces
```

## Cómo funciona

- **Workspace de cada aplicación:** el daemon usa libwnck para observar las ventanas. Cuando aparece una ventana normal de una aplicación de la lista (por su clase X11, `WM_CLASS`, guardada en `~/.config/xfspaces/assign.json`), la marca siempre visible o, si es la única de esa aplicación, la mueve a su workspace. Las ventanas fijas de versiones anteriores (`sticky.json`) pasan solas a esa lista como siempre visibles; queda un respaldo, `sticky.json.migrado`.
- **Abrir donde se lanzó:** el daemon anota en qué workspace estabas en cada momento, y escucha los avisos de inicio que mandan el panel, los menús y los lanzadores al abrir una aplicación (`_NET_STARTUP_INFO`, con su identificador, su programa, su `.desktop` y a veces su workspace). Cuando aparece una ventana, averigua cuándo y desde dónde se lanzó su aplicación, por orden: por su identificador de inicio (`_NET_STARTUP_ID`), si llegó su aviso o trae la hora del lanzamiento; por un aviso reciente de su misma aplicación (su clase de ventana, la de su `.desktop` o su programa), aunque la ventana no traiga identificador; o por la hora en que arrancó su proceso (`_NET_WM_PID`). Si en ese momento estabas en otro workspace, o el aviso pedía otro, la lleva ahí.
- **Volver al workspace anterior:** el daemon anota el último workspace distinto del actual en `$XDG_RUNTIME_DIR/xfspaces-previous.json`; `xfspaces back` lo lee y cambia a ese con libwnck.
- **Quitar un workspace (renumerar):** un mapa da a cada número de workspace viejo su número nuevo (el quitado comparte el del que lo recibe). xfspaces calcula primero el resultado final de todo lo que se guarda por número y lo guarda como un plan, y después lo aplica paso a paso (los fondos en `xfce4-desktop`, las ventanas, la cantidad, los nombres en `xfwm4`, las carpetas de íconos y sus propios archivos), guardando su avance; cada paso deja el resultado final y se puede repetir, así que un cambio cortado se retoma. Las carpetas de íconos pasan primero a nombres temporales y después a su lugar, para que no se mezclen. Reordenar usa el mismo módulo, con un mapa en que no se quita ninguno; el plugin del panel ejecuta `xfspaces reorder` al soltar un workspace.
- **Nombre en pantalla:** una ventana emergente de GTK (sin foco, con una forma de entrada vacía para que los clics pasen de largo), con transparencia si hay compositor.
- **Pantalla completa:** el daemon observa el estado de cada ventana (`_NET_WM_STATE_FULLSCREEN`, con libwnck); 300 ms después de que pasa a pantalla completa (algunas aplicaciones pasan por ella al abrir), la mueve con `_NET_WM_DESKTOP` y anota de dónde venía.
- **Ir, mover, atención:** comandos breves con libwnck. Quedarse con los atajos reescribe `xfce4-keyboard-shortcuts`: quita `/xfwm4/custom/<teclas>` y crea `/commands/custom/<teclas>`, y al revés.
- **Guardar para después:** `saved.json` guarda, por ventana, el id de su `.desktop` (por `StartupWMClass` o su nombre) o la línea de comandos y la carpeta de su proceso (`/proc`). Al restaurar, las que tienen `.desktop` se lanzan con un aviso de inicio para el workspace de destino, así que "abrir donde se lanzó" también se aplica; las demás se abren en el workspace en que estás (el de destino).
- **Acciones de los workspaces:** medio segundo después de un cambio de workspace (si sigue siendo el activo), el daemon ejecuta el comando *Al salir* del anterior, pone no molestar (`/do-not-disturb` en el canal xfconf `xfce4-notifyd`), la distribución (`setxkbmap`), la salida de audio (`pactl set-default-sink`, o `wpctl set-default` con el ID del nodo, buscado por su `node.name`) y pausa o reanuda los reproductores (MPRIS por D-Bus), y ejecuta el comando *Al entrar*. Antes de cambiar algo anota cómo estaba, y al restaurar solo lo hace si sigue como lo dejó xfspaces.
- **Ventana activa de cada workspace:** el daemon anota, por workspace, la última ventana activa (`_NET_ACTIVE_WINDOW`, con libwnck). 60 ms después de un cambio de workspace, si la ventana activa es siempre visible o no hay ninguna, activa la anotada con la hora del servidor X, lo que la enfoca y la sube.
- **Avisos de atención:** el plugin del panel le pregunta a libwnck qué ventanas piden atención (`_NET_WM_STATE_DEMANDS_ATTENTION` o la marca de urgencia de `WM_HINTS`) y se vuelve a dibujar cuando eso cambia.
- **Workspaces automáticos:** el daemon observa las ventanas con libwnck y, cuando algo cambia, calcula cuántos workspaces debería haber (los fijos, o hasta el último usado o el que estás viendo) y cambia la cantidad con libwnck (`_NET_NUMBER_OF_DESKTOPS`), que xfwm4 obedece. Agrega al instante y quita con un retardo. Mientras están activos, escribe cuántos son fijos en `$XDG_RUNTIME_DIR/xfspaces-auto`, que el plugin del panel lee para mostrar el "+". El "+" no es un workspace: el plugin crea uno al usarlo (`_NET_NUMBER_OF_DESKTOPS`) y, cuando xfwm4 ya lo tiene, va a él o lleva la ventana arrastrada.
- **Fondos:** el daemon escucha los cambios de xfconf (canal `xfce4-desktop`). Un cambio que toca un solo workspace es deliberado y se respeta. Un cambio que toca varios workspaces a la vez viene de un servicio externo: se aplica donde corresponde según el modo y se deshace en el resto, en milisegundos, antes de que XFCE alcance a dibujarlo.
- **Íconos:** al cambiar de workspace, el daemon mueve los archivos del escritorio a la carpeta del workspace que dejas y trae los del que entras. Es un cambio de nombre dentro del mismo disco: no copia nada, tarda unos 40 ms y xfdesktop dibuja los íconos nuevos junto con el fondo nuevo, sin parpadeo. Antes de cada paso guarda en disco por dónde va, para terminar un cambio interrumpido (por ejemplo, si se apaga el equipo) la próxima vez que arranque.

No modifica xfwm4, xfdesktop ni ningún archivo del sistema. La configuración está en `~/.config/xfspaces/` (`features.json`, `assign.json`, `wallpaper.json`, `icons.json`, `auto.json`, `actions.json`, `saved.json`).

## Limitaciones

- **El workspace y "siempre visible" se eligen por aplicación, o por título de ventana.** Si Firefox está como siempre visible, todas sus ventanas nuevas se abren fijas, salvo las que cumplen una regla con título.
- **Las aplicaciones se reconocen por su clase X11**, y las ventanas que la comparten (por ejemplo, varias apps web de un mismo navegador) se distinguen por su título. Un título que cambia más de 15 segundos después de abrirse la ventana no se ve.
- **Abrir donde se lanzó necesita saber cuándo se lanzó la aplicación.** Si una aplicación que ya estaba abierta abre una ventana nueva sin identificador de inicio y no la lanzaste desde el panel, un menú o un lanzador (por ejemplo, desde una terminal), no se sabe y la ventana queda donde se abra. En Flatpak, el proceso que informa la ventana no es el real.
- **Solo ventanas normales.** Los diálogos, el panel y el escritorio no se tocan.
- **Un servicio que cambie el fondo de un solo workspace** se toma como un cambio deliberado y se respeta siempre.
- **Los íconos se reparten moviendo archivos reales.** Un programa que guarde una ruta a un archivo del escritorio (por ejemplo, "documentos recientes") no lo encontrará mientras estés en otro workspace.
- **La carpeta `~/.local/share/xfspaces/desktops` debe estar en el mismo disco que el escritorio**; si no, xfspaces no activa los íconos por workspace.
- **Los workspaces automáticos solo se agregan y se quitan al final.** A diferencia de GNOME, un workspace vacío en medio no se quita mientras haya workspaces usados después.
- **Solo X11.** En una sesión Wayland no funciona.

## Código

- [bin/xfspaces](bin/xfspaces): el programa. Ejecuta el paquete `xfspaces`, desde `~/.local/lib/xfspaces` una vez instalado o desde esta carpeta.
- [xfspaces/](xfspaces/): el paquete (Python), un módulo por tema:
  - `paths.py` (dónde está cada archivo), `settings.py` (los archivos de configuración), `describe.py` (el estado en palabras), `i18n.py`;
  - un módulo por característica que no es solo del daemon: `wallpaper.py`, `icons.py`, `renumber.py` (quitar y reordenar workspaces), `saved.py`, `shortcuts.py`, `system.py` (lo que cambian las acciones de los workspaces: no molestar, teclado, audio, reproductores);
  - `x11.py` (libwnck y libX11), `xfconf.py`, `process.py` (el proceso del daemon);
  - [daemon/](xfspaces/daemon/): una clase por característica, que conecta sus propias señales; [commands/](xfspaces/commands/): la línea de comandos; [preferences/](xfspaces/preferences/): el diálogo de Propiedades, un módulo por pestaña; `menu.py`: el menú de xfspaces; `tray.py`: el ícono en la bandeja de estado.
- [panel-plugin/](panel-plugin/): el plugin del panel (C). `xfspaces-plugin.h` tiene lo que comparten los archivos; cada `.c` empieza diciendo qué hace, y [meson.build](meson.build) los enumera.
- [icons/](icons/): el ícono de xfspaces, a color y simbólico (el del panel), y el simbólico de pausa (bandeja de estado).
- [data/](data/): el lanzador de *Configuración de xfspaces* y la entrada de Autoarranque del paquete.
- [debian/](debian/): el paquete .deb. [meson.build](meson.build) instala todo (también el programa, con la opción `program`, que install.sh apaga); `tools/build-deb.sh` lo arma.

## Traducciones

La interfaz (el menú, el diálogo de Propiedades, el plugin del panel y los mensajes de la línea de comandos) está escrita en inglés y se traduce con gettext. Las traducciones están en [po/](po/) (`es.po`: español); el instalador y la compilación del plugin las compilan en `~/.local/share/locale`, y xfspaces usa la del idioma de tu escritorio (`LANG`, `LANGUAGE`).

- **Actualizar el catálogo** después de cambiar textos en el código: `po/update-pot.sh`. Regenera `po/xfspaces.pot` desde el programa (Python) y el plugin (C) y lo combina con cada `.po`.
- **Agregar un idioma:** `msginit -i po/xfspaces.pot -o po/IDIOMA.po -l IDIOMA`, tradúcelo y agrega `IDIOMA` a `po/LINGUAS`.
- **Probar otro idioma:** por ejemplo, `LANGUAGE=en xfspaces status`.

## Versiones

La versión está en [VERSION](VERSION) y los cambios en [CHANGELOG.md](CHANGELOG.md), bajo *Unreleased* hasta la versión siguiente. Para publicar una, `tools/bump-version.sh 0.2` la cambia en todos lados (el archivo, el programa, el catálogo de traducciones) pasa los cambios de *Unreleased* a la versión nueva y agrega la versión a `debian/changelog`; después, el commit y el tag (`git tag -a v0.2`). Al subir el tag (`git push origin v0.2`), GitHub arma el .deb y lo publica en un [Release](https://github.com/rod-farias/xfspaces/releases), con las notas de esa versión del CHANGELOG ([release.yml](.github/workflows/release.yml)).

## Pruebas

En [tests/](tests/):

- `test-wallpaper.sh`: los modos de fondos sobre un canal de xfconf de prueba (no toca tu fondo).
- `test-assign.py`: el workspace de cada aplicación y las siempre visibles, con un daemon aislado y ventanas propias (también que el menú de una ventana no cambia la lista, y la migración de `sticky.json`).
- `test-icons.py`: los íconos por workspace sobre un escritorio falso, con la clase directamente y con el daemon completo (no toca tu escritorio).
- `menu-test.py`: el menú de xfspaces con teclado y mouse simulados: cerrarlo, y la casilla de cada característica (con una configuración aislada).
- `test-tray.py`: el ícono en la bandeja de estado, con configuración y daemon aislados, por D-Bus como lo ve la bandeja (ícono, menú, clics, desactivarlo). Durante la prueba aparece un segundo ícono de xfspaces en la bandeja.
- `test-tray-restart.py`: el ícono de la bandeja cuando la bandeja se va y vuelve (como al reiniciar el panel) y cuando arranca antes que ella, en un D-Bus propio con una bandeja falsa: no aparece un ícono antiguo (XEmbed) y el ícono se vuelve a anotar. Tu bandeja no se toca.
- `test-launch.py`: abrir donde se lanzó, con un daemon aislado y ventanas propias, también lanzadas desde un `.desktop` como desde un menú. **Cambia de workspace** durante unos segundos y al final vuelve al de antes.
- `test-back.py`: `xfspaces back`, con un daemon aislado. **Cambia de workspace** un momento y al final vuelve al de antes.
- `test-actions.py`: las acciones de los workspaces, con un daemon aislado que no toca nada tuyo: no molestar va a un canal xfconf de prueba, la distribución a un `setxkbmap` falso, la salida de audio a un `pactl` y un `wpctl` falsos, y la música a un reproductor falso (tus reproductores no se pausan). También comprueba que, sin esos programas, sus acciones no se aplican. **Cambia de workspace** unas veces y al final vuelve al de antes.
- `test-go.py`: `xfspaces go`, `move` y `urgent` con un daemon aislado y ventanas propias, y quedarse con los atajos en un canal xfconf de prueba (tus atajos no se tocan). **Cambia de workspace** unos segundos y al final vuelve al de antes.
- `test-remove.py`: quitar un workspace del medio. Agrega tres workspaces al final con ventanas de prueba, fondos en un canal xfconf de prueba, carpetas de íconos falsas y configuración aislada, y quita el del medio; el cambio se corta a propósito a la mitad y lo retoma el daemon aislado. Tus workspaces no se tocan; tu daemon se pausa durante la prueba y se vuelve a iniciar al final.
- `test-insert.py`: agregar un workspace en el medio, igual que `test-remove.py` (tres workspaces agregados al final, uno nuevo insertado después del primero de ellos, cortado a la mitad y retomado). Tus workspaces no se tocan.
- `test-reorder.py`: reordenar workspaces, igual que `test-remove.py` (tres workspaces agregados al final, el último llevado al lugar del primero). Tus workspaces no se tocan.
- `test-workspace-list.py`: la lista de *Propiedades → Workspaces*, en el escritorio real (tres workspaces agregados al final): cambiar un nombre, subir, agregar, quitar y reordenar desde la lista, y, con los workspaces automáticos, la línea entre fijos y automáticos y *Hacer fijo* / *Hacer automático*. Tus workspaces no se tocan.
- `test-shortcuts.py`: poner, cambiar y quitar los atajos de los comandos de xfspaces, desde el código y desde Propiedades (con eventos de teclado sintéticos de GTK), en un canal xfconf de prueba (tus atajos no se tocan).
- `test-fullscreen.py`: la pantalla completa en su propio workspace, con un daemon aislado y ventanas propias. **Agrega y quita un workspace al final.** Tu daemon se pausa durante la prueba y se vuelve a iniciar al final, que deja la cantidad de workspaces, sus nombres y el activo como estaban.
- `test-save.py`: guardar y restaurar un workspace, con ventanas propias (un `.desktop` de prueba en un `XDG_DATA_HOME` propio, y una que se reconoce por su comando). Trabaja en el último workspace si está vacío, o en uno nuevo al final que después quita. Tu daemon se pausa durante la prueba y se vuelve a iniciar al final.
- `test-focus.py`: la ventana activa de cada workspace, con un daemon aislado y dos ventanas de prueba (una normal y una siempre visible). **Cambia de workspace** unas veces y al final vuelve al de antes. Tu daemon se pausa durante la prueba (también recuerda la ventana activa) y se vuelve a iniciar al final.
- `test-auto.py`: los workspaces automáticos, con un daemon aislado y ventanas propias. **Agrega y quita workspaces al final** durante medio minuto. Tu daemon se pausa durante la prueba y se vuelve a iniciar al final, que deja la cantidad de workspaces, sus nombres y el activo como estaban.
- `test-attention.py`: los avisos de atención en tu panel real: una ventana de prueba en el workspace siguiente pide atención, y se captura cada panel antes, con el aviso y después. No cambia de workspace.
- `visual-test.sh`: graba la pantalla mientras Variety cambia el fondo y busca destellos. **Cambia tu fondo real** durante la prueba y al final le pide a Variety que vuelva a poner la imagen original.
- `visual-icons.sh`: graba la pantalla mientras cambia de workspace con íconos de prueba y mide cuánto tardan en cambiar. Tus archivos del escritorio no se mueven, pero **cambia de workspace y oculta tus ventanas** durante unos segundos.

Las pruebas de [tests/unit/](tests/unit/) no necesitan escritorio: comprueban los planes de renumeración, la configuración, las reglas de las aplicaciones, quedarse con los atajos, que los comandos no fallen sin pantalla, y que ninguna función tape la función de traducción `_()` con un parámetro del mismo nombre, todo en carpetas temporales.

```sh
python3 -m unittest discover -s tests/unit
po/update-pot.sh --check     # cada texto del programa está traducido
```

En GitHub, la [integración continua](.github/workflows/ci.yml) las ejecuta en cada push, junto con el lint (pyflakes, pycodestyle, isort), la compilación del plugin del panel con las advertencias como errores, la revisión de las traducciones y el armado del paquete .deb.

## Desinstalación

**El paquete .deb:** primero, si usas los íconos por workspace, júntalos en el escritorio con `xfspaces icons off` (el paquete se quita para todos los usuarios, y no lo hace por ti); después

```sh
sudo apt remove xfspaces
```

**install.sh:**

```sh
./install.sh --remove
```

Primero devuelve al escritorio los íconos de todos los workspaces. Luego quita el programa, las traducciones, la entrada de Autoarranque, el ícono y el plugin del panel. Se conservan la configuración (`~/.config/xfspaces/`) y las copias de fondos (`~/.local/share/xfspaces/`): si algún workspace usa una de esas copias, borrarlas lo dejaría en blanco.

## Solución de problemas

- **El daemon no parece funcionar:** revisa `xfspaces status`. Para ver qué hace, detenlo y ejecútalo en primer plano con `xfspaces stop && xfspaces daemon`: muestra cada ventana que lleva a su workspace o deja siempre visible, y cada fondo que acepta o deshace. Cuando arranca desde el Autoarranque, sus mensajes van a `~/.xsession-errors`.
- **Un workspace quedó con el fondo en blanco:** la imagen se borró y no había copia (por ejemplo, si borraste `~/.local/share/xfspaces/`). Elige otro fondo para ese workspace en *Configuración → Escritorio* o pide la siguiente imagen a tu servicio.
- **Falta un archivo del escritorio:** probablemente es de otro workspace. Búscalo en `~/.local/share/xfspaces/desktops/` o ejecuta `xfspaces icons off` para juntar todos los íconos en el escritorio.
- **El panel desapareció después de instalar:** ejecuta `xfce4-panel &` en una terminal normal. Para volver a la configuración anterior, usa el respaldo `~/.config/xfspaces/panel-backup-*.txt` o simplemente `./install.sh --remove`.
- **El instalador dice que el panel no se cerró:** probablemente el panel tiene abierto un diálogo (por ejemplo, "No se puede cargar el complemento"). Responde el diálogo y vuelve a ejecutar el instalador.
- **Instalar desde la terminal de VS Code (snap):** el instalador ya ejecuta los comandos del panel con el entorno de la sesión XFCE. Aun así, si algo falla, conviene ejecutar `./install.sh` desde una terminal normal de XFCE.
