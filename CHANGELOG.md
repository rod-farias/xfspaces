# Changelog

All notable changes to xfspaces. The version is in [VERSION](VERSION); `tools/bump-version.sh` changes it everywhere. Each version starts with a short summary: it becomes the text of its GitHub release, followed by a link to this file.

## [Unreleased]

## [0.12] - 2026-12-22

Full screen on its own workspace no longer leaves other windows of the same application behind.

### Fixed

- **Full screen on its own workspace:** windows of the same application that appear on the full-screen workspace now go back with it when it leaves full screen or closes. Before, an application that hides its main window while it shows a full-screen one (a color picker, for example) left the main window behind on the full-screen workspace.

## [0.11] - 2026-12-12

Removing a workspace can be undone, and all your settings can be saved to one file to take them to another computer. Dragging a file over a workspace of the switcher goes to it, and *Properties → xfspaces* can check for problems and say how to fix them.

### Added

- **Drag a file over a workspace to go to it.** Hold anything you are dragging from another application over a workspace of the switcher for half a second: it switches there, so you can drop it on one of its windows.
- **Check for problems**, in *Properties → xfspaces* and as `xfspaces doctor`: checks what may keep xfspaces from working (the session, the daemon, damaged settings files, XFCE settings that get in the way, missing programs, keyboard shortcuts used twice or that XFCE cannot run) and says how to fix each thing. It changes nothing, and the result can be copied to report a bug.
- **Back up the settings**, in *Properties → xfspaces* and as `xfspaces export FILE` and `xfspaces import FILE`: saves all the settings of xfspaces, with the options of the switcher, to one file, and brings them back, on this computer or another. The previous settings are kept first, so an import can be undone.
- **Undo removing a workspace:** after removing one, a notification offers *Undo* for a few seconds, and `xfspaces remove --undo` does the same. It goes back to its place with its name, wallpaper, actions, windows, desktop icons and applications.

### Fixed

- Removing the first workspace while on the second one left the desktop icons of the first out of sight until you switched workspaces.

## [0.10.1] - 2026-12-12

With automatic workspaces, a window that goes full screen no longer takes an empty fixed workspace: it goes to a new one at the end. The status tray icon's *Workspace shortcuts* submenu now shows the keys of each shortcut.

### Changed

- Full screen on its own workspace: with automatic workspaces, a window that goes full screen no longer takes your last fixed workspace when it is empty (an application assigned to it would open there too). It goes to an automatic one, added if needed.

### Fixed

- The *Workspace shortcuts* submenu of the status tray icon shows the keys of each shortcut at the right, as the panel plugin's menu does.

## [0.10] - 2026-12-10

Applications stay on their workspace even when the window manager or the application itself moves the new window: Firefox restoring its session, or VS Code asking for focus after loading. *Properties → Applications* warns about the window manager setting that lets applications leave their workspace. Also fixes a GTK warning the status tray icon wrote on every workspace switch.

### Added

