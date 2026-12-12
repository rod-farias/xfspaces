# xfspaces

[![CI](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml/badge.svg)](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml)

[English](README.md) | **Español**

Mejoras de workspaces para XFCE, sin modificar XFCE: un pequeño daemon, un plugin para el panel y un diálogo de Propiedades que agregan lo que le falta al escritorio.

![El selector de xfspaces en el panel, con su menú abierto](docs/images/xfspaces-windows-icons-menu.png)

## Características

- 🧭 **Un selector de workspaces configurable** en el panel: nombres, miniaturas o los íconos de las ventanas de cada workspace, en horizontal o vertical, con tus colores y tipografía. Arrastra ventanas de un workspace a otro.
- 📌 **Workspace de cada aplicación.** Una aplicación se abre siempre en su workspace, o siempre visible en todos.
- 🚀 **Abrir donde se lanzó.** Si te cambias de workspace mientras una aplicación carga, su ventana se abre donde la lanzaste.
- 🖼️ **Fondos por workspace.** Variety, WallpaperDownloader o tus scripts dejan de poner la misma imagen en todos los workspaces.
- 📁 **Íconos por workspace.** Cada workspace tiene su propio escritorio.
- ➕ **Workspaces automáticos.** Un "+" crea uno nuevo, y los vacíos del final se quitan solos.
- 🔀 **Quitar, agregar y reordenar workspaces en cualquier lugar**, con todo lo suyo (nombres, fondos, íconos, aplicaciones). XFCE solo agrega y quita al final.
- 🎛️ **Acciones de los workspaces.** Al entrar a uno: no molestar, distribución del teclado, salida de audio, pausar la música o tus propios comandos.
- 💾 **Guardar un workspace para después**, cerrando sus ventanas, y restaurarlo más tarde.
- ⌨️ **Atajos al estilo i3:** volver al workspace anterior, mover una ventana y seguirla, ir a la ventana que pide atención.
- ✨ **Y más:** el nombre del workspace en pantalla al cambiar, pantalla completa en su propio workspace, la ventana activa de cada workspace recupera el foco.

Cada característica se activa por separado, desde el menú de xfspaces o *Propiedades*. La interfaz está en inglés y español, y sigue el idioma de tu escritorio.

## Capturas

**Workspace de cada aplicación.** Geany está asignado a WORK: lanzado desde SOCIAL, se abre en WORK.

![Asignar Geany a WORK y lanzarlo desde SOCIAL](docs/images/xfspaces-app-per-workspace.gif)

**Workspaces automáticos.** El "+" crea un workspace; cuando queda vacío, se va.

![Crear un workspace con el "+" y ver que se va al cerrar su ventana](docs/images/xfspaces-auto-workspaces.gif)

**Mover una ventana** arrastrando su ícono a otro workspace del selector.

![Arrastrar Firefox de SOCIAL a HOME en el selector](docs/images/xfspaces-move-window-other-workspace.gif)

**El selector** muestra los nombres, miniaturas o los íconos de las ventanas de cada workspace, en horizontal o vertical.

| Botones | Miniaturas | Íconos de ventanas |
|:-:|:-:|:-:|
| ![Botones](docs/images/xfspaces-buttons-horizontal.png) | ![Miniaturas](docs/images/xfspaces-miniatures-horizontal.png) | ![Íconos de ventanas](docs/images/xfspaces-windows-icons-horizontal.png) |

**Propiedades**: la lista de tus workspaces y las aplicaciones asignadas a ellos.

<p>
<img src="docs/images/xfspaces-settings-workspaces.png" width="49%" alt="Propiedades → Workspaces">
<img src="docs/images/xfspaces-settings-applications.png" width="49%" alt="Propiedades → Aplicaciones">
</p>

## Requisitos

- XFCE en una sesión **X11**
- Python 3 con PyGObject y libwnck 3 (`python3-gi`, `gir1.2-wnck-3.0`)
- Opcional: `gir1.2-ayatanaappindicator3-0.1`, para el ícono en la bandeja de estado

## Instalación

**Paquete .deb** (Ubuntu 24.04+, Debian 13+ y derivadas), para todos los usuarios: descárgalo de [Releases](https://github.com/rod-farias/xfspaces/releases) e instálalo.

```sh
sudo apt install ./xfspaces_*_amd64.deb
```

Después agrega *xfspaces* a un panel o abre *Configuración de xfspaces*: xfspaces se inicia la primera vez que lo haces, y desde entonces en cada inicio de sesión.

**Desde el código**, solo para tu usuario, en `~/.local`:

```sh
sudo apt install python3-gi gir1.2-wnck-3.0 gettext
./install.sh --panel
```

Para el selector del panel, agrégalo en *Panel → Añadir nuevos elementos… → xfspaces* (`--panel` lo hace por ti, en el lugar del selector de XFCE). Compilar el plugin desde el código necesita algunos paquetes más: ver la [guía](docs/guide.es.md#instalación), que también explica cómo desinstalarlo.

## Limitaciones

- **Solo X11**: no funciona en Wayland.
- Las aplicaciones se reconocen por su clase X11 (o por el título de la ventana), así que la regla de una aplicación vale para todas sus ventanas.
- *Abrir donde se lanzó* no siempre sabe de dónde vino una ventana: por ejemplo, la de una aplicación ya abierta que lanzaste desde una terminal, o una de Flatpak.
- Los íconos por workspace mueven los archivos reales: mientras estás en otro workspace, un programa que recuerde su ruta no los encuentra.
- Los workspaces automáticos solo se agregan y se quitan al final.

## Más

- [Guía](docs/guide.es.md): instalación en detalle, uso de cada característica, comandos, cómo funciona, desinstalación y solución de problemas.
- [Desarrollo](docs/development.es.md): el código, las traducciones, las versiones y las pruebas.
- [CHANGELOG.md](CHANGELOG.md): los cambios de cada versión (en inglés).
