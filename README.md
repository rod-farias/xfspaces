# sticky-windows

Hace que XFCE **recuerde** qué aplicaciones se muestran en todos los espacios de trabajo.

En XFCE, el menú de cada ventana tiene la opción *"Siempre en el espacio de trabajo visible"*, pero se pierde al cerrar la ventana. Con sticky-windows, basta marcarla una vez: desde entonces, cada ventana nueva de esa aplicación se abre ya marcada.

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

- copia el programa a `~/.local/bin/sticky-windows`;
- crea la entrada de Autoarranque `~/.config/autostart/sticky-windows.desktop`;
- inicia el daemon en la sesión actual;
- con `--panel`, agrega un *Generic Monitor* junto a la bandeja del sistema y reinicia el panel. Antes guarda un respaldo de la configuración del panel en `~/.config/sticky-windows/panel-backup-*.txt`.

Se puede ejecutar de nuevo sin problema: actualiza el programa y no duplica el ícono.

## Uso

### Recordar u olvidar una aplicación

| Quieres…                    | Haz esto                                                                  |
|-----------------------------|---------------------------------------------------------------------------|
| Que una app se recuerde     | Menú de la ventana → marca *Siempre en el espacio de trabajo visible*      |
| Que una app se olvide       | Desmarca esa misma opción, o ejecuta `sticky-windows forget <app>`         |
| Ver qué apps se recuerdan   | `sticky-windows list`, o pasa el mouse sobre el ícono del panel           |

Las ventanas nuevas de una aplicación recordada se abren ya marcadas. Las ventanas que ya estaban abiertas no cambian.

### Activar o desactivar la característica

- **De forma permanente:** *Configuración → Sesión e inicio → Autoarranque de aplicaciones*, casilla **"Ventanas fijas recordadas"**. El cambio rige desde el próximo inicio de sesión.
- **Solo en esta sesión:** haz clic en el ícono del panel, o usa `sticky-windows stop` y `sticky-windows start`.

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
sticky-windows list            muestra las aplicaciones recordadas
sticky-windows forget APP      olvida una aplicación (por clase o nombre, sin distinguir mayúsculas)
sticky-windows start           inicia el daemon en esta sesión
sticky-windows stop            detiene el daemon en esta sesión
sticky-windows toggle          pausa o reanuda (es lo que hace el clic del panel)
sticky-windows status          indica si el daemon está corriendo
sticky-windows daemon          ejecuta el daemon en primer plano (útil para depurar)
```

## Cómo funciona

Un pequeño daemon en Python usa libwnck para observar las ventanas:

1. Cuando marcas o desmarcas "siempre visible" en una ventana normal, guarda o borra su clase X11 (`WM_CLASS`) en `~/.config/sticky-windows/apps.json`.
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

Quita el programa, la entrada de Autoarranque y el ícono del panel. La lista de aplicaciones recordadas se conserva en `~/.config/sticky-windows/apps.json`; bórrala a mano si no la quieres.

## Solución de problemas

- **El daemon no parece funcionar:** revisa `sticky-windows status`. Para ver qué hace, detenlo y ejecútalo en primer plano con `sticky-windows stop && sticky-windows daemon`: muestra cada aplicación que recuerda u olvida. Cuando arranca desde el Autoarranque, sus mensajes van a `~/.xsession-errors`.
- **El panel desapareció después de instalar:** ejecuta `xfce4-panel &` en una terminal normal. Para recuperar la configuración anterior, usa el respaldo `~/.config/sticky-windows/panel-backup-*.txt` o simplemente `./install.sh --remove`.
- **Instalar desde la terminal de VS Code (snap):** el instalador ya ejecuta los comandos del panel con el entorno de la sesión XFCE. Aun así, si algo falla, conviene ejecutar `./install.sh` desde una terminal normal de XFCE.