- *Properties → Applications* warns when xfwm4 brings windows to the current workspace when they ask for focus (its default): an application can leave its workspace that way, for example when you click one of its notifications. A button changes that option so you go to the window's workspace instead.
- **New windows that their application moves to another workspace come back.** Some applications move their window right after opening it: Firefox, when it restores its session, puts it on the workspace where it was the last time, and if xfwm4 is set to switch to the workspace of a window that raises itself, you went with it, and Firefox was left behind other windows. Now, if that happens in the first 8 seconds, the window goes back to the workspace where it was launched (or to its application's), you come back with it if you were taken along, and the window is left in front. Only once per window; a move you make yourself in those 8 seconds is undone too. On by default; turn it off in *Properties → Applications → Bring back windows that their application moves to another workspace* or with `xfspaces launch keep off`.

### Fixed

- **An application could open on the current workspace instead of its own.** With xfwm4 set to bring a window to the current workspace when it asks for focus (*Window Manager Tweaks → Focus*), an application that asks for focus when it finishes loading, after xfspaces has moved it (VS Code right after booting, for example), came back to the workspace you were on. For a few seconds after moving a window to its workspace, or to the one where it was launched, xfspaces now returns it there if it comes back. Moving it yourself to another workspace is not undone.
- The status tray icon no longer writes a `Gtk-CRITICAL` warning (`gtk_widget_get_parent`) to `~/.xsession-errors` each time its menu is rebuilt, that is, on every workspace switch.

## [0.9.1] - 2026-12-08

xfspaces now starts the first time you add the panel plugin or open *xfspaces Settings* after installing the package, and says "not started yet" instead of "paused" until then. Also fixes the warning about workspace names in *Properties → Switcher*.

### Changed

- **Right after installing the package, xfspaces is no longer shown as paused.** The package cannot start it in your session, so it used to look paused until the next login. Now the menu, the tray icon, the panel plugin's tooltip, *Properties → xfspaces* and `xfspaces status` say it has not been started yet, and offer *Start xfspaces*. It also starts on its own the first time you add the plugin to a panel or open *xfspaces Settings*, if it starts with the session. Once it has been started, pausing it is respected.

### Fixed

- *Properties → Switcher*: the warning about names that are long or end in a number no longer counts automatic workspaces, whose names always end in their number. It also follows changes while Properties is open: it used to stay after the workspace that caused it was removed or renamed.
- Two xfspaces daemons could run at once if they started at the same moment (for example, the Autostart entry and the panel plugin at the first login after installing). Now the second one exits.

## [0.9] - 2026-12-07

### Added

- **A .deb package** (Ubuntu 24.04 or later, Debian 13 or later): it installs xfspaces for every user, in `/usr`, with the panel plugin, the icons, the translations, *xfspaces Settings* and an Autostart entry in `/etc/xdg/autostart` that each user can turn off. Pushing a version tag makes GitHub build it and publish it in a Release; `tools/build-deb.sh` builds it locally. `meson install` now installs the whole program (option `program`). `install.sh` stops if the package is installed, and `install.sh --remove` only removes the copy in `~/.local` when moving to the package.
- *Properties → Workspaces → Saved workspaces*: the workspaces saved for later, each with its date and applications (and, in its tooltip, the title each window had). Click a name to change it; *Restore* opens its applications on an empty workspace, *Restore here* on the current one, and the trash button forgets it, with confirmation. With *Keep it* on, it stays on the list after restoring it, to open the same applications again. The list follows changes made from the menus or the terminal. A *Save* button below *Your workspaces* saves the selected workspace and closes its windows.
- Panel plugin: *Save «name» and close its windows…* in the right-click menu of each workspace (its button, its miniature or the menu of one of its windows), with the same confirmation as in the xfspaces menu. It is disabled on a workspace without windows. Restore it from *Restore* in the xfspaces menu.
- **Properties without the panel plugin:** *Properties…* at the end of the xfspaces menu (also from the status tray icon), and an *xfspaces Settings* entry in the applications menu and XFCE's *Settings Manager*, installed by `install.sh`. The Properties window is titled *xfspaces Settings* too. From the menu, Properties also shows the *Switcher* tab if the plugin is in a panel.
- **A prefix for the names of automatic workspaces:** new ones are named with it and their number, *AUTO 4* by default, instead of just the number (still possible with an empty prefix). In *Properties → Workspaces → Name of the automatic ones* or `xfspaces auto prefix TEXT`. Changing it renames the automatic workspaces that had the old automatic name, not the ones you renamed by hand; an automatic workspace that changes number (removing, adding or reordering workspaces) changes its name too.
- *Properties → Workspaces → Your workspaces*: a list of the workspaces that replaces XFCE's workspace settings. Rename one with a click, add one after it, remove it (with confirmation), move it up or down or drag it by its handle; each one carries its windows, wallpaper, desktop icons, applications and actions. Each row also says what the workspace has. With automatic workspaces, the fixed ones are on top and the automatic ones below a line; *Make fixed* and *Make automatic* replace the *Fixed workspaces* number. The list follows changes made anywhere else, and is tall enough to show four workspaces.

### Changed

- *Properties → xfspaces*: the status line (*xfspaces is active* / *is paused*) is in bold and comes first; the version moved to the bottom, below a line, with the project's site and what xfspaces runs on (X11 only, not Wayland; the versions of Python, GTK and libwnck in use).
- The xfspaces menu (from the panel plugin's status icon or the status tray icon) is much shorter and reordered. The *xfspaces: active* line and the section titles are gone. First comes *Pause xfspaces* / *Resume xfspaces*, then the commands (go to an empty workspace, add one after this one, remove this one; save this one and restore), then one checkbox per feature: *Application workspaces*, *Automatic workspaces*, *Per-workspace desktop icons*, *Per-workspace wallpapers* and *Per-workspace actions* (new in the menu), and last *Workspace shortcuts* and *Properties…*. The options of each feature (open where launched, the list of applications, the wallpaper modes and their workspaces, the shared desktop icons) are now only in Properties. Turning the wallpapers back on keeps the mode they had. *Remove this workspace…* only works on an automatic workspace; on a fixed one (or with automatic workspaces off) it is disabled, and its tooltip says to remove it in *Properties → Workspaces*. The same goes for *Remove «name»…* in the right-click menus of the panel plugin (also while xfspaces is paused). The lines between groups have some space above and below (not in the status tray, which draws the menu with its own style).
- With automatic workspaces, adding a workspace right after the last fixed one (`xfspaces insert`, the menus) now makes it fixed too, instead of an empty automatic one that would soon be removed.
- *Properties → xfspaces*: the *Active* switch is now a status line ("xfspaces is active" / "is paused") with a *Pause* / *Resume* button, since pausing is not a saved setting. It follows the daemon, so it is right even if you pause or resume from the menu, the tray or `xfspaces toggle` while Properties is open. What it does (or what stops while paused) is in the tooltip of the button.
- Properties: the *General* tab is split in two. *Switcher* (the first tab, only with the panel plugin) has the switcher options and, below them, the colors and font that were in the *Style* tab, which is gone. *xfspaces* (the tab of the program itself) has xfspaces active or paused, starting it with the session and the icon in the status tray. The tabs are now in this order: *Switcher*, *Workspaces*, *Applications*, *Desktop*, *Actions*, *Shortcuts* and, last, *xfspaces*.
- *Properties → Switcher*: the options shared by every view (separators, the mouse wheel, going back to the first, attention, the icon next to the switcher) come first, right after *Show the workspace switcher*, which is in bold with a small gap below it. A line separates them from the view options, which start with *Appearance* (in bold), followed by *Show the workspace name* (on and disabled, instead of hidden, in the views that always show it) and *Show the workspace number*. The *System* / *Custom* choice of the style is now a *Custom style* switch. The explanations are tooltips now: the notes about names and rows that do not fit are an icon next to their option. The *Workspace settings…* button is gone (the workspaces are managed in *Properties → Workspaces*).
- Panel plugin: *Workspace settings…* in the plugin menu and in each icon's menu now opens *Properties → Workspaces* instead of XFCE's workspace settings. If Properties is already open, it switches to that tab.
- *Properties → Applications*: the explanations are tooltips of their switches; the warning shown with *Only the first window of each application* off is an icon next to it. The *Application workspaces* title is gone: its switch, in bold, now reads *Open applications on specific workspaces*, and *Only the first window of each application* is indented below it and disabled while it is off. *Open where launched* reads *Open unmanaged applications on the workspace where they were launched*. A line and some space separate the options from the list, now titled *Applications assigned to workspaces*.
- Properties: the *Wallpapers* and *Icons* tabs are now a single *Desktop* tab, with the desktop icons first and the wallpapers below. Their explanations are tooltips: of the icons switch, of the wallpapers switch and of each wallpaper mode. A short note under the icons switch says that XFCE's own icons (Home, Trash, devices…) always appear on every workspace. The *Per-workspace desktop icons* title is gone: its switch, in bold, now reads *Each workspace has its own desktop icons*, and the list below, with some space above it, *Desktop icons shared by all workspaces*. The wallpapers section starts with a bold switch, *Per-workspace rotating wallpapers*, instead of an *Off* mode; the modes are indented below it and disabled while it is off. A note below the switch says that it only applies to wallpapers changed every so often by an external program (Variety, WallpaperDownloader, a script with xfconf-query…), and that the ones you choose yourself are always respected.
- *Properties → Actions*: the *Workspace actions* title is gone: its switch, in bold, now reads *Actions on entering and leaving each workspace*. The explanations are tooltips: of that switch, of each action and of *Your own commands*. When the program an action needs is missing, or the keyboard layout is not valid, a warning icon next to it says so in its tooltip. The keyboard layout has a small clear button in its field, to go back to leaving it unchanged. The keyboard layout field is a bit wider, *unchanged* in the audio output is dimmed like an empty field, and the *On entering* and *On leaving* fields are aligned. The actions of the chosen workspace are inside a border, right below the workspace list.
- *Properties → Shortcuts*: the explanations are tooltips: of the shortcut list and its title, and of the two switches that give the shortcuts to xfspaces. The warning of *Adding a workspace next to the current one…* is an icon next to it. The note about the shortcuts not listed is clearer: they are for workspaces you do not have yet, and work if you add more. The window to choose a command's shortcut suggests a key combination not in use (Super+N for *Go to an empty workspace*, Super+U for *Go to the window that needs attention*…), chosen with *Use it*. *Moving the window to another workspace takes you with it* now reads *Moving the window with its shortcut takes you with it*, since it only changes the keyboard shortcuts.

### Fixed

- *Save this workspace and close its windows…* and *Remove this workspace…* in the xfspaces menu did nothing: their confirmation failed to open (since 0.3). A test now checks that no function hides the translation function `_()` behind a parameter of the same name.
- The status tray icon is dimmed while xfspaces is paused, like the icon of the panel plugin, instead of only changing its drawing.

## [0.8] - 2026-12-06

### Added

- Panel plugin: right-clicking a workspace in the switcher (any view; in the icons view, also on a window icon) offers *Add a workspace after «NAME»* and *Remove «NAME»…* (with confirmation), the same as `xfspaces insert` and `xfspaces remove`.

### Fixed

- The status tray icon no longer turns into an old-style (XEmbed) icon while the panel restarts or before it starts at login: the tray used to record it as "xfspaces: active" among its known legacy items. `xfspaces tray` now shows its icon only while the tray is there and registers it again when the tray comes back.
- Panel plugin: in a wide vertical panel, the xfspaces icon took the whole width (about 100 px in a 120 px panel); it is now at most 32 px.

## [0.7] - 2026-12-06

### Added

- **Add a workspace in the middle:** `xfspaces insert [WS]` and *This workspace → Add a workspace after this one* in the xfspaces menu add an empty workspace after the current one (or WS); the following ones move down one place with their windows, names, wallpapers, desktop icons, assigned applications and actions, like when removing one.
- *Properties → Shortcuts*: a switch (and `xfspaces shortcuts manage on|off`) turns the window manager's shortcuts "add a workspace next to the current one" and "remove the current one" into `xfspaces insert` and `xfspaces remove`, which keep what belongs to each workspace in order. It appears only if you have those shortcuts.

### Fixed

- `xfspaces actions`, `shortcuts` and `tooltip` failed without a display (for example over SSH) instead of showing the workspaces by number.
- `xfspaces daemon` without a display crashed with some versions of libwnck (Ubuntu 24.04) instead of saying that there is no X11 screen.

### Development

- Unit tests that need no desktop (`tests/unit/`), `po/update-pot.sh --check`, and continuous integration on GitHub (lint, the plugin built with warnings as errors, translations, unit tests).
- `tests/menu-test.py` waits for the menu to appear instead of failing when the computer is busy.

## [0.6] - 2026-12-06

### Added

- *Properties → General → Start xfspaces when logging in* and `xfspaces autostart [on|off]`: the same setting as the "xfspaces" checkbox in XFCE's *Session and Startup → Application Autostart*, at hand. `xfspaces status` shows it too.
- **Application workspaces by window title:** a rule can apply only to the windows of an application whose title contains a text (for example, a web app that shares the browser's class), and it comes before the rule of the whole application. Since the title often changes while the window loads, it is watched for 15 seconds after the window opens. In *Properties → Applications* (*With the title*) and `xfspaces assign APP WS --title TEXT` / `xfspaces assign forget APP --title TEXT`. A rule can also name the instance of the window's class, such as the `crx_…` of Chromium web apps.

## [0.5] - 2026-12-06

### Added

- **Icon in the status tray** (off by default): the xfspaces icon in the panel's status tray (StatusNotifier, the *Status Tray Plugin*), with the xfspaces menu on click and pause/resume on middle click. It shows whether the daemon is active or paused. It is a separate process (`xfspaces tray`) with its own Autostart entry, so it works without the panel plugin. In *Properties → General* (*Show the icon in the status tray*, next to *Show the icon next to the switcher*) and `xfspaces tray on|off`. It needs the package `gir1.2-ayatanaappindicator3-0.1`.
- Panel plugin, icons view: *Reserve space for icons* (off by default; *Properties → General*). Each workspace keeps room for that many icons (4 when turned on), so the switcher does not change size, nor move the rest of the panel, every time an application opens or closes; it only grows when a workspace has more. In a single row and in the grid.

## [0.4] - 2026-12-06

### Changed

- xfspaces has its own icon: four workspaces, the active one filled. It replaces the pin in the panel plugin (from when xfspaces only remembered always visible applications) and the XFCE switcher icon in the panel's list of items, Properties and the Autostart entry. `install.sh` installs it in `~/.local/share/icons`.

## [0.3] - 2026-12-06

### Changed

- The code is organized in modules: the program is now `bin/xfspaces` and the `xfspaces/` package (one module per topic; the daemon, one class per feature; Properties, one module per tab), and the panel plugin is split into several files with a shared header. `install.sh` puts the package in `~/.local/lib/xfspaces/`. Nothing else changes for the user.

### Removed

- The Generic Monitor icon (`xfspaces genmon`), the indicator from before the panel plugin: the plugin's pin does the same. When updating, `install.sh` removes an xfspaces Generic Monitor from the panel (add the plugin with `./install.sh --panel`).

### Fixed

- Panel plugin in a deskbar panel: only the pin was shown, as wide as the panel, and the switcher had no room. Now the workspaces go one below the other across the full width, as in a vertical panel, with horizontal text, and the pin is the size of an icon.
- Stopping the daemon right after starting it (`xfspaces toggle` twice in a row) left the PID file and skipped the cleanup: the daemon now catches SIGTERM, SIGINT and SIGHUP (end of session) from the moment it starts.
- A settings file that cannot be read or written (a folder in its place, no permission) gives an error message instead of a traceback, and a failed write leaves no temporary file behind. A settings file that is not valid UTF-8 or nested too deeply counts as broken, like invalid JSON.
- `xfspaces daemon` without an X11 display says so instead of failing with a traceback, and the launcher says how to fix an installation without the `xfspaces` package.

## [0.2] - 2026-12-06

### Added

- `xfspaces back`: goes back to the previous workspace (the daemon notes it), for a keyboard shortcut. The shortcut is listed as *Back to the previous workspace* among the workspace shortcuts. `xfspaces back --bind` gives it the first free key of Super+Tab, Super+BackSpace, Super+Escape, Ctrl+Super+Tab and Alt+Super+Tab.
- Panel plugin: workspaces with a window that needs attention (urgent, or demanding focus) show a dot in the theme's warning color; in the icons view, on the application's icon. Option *Mark workspaces with windows that need attention* in Properties → General, on by default.
- **Automatic workspaces** (off by default): a "+" at the end of the switcher (or `xfspaces new`) creates a workspace, and the empty ones at the end are removed 3 seconds after you leave them. There is no empty workspace waiting at the end, so XFCE's next/previous shortcuts never stop at one. The first workspaces stay fixed (`xfspaces auto fixed N`). A workspace counts as used with windows, its own desktop icons or an application launched from it that is still loading. Only the end of the list changes, so no workspace changes its number. In *Properties → Workspaces*, the xfspaces menu and `xfspaces auto on|off`.
- Panel plugin: with automatic workspaces, a narrow "+" after the last workspace in every view (with a single button, next to it, and *+ New workspace* in its list). Clicking it creates a workspace and goes there; dragging a window onto it (miniatures and icons) creates one and moves the window.
- **Workspace actions** (on, but none chosen): when you stay on a workspace, do not disturb, a keyboard layout, an audio output (with `pactl` or `wpctl`), pausing music and videos (MPRIS), and your own commands on entering and leaving. All but the commands go back to how they were when you leave, unless you changed them yourself. An action whose program is missing is disabled and says what it needs. With automatic workspaces, only the fixed ones have actions. In *Properties → Actions* and `xfspaces actions [on|off]`.
- **Active window of each workspace** (on by default): when you return to a workspace, the window you were using there gets the focus back and comes to the front, instead of an always visible window activated on another workspace. In *Properties → Workspaces*.
- `xfspaces go WS`: goes to a workspace, or back to the previous one if you are already on it (i3's back-and-forth). `xfspaces move WS [--follow]`: moves the active window and, with `--follow`, goes with it. `xfspaces urgent [--bind]`: goes to the window that needs attention. *Properties → Shortcuts* (and `xfspaces shortcuts go|move on|off`) can give XFCE's own go-to and move-window shortcuts to them, with the same keys, and back.
- *Properties → Shortcuts → xfspaces commands*: the shortcuts of `back`, `urgent`, `new` and `new --move` are set, changed and removed there, without going to XFCE's settings. *Change…* reads the new key combination (holding the keyboard, so XFCE's shortcuts do not fire meanwhile) and refuses one that another shortcut uses.
- **Workspace name on screen** (on by default): when switching, the name and a dot per workspace, for a moment in the middle of the monitor with the pointer.
- **Full screen on its own workspace** (off by default): like on macOS, a window that goes full screen moves to an empty workspace at the end, and comes back when it leaves full screen.
- **Remove a workspace from the middle** (`xfspaces remove [WS]`, or *This workspace → Remove this workspace…* in the xfspaces menu): its windows and desktop icons go to the one before it, and the ones after it move up one place with their names, wallpapers, icons, assigned applications and actions. It is done by a renumbering module that saves its plan and resumes it if interrupted.
- **Reorder workspaces by dragging them** in the panel plugin (the button, or the miniature from a spot without windows), or with `xfspaces reorder WS POSITION`: each one keeps its windows, name, wallpaper, icons, applications and actions. It uses the same renumbering module.
- **Save a workspace for later** (like ChromeOS): `xfspaces save` notes the applications of a workspace and closes its windows; `xfspaces restore` opens them again on an empty workspace. Also in the xfspaces menu.
- `xfspaces new [--move]`: goes to an empty workspace (adding one if needed), taking the active window with `--move`.
- Panel plugin: *Text position* of the workspace name in the miniatures and icons views: inline (over the miniature, or to the left of the icons), above, below, or automatic (the default: on a horizontal panel, above if it fits in the panel height and inline on a thin one; on a vertical panel, above). With the name turned off, *Show the workspace number* shows the number alone.

### Changed

- Panel plugin, icons view: the icons of always visible and minimized windows are shown by default (minimized ones dimmed). *Hide icons of always visible windows* and *Hide icons of minimized windows* now start off.
- Panel plugin, icons view: the icons of always visible windows go last in each workspace, after a faint line, and on icons of 16 pixels or more a corner is marked at the bottom left. Their tooltip says the application is always visible. An application with windows of both kinds has one icon of each.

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

[Unreleased]: https://github.com/rod-farias/xfspaces/compare/v0.12...HEAD
[0.12]: https://github.com/rod-farias/xfspaces/compare/v0.11...v0.12
[0.11]: https://github.com/rod-farias/xfspaces/compare/v0.10.1...v0.11
[0.10.1]: https://github.com/rod-farias/xfspaces/compare/v0.10...v0.10.1
[0.10]: https://github.com/rod-farias/xfspaces/compare/v0.9.1...v0.10
[0.9.1]: https://github.com/rod-farias/xfspaces/compare/v0.9...v0.9.1
[0.9]: https://github.com/rod-farias/xfspaces/compare/v0.8...v0.9
[0.8]: https://github.com/rod-farias/xfspaces/compare/v0.7...v0.8
[0.7]: https://github.com/rod-farias/xfspaces/compare/v0.6...v0.7
[0.6]: https://github.com/rod-farias/xfspaces/compare/v0.5...v0.6
[0.5]: https://github.com/rod-farias/xfspaces/compare/v0.4...v0.5
[0.4]: https://github.com/rod-farias/xfspaces/compare/v0.3...v0.4
[0.3]: https://github.com/rod-farias/xfspaces/compare/v0.2...v0.3
[0.2]: https://github.com/rod-farias/xfspaces/compare/v0.1...v0.2
[0.1]: https://github.com/rod-farias/xfspaces/releases/tag/v0.1
