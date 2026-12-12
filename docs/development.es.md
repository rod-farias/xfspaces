# xfspaces: desarrollo

[English](development.md) | **Español**

El código, las traducciones, las versiones y las pruebas. Para usar xfspaces, ver la [guía](guide.es.md).

## Código

- [bin/xfspaces](../bin/xfspaces): el programa. Ejecuta el paquete `xfspaces`, desde `~/.local/lib/xfspaces` una vez instalado o desde esta carpeta.
- [xfspaces/](../xfspaces/): el paquete (Python), un módulo por tema:
  - `paths.py` (dónde está cada archivo), `settings.py` (los archivos de configuración), `describe.py` (el estado en palabras), `i18n.py`;
  - un módulo por característica que no es solo del daemon: `wallpaper.py`, `icons.py`, `renumber.py` (quitar y reordenar workspaces), `saved.py`, `shortcuts.py`, `system.py` (lo que cambian las acciones de los workspaces: no molestar, teclado, audio, reproductores);
  - `x11.py` (libwnck y libX11), `xfconf.py`, `process.py` (el proceso del daemon);
  - [daemon/](../xfspaces/daemon/): una clase por característica, que conecta sus propias señales; [commands/](../xfspaces/commands/): la línea de comandos; [preferences/](../xfspaces/preferences/): el diálogo de Propiedades, un módulo por pestaña; `menu.py`: el menú de xfspaces; `tray.py`: el ícono en la bandeja de estado.
- [panel-plugin/](../panel-plugin/): el plugin del panel (C). `xfspaces-plugin.h` tiene lo que comparten los archivos; cada `.c` empieza diciendo qué hace, y [meson.build](../meson.build) los enumera.
- [icons/](../icons/): el ícono de xfspaces, a color y simbólico (el del panel), y el simbólico de pausa (bandeja de estado).
- [data/](../data/): el lanzador de *Configuración de xfspaces* y la entrada de Autoarranque del paquete.
- [debian/](../debian/): el paquete .deb. [meson.build](../meson.build) instala todo (también el programa, con la opción `program`, que install.sh apaga); `tools/build-deb.sh` lo arma.

## Traducciones

La interfaz (el menú, el diálogo de Propiedades, el plugin del panel y los mensajes de la línea de comandos) está escrita en inglés y se traduce con gettext. Las traducciones están en [po/](../po/) (`es.po`: español); el instalador y la compilación del plugin las compilan en `~/.local/share/locale`, y xfspaces usa la del idioma de tu escritorio (`LANG`, `LANGUAGE`).

- **Actualizar el catálogo** después de cambiar textos en el código: `po/update-pot.sh`. Regenera `po/xfspaces.pot` desde el programa (Python) y el plugin (C) y lo combina con cada `.po`.
- **Agregar un idioma:** `msginit -i po/xfspaces.pot -o po/IDIOMA.po -l IDIOMA`, tradúcelo y agrega `IDIOMA` a `po/LINGUAS`.
- **Probar otro idioma:** por ejemplo, `LANGUAGE=en xfspaces status`.

## Versiones

