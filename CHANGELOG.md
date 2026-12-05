# Changelog

All notable changes to xfspaces. The version is in [VERSION](VERSION); `tools/bump-version.sh` changes it everywhere.

## [Unreleased]

## [0.1] - 2026-12-05

First version.

### Daemon

- **Application workspaces:** each application in a list opens on its workspace, or always visible on all workspaces. Only its first window by default (the next ones stay where they open); at login, also the windows opened before the daemon. Sticky windows remembered by earlier versions (`sticky.json`) move to that list.
- **Open where launched:** if you switch workspaces while an application loads, its window opens on the workspace where you launched it. It uses startup notifications (`_NET_STARTUP_INFO`, `_NET_STARTUP_ID`) and, as a fallback, the process start time.
- **Per-workspace wallpapers:** decides where each wallpaper set by an external service (Variety, scripts…) is applied: per workspace, interleaved or only on the visible workspace. It keeps copies of the wallpapers in use.
- **Per-workspace desktop icons:** each workspace has its own desktop; files are moved, never copied or overwritten, and an interrupted switch is resumed.
- **Workspace shortcuts:** finds the XFCE keyboard shortcuts related to workspaces.

### Panel plugin

- A workspace switcher with four views: buttons, miniatures (with the workspace name and its wallpaper), window icons (one per application, optionally in a single row, with drag and drop between workspaces and the window menu on right-click) and a single button.
- Custom style, spacing, separators, rows limited to what fits on the panel, and names that shrink, get shortened or become the workspace number when they do not fit.
- A status pin and menus with the application workspace options, the workspace shortcuts, the workspace settings and Properties.

### Interface

- The xfspaces menu, the Properties dialog (General, Style, Applications, Wallpapers, Icons, Shortcuts) and the command line (`xfspaces status`, `assign`, `launch`, `wallpaper`, `icons`, `shortcuts`…).
- English interface translated with gettext; Spanish translation included.
- `install.sh` installs the program, the translations, the Autostart entry and the panel plugin, and migrates `sticky-windows` installations.

[Unreleased]: https://github.com/rod-farias/xfspaces/compare/v0.1...HEAD
[0.1]: https://github.com/rod-farias/xfspaces/releases/tag/v0.1
