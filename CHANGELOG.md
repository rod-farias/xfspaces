# Changelog

All notable changes to xfspaces. The version is in [VERSION](VERSION); `tools/bump-version.sh` changes it everywhere.

## [Unreleased]

### Added

- `xfspaces back`: goes back to the previous workspace (the daemon notes it), for a keyboard shortcut. The shortcut is listed as *Back to the previous workspace* among the workspace shortcuts. *Properties → Shortcuts* says when it has no shortcut and offers to create one, as does `xfspaces back --bind`: the first free key of Super+Tab, Super+BackSpace, Super+Escape, Ctrl+Super+Tab and Alt+Super+Tab.
- Panel plugin: workspaces with a window that needs attention (urgent, or demanding focus) show a dot in the theme's warning color; in the icons view, on the application's icon. Option *Mark workspaces with windows that need attention* in Properties → General, on by default.
- **Automatic workspaces** (off by default): there is always one empty workspace at the end; when it is used another one appears, and the empty ones left over at the end are removed after 3 seconds. The first workspaces stay fixed (`xfspaces auto fixed N`). A workspace counts as used with windows, its own desktop icons or an application launched from it that is still loading. Only the end of the list changes, so no workspace changes its number. In *Properties → Workspaces*, the xfspaces menu and `xfspaces auto on|off`.
- Panel plugin: with automatic workspaces, the empty one at the end is a narrow "+" in every view.
- **Workspace actions** (on, but none chosen): when you stay on a workspace, do not disturb, a keyboard layout, an audio output (with `pactl` or `wpctl`), pausing music and videos (MPRIS), and your own commands on entering and leaving. All but the commands go back to how they were when you leave, unless you changed them yourself. An action whose program is missing is disabled and says what it needs. In *Properties → Actions* and `xfspaces actions [on|off]`.
- **Active window of each workspace** (on by default): when you return to a workspace, the window you were using there gets the focus back and comes to the front, instead of an always visible window activated on another workspace. In *Properties → Workspaces*.
- `xfspaces new [--move]`: goes to an empty workspace (adding one if needed), taking the active window with `--move`.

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
