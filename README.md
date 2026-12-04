# xfspaces

Mejoras de workspaces para XFCE, sin modificar XFCE: un pequeño daemon que agrega lo que le falta al escritorio.

Por ahora incluye:

- **Ventanas fijas recordadas.** En XFCE, el menú de cada ventana tiene la opción *"Siempre en el espacio de trabajo visible"*, pero se pierde al cerrar la ventana. Con xfspaces, basta marcarla una vez: desde entonces, cada ventana nueva de esa aplicación se abre ya marcada.

En desarrollo (ver [prototypes/](prototypes/)):

- **Fondo de pantalla por workspace** compatible con servicios como Variety: cada fondo nuevo puede ir a algunos workspaces, intercalarse entre ellos o aplicarse solo al workspace visible.

## Requisitos

- XFCE en una sesión **X11** (no funciona en Wayland)
- Python 3 con PyGObject y libwnck 3: paquetes `python3-gi` y `gir1.2-wnck-3.0`
- Opcional, para el ícono del panel: `xfce4-genmon-plugin`

```sh
sudo apt install python3-gi gir1.2-wnck-3.0 xfce4-genmon-plugin
```

## Instalación

Desde esta carpeta:

```sh
./install.sh            # instala y arranca el daemon
./install.sh --panel    # lo mismo, y además agrega el ícono al panel
```

El instalador:

- copia el programa a `~/.local/bin/xfspaces`;
- crea la entrada de Autoarranque `~/.config/autostart/xfspaces.desktop`, respetándola si la habías desactivado;
- inicia el daemon en la sesión actual;
- con `--panel`, agrega un *Generic Monitor* junto a la bandeja del sistema. Para hacerlo cierra el panel un momento y lo vuelve a abrir, y antes guarda un respaldo de su configuración en `~/.config/xfspaces/panel-backup-*.txt`.

Se puede ejecutar de nuevo sin problema: actualiza el programa y no duplica el ícono.

**Si tenías instalado `sticky-windows`** (el nombre anterior del proyecto), el instalador lo migra solo: conserva tu lista de aplicaciones recordadas, mueve los respaldos del panel y cambia el ícono del panel al comando nuevo.

## Uso

### Ventanas fijas recordadas

| Quieres…                    | Haz esto                                                                  |
|-----------------------------|---------------------------------------------------------------------------|
| Que una app se recuerde     | Menú de la ventana → marca *Siempre en el espacio de trabajo visible*      |
| Que una app se olvide       | Desmarca esa misma opción, o ejecuta `xfspaces sticky forget <app>`        |
| Ver qué apps se recuerdan   | `xfspaces sticky list`, o pasa el mouse sobre el ícono del panel          |

Las ventanas nuevas de una aplicación recordada se abren ya marcadas. Las ventanas que ya estaban abiertas no cambian.

### Activar o desactivar xfspaces

- **De forma permanente:** *Configuración → Sesión e inicio → Autoarranque de aplicaciones*, casilla **"xfspaces"**. El cambio rige desde el próximo inicio de sesión.
- **Solo en esta sesión:** haz clic en el ícono del panel, o usa `xfspaces stop` y `xfspaces start`.

### Ícono del panel

| Ícono          | Significado                                  |
|----------------|----------------------------------------------|
| Pin blanco     | Activo                                       |
| Pin atenuado   | En pausa                                     |
| Clic           | Pausa o reanuda                              |
| Mouse encima   | Muestra el estado y las apps recordadas      |

El ícono se actualiza al instante al hacer clic. Si cambias el estado desde la terminal, puede tardar hasta 5 segundos en reflejarlo.

### Comandos

```
xfspaces start                 inicia el daemon en esta sesión
xfspaces stop                  detiene el daemon en esta sesión
xfspaces toggle                pausa o reanuda (es lo que hace el clic del panel)
xfspaces status                indica si el daemon está corriendo
xfspaces daemon                ejecuta el daemon en primer plano (útil para depurar)
xfspaces sticky list           muestra las aplicaciones recordadas
xfspaces sticky forget APP     olvida una aplicación (por clase o nombre, sin distinguir mayúsculas)
```

## Cómo funciona

Un daemon en Python usa libwnck para observar las ventanas:

1. Cuando marcas o desmarcas "siempre visible" en una ventana normal, guarda o borra su clase X11 (`WM_CLASS`) en `~/.config/xfspaces/sticky.json`.
2. Cuando se abre una ventana normal cuya clase está en esa lista, la marca automáticamente.

No modifica xfwm4 ni ningún archivo del sistema.

## Limitaciones

- **Se recuerda por aplicación, no por ventana.** Si marcas una ventana de Firefox, todas las ventanas nuevas de Firefox se abrirán fijas.
- **Solo ventanas normales.** Los diálogos, el panel y el escritorio no se tocan.
- **Solo X11.** En una sesión Wayland no funciona.

## Desinstalación

```sh
./install.sh --remove
```

Quita el programa, la entrada de Autoarranque y el ícono del panel. La configuración se conserva en `~/.config/xfspaces/`; bórrala a mano si no la quieres.

## Solución de problemas

- **El daemon no parece funcionar:** revisa `xfspaces status`. Para ver qué hace, detenlo y ejecútalo en primer plano con `xfspaces stop && xfspaces daemon`: muestra cada aplicación que recuerda u olvida. Cuando arranca desde el Autoarranque, sus mensajes van a `~/.xsession-errors`.
- **El panel desapareció después de instalar:** ejecuta `xfce4-panel &` en una terminal normal. Para volver a la configuración anterior, usa el respaldo `~/.config/xfspaces/panel-backup-*.txt` o simplemente `./install.sh --remove`.
- **El instalador dice que el panel no se cerró:** probablemente el panel tiene abierto un diálogo (por ejemplo, "No se puede cargar el complemento"). Responde el diálogo y vuelve a ejecutar el instalador.
- **Instalar desde la terminal de VS Code (snap):** el instalador ya ejecuta los comandos del panel con el entorno de la sesión XFCE. Aun así, si algo falla, conviene ejecutar `./install.sh` desde una terminal normal de XFCE.
