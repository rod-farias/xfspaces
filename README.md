# xfspaces

[![CI](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml/badge.svg)](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml)

**English** | [Español](README.es.md)

Workspace improvements for XFCE, without modifying XFCE: a small daemon, a panel plugin and a Properties dialog that add what the desktop is missing.

![The xfspaces switcher in the panel, with its menu open](docs/images/xfspaces-windows-icons-menu.png)

## Features

- 🧭 **A configurable workspace switcher** in the panel: names, thumbnails or the icons of each workspace's windows, horizontal or vertical, with your own colors and font. Drag windows from one workspace to another.
- 📌 **Application workspaces.** An application always opens on its workspace, or always visible on all of them.
- 🚀 **Open where launched.** If you switch workspaces while an application loads, its window opens where you launched it.
- 🖼️ **Per-workspace wallpapers.** Variety, WallpaperDownloader or your own scripts stop putting the same image on every workspace.
- 📁 **Per-workspace desktop icons.** Each workspace has its own desktop.
- ➕ **Automatic workspaces.** A "+" creates a new one, and empty ones at the end go away on their own.
- 🔀 **Remove, add and reorder workspaces anywhere**, with all that is theirs (names, wallpapers, icons, applications). XFCE only adds and removes at the end.
- 🎛️ **Workspace actions.** On entering one: do not disturb, a keyboard layout, an audio output, pausing the music, or your own commands.
- 💾 **Save a workspace for later**, closing its windows, and restore it afterwards.
- ⌨️ **i3-style shortcuts:** back to the previous workspace, move a window and follow it, go to the window asking for attention.
- ✨ **And more:** the workspace name on screen when switching, full screen on its own workspace, the active window of each workspace gets the focus back.

Each feature is turned on separately, from the xfspaces menu or *Properties*. The interface is in English and Spanish, and follows your desktop language.

## Screenshots

**Application workspaces.** Geany is assigned to WORK: launched from SOCIAL, it opens on WORK.

![Assigning Geany to WORK and launching it from SOCIAL](docs/images/xfspaces-app-per-workspace.gif)

**Automatic workspaces.** The "+" creates a workspace; once it is empty, it goes away.

![Creating a workspace with the "+" and seeing it go away when its window closes](docs/images/xfspaces-auto-workspaces.gif)

**Move a window** by dragging its icon to another workspace in the switcher.

![Dragging Firefox from SOCIAL to HOME in the switcher](docs/images/xfspaces-move-window-other-workspace.gif)

**The switcher** shows names, thumbnails or the icons of each workspace's windows, horizontal or vertical.

| Buttons | Thumbnails | Window icons |
|:-:|:-:|:-:|
| ![Buttons](docs/images/xfspaces-buttons-horizontal.png) | ![Thumbnails](docs/images/xfspaces-miniatures-horizontal.png) | ![Window icons](docs/images/xfspaces-windows-icons-horizontal.png) |

**Properties**: the list of your workspaces, and the applications assigned to them.

<p>
<img src="docs/images/xfspaces-settings-workspaces.png" width="49%" alt="Properties → Workspaces">
<img src="docs/images/xfspaces-settings-applications.png" width="49%" alt="Properties → Applications">
</p>

## Requirements

- XFCE in an **X11** session
- Python 3 with PyGObject and libwnck 3 (`python3-gi`, `gir1.2-wnck-3.0`)
- Optional: `gir1.2-ayatanaappindicator3-0.1`, for the icon in the status tray

## Installation

**.deb package** (Ubuntu 24.04+, Debian 13+ and derivatives), for every user: download it from [Releases](https://github.com/rod-farias/xfspaces/releases) and install it.

```sh
sudo apt install ./xfspaces_*_amd64.deb
```

Then add *xfspaces* to a panel or open *xfspaces Settings*: xfspaces starts the first time you do, and from then on at every login.

**From source**, only for your user, in `~/.local`:

```sh
sudo apt install python3-gi gir1.2-wnck-3.0 gettext
./install.sh --panel
```

For the panel switcher, add it in *Panel → Add New Items… → xfspaces* (`--panel` does it for you, in place of XFCE's switcher). Building the plugin from source needs a few more packages: see the [guide](docs/guide.md#installation), which also explains how to uninstall.

## Limitations

- **X11 only**: it does not work on Wayland.
- Applications are recognized by their X11 class (or by window title), so an application's rule applies to all its windows.
- *Open where launched* cannot always tell where a window came from: for example, one from an already open application you launched from a terminal, or a Flatpak one.
- Per-workspace desktop icons move the real files: while you are on another workspace, a program that remembers their path will not find them.
- Automatic workspaces are only added and removed at the end.

## More

- [Guide](docs/guide.md): installation in detail, how to use each feature, commands, how it works, uninstalling and troubleshooting.
- [Development](docs/development.md): the code, translations, versions and tests.
- [CHANGELOG.md](CHANGELOG.md): the changes of each version.