La versión está en [VERSION](../VERSION) y los cambios en [CHANGELOG.md](../CHANGELOG.md), bajo *Unreleased* hasta la versión siguiente. Para publicar una, `tools/bump-version.sh 0.2` la cambia en todos lados (el archivo, el programa, el catálogo de traducciones) pasa los cambios de *Unreleased* a la versión nueva y agrega la versión a `debian/changelog`; después, el commit y el tag (`git tag -a v0.2`). Al subir el tag (`git push origin v0.2`), GitHub arma el .deb y lo publica en un [Release](https://github.com/rod-farias/xfspaces/releases), con el resumen breve al comienzo de esa versión en el CHANGELOG, el comando de instalación y un enlace al CHANGELOG ([release.yml](../.github/workflows/release.yml)). Escribe ese resumen (una o dos frases, antes del primer `###`) antes de crear el tag.

## Pruebas

En [tests/](../tests/):

- `test-wallpaper.sh`: los modos de fondos sobre un canal de xfconf de prueba (no toca tu fondo).
- `test-assign.py`: el workspace de cada aplicación y las siempre visibles, con un daemon aislado y ventanas propias (también que una ventana traída de vuelta al workspace activo se devuelve, y una que su aplicación mueve a otro workspace, que el menú de una ventana no cambia la lista, y la migración de `sticky.json`). Tu daemon se pausa durante la prueba y vuelve a iniciarse al final.
- `test-icons.py`: los íconos por workspace sobre un escritorio falso, con la clase directamente y con el daemon completo (no toca tu escritorio).
- `menu-test.py`: el menú de xfspaces con teclado y mouse simulados: cerrarlo, y la casilla de cada característica (con una configuración aislada).
- `test-tray.py`: el ícono en la bandeja de estado, con configuración y daemon aislados, por D-Bus como lo ve la bandeja (ícono, menú, clics, rearmar el menú sin avisos de GTK, desactivarlo). Durante la prueba aparece un segundo ícono de xfspaces en la bandeja.
- `test-tray-restart.py`: el ícono de la bandeja cuando la bandeja se va y vuelve (como al reiniciar el panel) y cuando arranca antes que ella, en un D-Bus propio con una bandeja falsa: no aparece un ícono antiguo (XEmbed) y el ícono se vuelve a anotar. Tu bandeja no se toca.
- `test-launch.py`: abrir donde se lanzó, con un daemon aislado y ventanas propias, también lanzadas desde un `.desktop` como desde un menú, y una ventana que su aplicación mueve a otro workspace justo después de abrirla (vuelve; con la opción activada y desactivada). **Cambia de workspace** durante unos segundos y al final vuelve al de antes. Tu daemon se pausa durante la prueba y vuelve a iniciarse al final.
- `test-back.py`: `xfspaces back`, con un daemon aislado. **Cambia de workspace** un momento y al final vuelve al de antes.
- `test-actions.py`: las acciones de los workspaces, con un daemon aislado que no toca nada tuyo: no molestar va a un canal xfconf de prueba, la distribución a un `setxkbmap` falso, la salida de audio a un `pactl` y un `wpctl` falsos, y la música a un reproductor falso (tus reproductores no se pausan). También comprueba que, sin esos programas, sus acciones no se aplican. **Cambia de workspace** unas veces y al final vuelve al de antes.
- `test-go.py`: `xfspaces go`, `move` y `urgent` con un daemon aislado y ventanas propias, y quedarse con los atajos en un canal xfconf de prueba (tus atajos no se tocan). **Cambia de workspace** unos segundos y al final vuelve al de antes.
- `test-remove.py`: quitar un workspace del medio. Agrega tres workspaces al final con ventanas de prueba, fondos en un canal xfconf de prueba, carpetas de íconos falsas y configuración aislada, y quita el del medio; el cambio se corta a propósito a la mitad y lo retoma el daemon aislado. Tus workspaces no se tocan; tu daemon se pausa durante la prueba y se vuelve a iniciar al final. También quita y deshace (`xfspaces remove --undo`) desde varios lugares, y comprueba que todo vuelva a como estaba.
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

Las pruebas de [tests/unit/](../tests/unit/) no necesitan escritorio: comprueban los planes de renumeración, la configuración, las reglas de las aplicaciones, quedarse con los atajos, que los comandos no fallen sin pantalla, y que ninguna función tape la función de traducción `_()` con un parámetro del mismo nombre, todo en carpetas temporales.

```sh
python3 -m unittest discover -s tests/unit
po/update-pot.sh --check     # cada texto del programa está traducido
```

En GitHub, la [integración continua](../.github/workflows/ci.yml) las ejecuta en cada push, junto con el lint (pyflakes, pycodestyle, isort), la compilación del plugin del panel con las advertencias como errores, la revisión de las traducciones y el armado del paquete .deb.
