# xfspaces

[![CI](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml/badge.svg)](https://github.com/rod-farias/xfspaces/actions/workflows/ci.yml)

**English** | [Español](README.es.md)

Workspace improvements for XFCE, without modifying XFCE: a small daemon that adds what the desktop is missing.

- **Application workspaces.** An application always opens on its workspace, even if you launch it from another one and switch while it loads, or it starts on its own at login. Or always visible, on all workspaces: in XFCE, the *"Always on Visible Workspace"* option of a window's menu is lost when the window closes; with xfspaces, every new window of that application opens already checked.
- **Open where launched.** If you launch an application and switch workspaces while it loads, its window opens on the workspace where you launched it, not on the one you are viewing.
- **Per-workspace wallpapers.** Wallpaper services (Variety, WallpaperDownloader, wallutils, your own scripts) put the same image on every workspace. xfspaces decides where each new wallpaper is applied: on some workspaces, in turns, or only on the one you are viewing.
- **Workspace shortcuts.** It finds the XFCE keyboard shortcuts related to workspaces (go to one, move the window, add or remove workspaces…) and shows them in its menus and in Properties.
- **Back to the previous workspace.** `xfspaces back`, on a keyboard shortcut, takes you to the workspace you were on before; pressed again, back to where you were.
- **Per-workspace desktop icons.** XFCE shows the same files on the desktop of every workspace. With xfspaces, each workspace has its own: what you leave on the HOME desktop does not show up on WORK.
- **Automatic workspaces.** A "+" at the end of the switcher creates a new workspace, and the empty ones at the end are removed when you leave them. Your first workspaces (HOME, WORK…) stay fixed. There is no empty workspace waiting at the end, so XFCE's shortcuts never stop at one.
- **Workspace actions.** When you stay on a workspace: do not disturb, a keyboard layout, an audio output, pause the music, or your own commands on entering and leaving. All but the commands go back to how they were when you leave.
- **Going and moving, like i3.** The shortcut of the workspace you are on takes you back to the previous one; moving a window to another workspace takes you with it; `xfspaces urgent` takes you to the window that asks for attention. Optional: xfspaces takes over XFCE's own shortcuts, with the same keys.
- **The workspace name on screen.** When you switch, the name of the workspace you arrive at, for a moment in the middle of the screen.
- **Full screen on its own workspace.** Like on macOS: a window that goes full screen moves to an empty workspace, and comes back when it leaves full screen.
- **Remove a workspace from the middle.** XFCE can only remove the last one. xfspaces removes any: its windows and desktop icons go to the one before it, and the ones after it move up one place with everything that belongs to them (names, wallpapers, icons, assigned applications, actions). It also **adds one in the middle**, after the current one, moving the following ones down with what is theirs.
- **A list of your workspaces** in *Properties → Workspaces*, like XFCE's but better: you rename, add, remove and reorder any of them (with buttons or by dragging), see what each one has, and it works together with automatic workspaces.
- **Reorder workspaces by dragging them** in the switcher, with all that is theirs. XFCE cannot do it.
- **Save a workspace for later.** Like ChromeOS's *Save desk for later*: its applications are noted and its windows closed; later they open again on an empty workspace.
- **The active window of each workspace.** When you return to a workspace, the window you were using there gets the focus back, even if in the meantime you activated an always visible window on another one (which would otherwise stay on top, covering it).

Each feature is turned on separately. Application workspaces, open where launched, the active window of each workspace and workspace actions come on (actions do nothing until you choose some); per-workspace wallpapers, desktop icons and automatic workspaces, off.

The interface is in English and translated with gettext; it follows your desktop language (see [Translations](#translations)).

The version is shown by `xfspaces --version` and the changes of each version are in [CHANGELOG.md](CHANGELOG.md).

## Requirements

- XFCE in an **X11** session (it does not work on Wayland)
- Python 3 with PyGObject and libwnck 3: packages `python3-gi` and `gir1.2-wnck-3.0`
- For the translations: `gettext` (`msgfmt`)
- Optional, for the icon in the status tray: `gir1.2-ayatanaappindicator3-0.1`
- Optional, to build the panel plugin: `meson`, `ninja-build` and the `-dev` packages of xfce4-panel, libxfce4ui, xfconf, libwnck and GTK 3

```sh
sudo apt install python3-gi gir1.2-wnck-3.0 gettext
# icon in the status tray:
sudo apt install gir1.2-ayatanaappindicator3-0.1
# panel plugin:
sudo apt install build-essential meson ninja-build \
    libxfce4panel-2.0-dev libxfce4ui-2-dev libxfconf-0-dev libwnck-3-dev libgtk-3-dev
```

## Installation

There are two ways: the **.deb package** (Ubuntu 24.04 or later, Debian 13 or later, and the distributions based on them), which installs xfspaces for every user of the computer, or **install.sh** from this folder, which installs it only for you, in `~/.local`. Use only one of them.

### The .deb package

Download `xfspaces_VERSION_amd64.deb` from the [Releases](https://github.com/rod-farias/xfspaces/releases) page and install it:

```sh
sudo apt install ./xfspaces_*_amd64.deb
```

It installs the program (`/usr/bin/xfspaces`, with its modules in `/usr/lib/xfspaces/`), the panel plugin, the icons, the translations, *xfspaces Settings* in the applications menu and the Autostart entry for every user (`/etc/xdg/autostart/xfspaces.desktop`; each user can turn it off in *Properties → xfspaces* or in *Application Autostart*). It brings the dependencies it needs, and recommends the one for the icon in the status tray.

After installing it:

- start xfspaces with `xfspaces start`, or log out and in again;
- to use the switcher, restart the panel (`xfce4-panel -r`) and add it in *Panel → Add New Items… → xfspaces*; you can then remove XFCE's *Workspace Switcher*.

A newer version is installed the same way, over the old one. **If you used install.sh before**, run `./install.sh --remove` after installing the package: it only removes the copy in `~/.local`, keeps the plugin on the panel and your settings, and starts the package's xfspaces.

To build the package yourself: `tools/build-deb.sh` leaves it in `dist/` (it needs `dpkg-dev`, `debhelper` and the packages to build the panel plugin; `dpkg-checkbuilddeps` says which are missing).

### From this folder (install.sh)

```sh
./install.sh            # install and start the daemon
./install.sh --panel    # the same, and also add the plugin to the panel
```

It stops if the .deb package is installed. The installer:

- copies the program to `~/.local/bin/xfspaces` and its modules to `~/.local/lib/xfspaces/`;
- installs the translations in `~/.local/share/locale` and the xfspaces icon in `~/.local/share/icons`;
- adds *xfspaces Settings* (Properties) to the applications menu and XFCE's *Settings Manager*: `~/.local/share/applications/xfspaces-preferences.desktop`;
- creates the Autostart entry `~/.config/autostart/xfspaces.desktop`, respecting it if you had turned it off;
- starts the daemon in the current session;
- if the packages to build it are there, builds the panel plugin and installs it in `~/.local` (if some are missing, it says which ones and goes on with the rest);
- with `--panel`, adds the plugin to the panel in place of the XFCE workspace switcher: in the same spot and with the same settings (if there is no switcher, it puts it at the start of the first panel). To do so it closes the panel for a moment and opens it again, and before that it saves a backup of its settings in `~/.config/xfspaces/panel-backup-*.txt`.

It can be run again safely: it updates the program and does not duplicate the plugin. If you had the *Generic Monitor* icon of an earlier version (`xfspaces genmon`, which no longer exists), it removes it from the panel: the plugin replaces it.

**If you had `sticky-windows` installed** (the project's former name), the installer migrates it: it keeps your list of sticky applications (they move to *Applications* as always visible), and moves the panel backups; its panel icon is removed, like the Generic Monitor one.

## Usage

### The xfspaces menu

It opens with a click on the xfspaces icon, in the panel plugin or in the status tray. It is short, with what is used most at the top:

- **Pause xfspaces** (or **Resume xfspaces**).
- The commands for the current workspace: **Go to an empty workspace**, **Add a workspace after this one** and **Remove this workspace…** (only on an automatic workspace: see [Remove a workspace from the middle](#remove-a-workspace-from-the-middle)); then **Save this workspace and close its windows…** and **Restore**, with the saved ones in a submenu (see [Save a workspace for later](#save-a-workspace-for-later)).
- A checkbox per feature, to turn it on or off: **Application workspaces**, **Automatic workspaces**, **Per-workspace desktop icons**, **Per-workspace wallpapers** and **Per-workspace actions**.
- **Workspace shortcuts** and **Properties…**

Every change takes effect right away, without restarting anything. Hovering over the plugin's icon shows the status of each feature and each application's workspace.

The options of each feature (the wallpaper mode, the list of applications, the shared desktop icons…), plus the switcher's, are in **Properties**: at the end of the xfspaces menu (*Properties…*), right-click on the plugin → *Properties*, in the applications menu and XFCE's *Settings Manager* (*xfspaces Settings*), or with `xfspaces preferences`. The panel plugin is not needed: without it, only the *Switcher* tab is missing.

### The panel plugin

A workspace switcher like XFCE's *Workspace Switcher*: a click switches workspaces and the mouse wheel goes through them. Add it with `./install.sh --panel` or in *Panel → Add New Items… → xfspaces*. When added, it copies the settings of the XFCE switcher you already have, so it looks the same from the start.

On its left, the xfspaces icon (four workspaces, the active one filled) shows the status: in the color of the panel's text when active, dimmed when paused. It can be hidden in *Properties → Switcher*, except when you also hide the switcher: then the icon is the whole plugin.

### The icon in the status tray

The xfspaces icon can also go in the panel's status tray (the *Status Tray Plugin*, where the network and volume icons are), with or without the panel plugin. Turn it on in *Properties → xfspaces → Show the icon in the status tray* or with `xfspaces tray on`. A click opens the xfspaces menu and a middle click pauses or resumes xfspaces; the icon shows which (the active workspace filled, or four empty ones when paused). It is a small separate process (`xfspaces tray`) with its own Autostart entry, so it also starts with the session. It needs the package `gir1.2-ayatanaappindicator3-0.1`.

Both icons are independent: *Show the icon next to the switcher* (the plugin's) and *Show the icon in the status tray*.

The plugin's menu (right-click on the plugin; in the icons view, outside the icons) has, when you right-click a workspace, **Add a workspace after «NAME»**, **Remove «NAME»…** (only on an automatic workspace; see [Remove a workspace from the middle](#remove-a-workspace-from-the-middle)) and **Save «NAME» and close its windows…** (see [Save a workspace for later](#save-a-workspace-for-later)); they are also in the menu of each icon. It also has **Properties**, **Workspace shortcuts** (see below) and **Workspace settings…**, which opens *Properties → Workspaces* to add, remove, rename or reorder workspaces.

#### Views

Chosen in *Properties → Switcher → Appearance*:

| View | What it shows | Its own options |
|---|---|---|
| **Buttons** | A button with each workspace's name | Fixed or automatic width; on a vertical panel, horizontal or rotated text |
| **Miniatures** | Each workspace in miniature, with its windows; dragging a window to another miniature moves it to that workspace | The workspace name inside the miniature; its wallpaper |
| **Window icons** | One icon per application on each workspace, in the order they were opened; the active application is highlighted | See below |
| **Single button** | Only the active workspace | On click: go to the next one or show the list of workspaces |

In a deskbar panel (a wide vertical panel), the workspaces go one below the other, as in a vertical panel, across the full width and with horizontal text; the xfspaces icon goes on top, at its usual size. In a wide vertical panel it is not larger than 32 px either.

In the **icons** view:

- The size adapts to the number of applications and to the rows of icons that fit. On a horizontal panel they can all go **in a single row**: each workspace widens with its applications and the name goes on the left.
- So that the switcher does not change size (and move the rest of the panel) every time an application opens or closes, *Reserve space for icons* keeps room for that many icons on each workspace; it only grows when a workspace has more.
- The icons of **always visible** and **minimized** windows are shown by default and can be hidden (if not hidden, minimized ones are dimmed). Always visible ones go last in each workspace, after a faint line, with a corner marked at the bottom left (on icons of 16 pixels or more); hovering one says so. If they do not all fit, the last spot shows "+N".
- **Right-click on an icon** opens its window's menu (minimize, move to another workspace, close…) and, at the end, *Always open on this workspace*, *Always visible (on all workspaces)*, *Workspace shortcuts*, *Workspace settings…* and *Properties*. It can be turned off.
- **Dragging an icon** to another workspace moves its window. It can be turned off.
- It comes with 6 pixels of spacing between workspaces.

#### Common options

- **Show the workspace name** (miniatures and icons) and **the number** (with the name, alone, or on the buttons).
- **Text position** (miniatures and icons): *Inline* (over the miniature, or to the left of the icons), *Above*, *Below*, or *Automatic*: above if it fits in the panel height, inline on a thin panel; on a vertical panel, above.
- **Rows** of workspaces (columns on a vertical panel). If they do not fit —each needs 24 pixels for miniatures and icons and 20 for buttons—, those that fit are used and the dialog says so.
- **Spacing between workspaces:** padding on their sides, separate for the buttons and for the icons view. Miniatures have none: they are proportional to the screen.
- **Separators:** faint lines between the workspaces and at the edges of the plugin.
- **Mouse wheel** to switch workspaces, and whether after the last one it goes back to the first.
- **Mark workspaces with windows that need attention** (on by default): when a window on another workspace asks for attention (a new message, a finished download, a dialog that wants focus), its workspace shows a small dot in the theme's warning color, in the upper-right corner. In the icons view the dot goes on that application's icon; with a single button, on the button (and next to the workspace in its list). It disappears when you go to that workspace or the window stops asking. Windows that are always visible do not count.
- **Style** (separate tab): the system one or a custom one for the switcher (buttons, miniatures and icons), with background (with transparency), background with the mouse over (chosen, or computed so the text stays readable), font and text color, different for the active workspace and the others.

#### Names that do not fit

If a name does not fit (on a vertical panel, with a fixed width, in a miniature), the font gets smaller, the same on every workspace. If it still does not fit, it is shortened with "…"; and if that is unreadable (fewer than three letters) or the names cannot be told apart —like «Workspace 1», «Workspace 2»—, the number is shown. The full name appears on hover. With long names or names ending in a number, the dialog warns about it under *Show the workspace name*: short names that differ from the start, like HOME or WORK, read better.

#### Properties

| Tab | What it has |
|---|---|
| **Switcher** | The switcher (only with the panel plugin): showing it, the view and its options, the xfspaces icon next to it, and below, its colors and font |
| **Workspaces** | The list of your workspaces, automatic workspaces (and the name of new ones), the name on screen, full screen on its own workspace, remembering the active window of each workspace, and the saved workspaces (see below) |
| **Applications** | Application workspaces and open where launched (see below) |
| **Desktop** | Per-workspace desktop icons and, below, per-workspace wallpapers |
| **Actions** | What happens when you stay on each workspace (see below) |
| **Shortcuts** | The workspace keyboard shortcuts, and giving them to xfspaces (see below) |
| **xfspaces** | xfspaces active or paused, starting it with the session, and the xfspaces icon in the status tray; at the bottom, the version, the project's site and what it runs on |

### Application workspaces

| You want… | Do this |
|---|---|
| An app to open on a workspace | In the icons view, right-click on its icon → *Always open on this workspace*; or *Properties → Applications → Add*; or `xfspaces assign <app> <workspace>` |
| An app to open always visible (on all workspaces) | In the icons view, right-click on its icon → *Always visible (on all workspaces)* (it also sticks that window); or in *Properties → Applications*, *Always visible* instead of a workspace; or `xfspaces assign <app> always` |
| To change its workspace | *Properties → Applications*, or the same right-click on the other workspace |
| It to open again where you launch it | Uncheck that option, *Properties → Applications → Forget*, or `xfspaces assign forget <app>` |
| To see the list | Hover over the xfspaces icon, or `xfspaces assign list` |
| Only some windows of an app, by their title (a web app, a document) | *Properties → Applications*: the application and *With the title*; or `xfspaces assign <app> <workspace> --title <text>` (forget it with `xfspaces assign forget <app> --title <text>`) |

- **Always visible:** all new windows of the application open stuck.
- **A workspace:** only the application's first window is moved; the next ones stay where you open them (a second Firefox window on another workspace, for example). This can be changed in *Properties → Applications → Only the first window of each application*: unchecked, all new windows of those applications go to their workspace, even those you open on another one on purpose. The dialog asks for confirmation and leaves a warning.
- **The window menu does not count:** checking or unchecking *"Always on Visible Workspace"* in a window's menu applies only to that window. What is remembered is the *Applications* list.
- **At login:** if an application opened before the daemon, it is still moved to its workspace if its process started less than a minute ago. That way, restarting the daemon does not move the windows you already had.
- **By title:** a rule with a title applies to the application's windows whose title contains that text (upper or lower case does not matter), and comes before the rule of the whole application. The title often changes after the window opens (a browser sets it when the page loads), so it is watched for 15 seconds: if it starts to match during that time, the window goes to that rule's workspace. The application can also be given by the instance of its class: Chromium web apps have their own (`crx_…`).
- The workspace you are viewing does not change.

### Open where launched

Turn it on or off in *Properties → Applications* or with `xfspaces launch on|off`.

- It also works with a new window of an application that was already open (for example, Thunar from the menu), if you launch it from the panel, a menu or a launcher.
- It only acts if the window appears within a minute of launching the application.
- Only with its first window: if you then open another one (for example, Ctrl+N in Firefox) on the workspace you are on, it stays there.
- Applications that have their own workspace go to it.

### Workspace shortcuts

xfspaces reads the XFCE keyboard shortcuts (channel `xfce4-keyboard-shortcuts`) and shows those related to workspaces: those of the window manager (go to a workspace, the one above or on the left…, move the window, add or remove workspaces, always on visible workspace) and the commands that use workspaces (`wmctrl`, `xdotool`, `xfspaces`). Workspaces are shown with their name; shortcuts for workspaces that do not exist are counted but not listed.

They are in:

- the *Workspace shortcuts* submenu of the xfspaces menu, of the plugin's menu and of the menu of each icon (icons view), with the key on the right; clicking one opens the settings where it is changed;
- the *Shortcuts* tab of Properties, with buttons to the window manager shortcuts and the application shortcuts. There, under *xfspaces commands*, the shortcuts of `back`, `urgent`, `new` and `new --move` are set without going to XFCE's settings: *Change…* waits for the new key combination (it warns if another shortcut already uses it) and the trash button removes it;
- `xfspaces shortcuts`.

The others are changed in XFCE itself: *Settings → Window Manager → Keyboard*, or *Settings → Keyboard → Application Shortcuts* for commands. Either way, it is the same XFCE setting: what xfspaces sets also shows up there.

### Back to the previous workspace

`xfspaces back` goes to the workspace you were on before the current one, wherever it is: pressed again, it returns. It is meant for a keyboard shortcut. The easiest way: *Properties → Shortcuts → xfspaces commands → Change…*, or `xfspaces back --bind`, which uses the first free key of Super+Tab, Super+BackSpace, Super+Escape, Ctrl+Super+Tab and Alt+Super+Tab (XFCE uses Super+Tab by default to switch between the windows of an application); a key is taken if any window manager or application shortcut uses it, custom or default. By hand: in *Settings → Keyboard → Application Shortcuts → Add*, the command `xfspaces back` and a key. The shortcut then appears as *Back to the previous workspace* among the workspace shortcuts.

If the shortcut does nothing, `~/.local/bin` is probably not in your session's `PATH`: write the full path, `/home/you/.local/bin/xfspaces back` (XFCE does not expand `~` in shortcuts).

The previous workspace is noted by the daemon: it does not work while xfspaces is paused, and right after it starts there is none until you switch once.

### Going, moving and attention, like i3

Three commands for keyboard shortcuts:

| Command | What it does |
|---------|--------------|
| `xfspaces go WS` | Goes to a workspace (by name or number, or `next`, `prev`). **If you are already on it, back to the previous one** (i3's `workspace_auto_back_and_forth`): one key goes and comes back. |
| `xfspaces move WS --follow` | Moves the active window to a workspace **and goes with it**. Without `--follow`, it stays, as in XFCE. |
| `xfspaces urgent` | Goes to the window that asks for attention (the one marked with a dot in the switcher); if there are several, the one on top. |

To use the first two with the keys you already have, **xfspaces can take over XFCE's shortcuts**: in *Properties → Shortcuts*, *The shortcut of the workspace you are on takes you back to the previous one* turns each "go to workspace N" shortcut of the window manager into `xfspaces go N`, and *Moving the window with its shortcut takes you with it* turns "move the window to workspace N" (and to the next or previous one) into `xfspaces move N --follow`. Same keys; turning them off gives them back to the window manager as they were. If you have the window manager's shortcuts to add a workspace next to the current one or remove the current one, a third switch, *Adding a workspace next to the current one or removing the current one keeps what belongs to each workspace in order*, turns them into `xfspaces insert` and `xfspaces remove` (with the window manager's, the wallpapers, desktop icons, applications and actions of the following workspaces stay in their old place). Also `xfspaces shortcuts go on|off`, `xfspaces shortcuts move on|off` and `xfspaces shortcuts manage on|off`. "Go to the workspace on the left" and the like stay with the window manager.

For `urgent`, *Properties → Shortcuts → xfspaces commands → Change…*, or `xfspaces urgent --bind` (the first free one of Super+U, Ctrl+Super+U and Alt+Super+U).

### Per-workspace wallpapers

Turn them on or off in the xfspaces menu (*Per-workspace wallpapers*), and choose a mode in *Properties → Desktop* or with `xfspaces wallpaper`. Turning them on again from the menu keeps the mode they had.

| Mode | What happens with each new wallpaper from an external service | Command |
|---|---|---|
| **Off** | It is applied on all workspaces, as usual | `xfspaces wallpaper off` |
| **Per workspace** | It is applied on all of them, except the *fixed* workspaces, which keep their wallpaper | `xfspaces wallpaper per-workspace HOME` |
| **Interleaved** | It is applied on a single workspace, in turns: the 1st change on one, the 2nd on the next… | `xfspaces wallpaper interleave` (all) or `… interleave HOME WORK` |
| **Only the visible workspace** | It is applied only on the workspace you are viewing | `xfspaces wallpaper visible` |

Workspaces are given by name (as they appear in the panel) or by number, counting from 1.

In every mode your own changes are respected: if you change a workspace's wallpaper in *Settings → Desktop*, or use xfdesktop's automatic rotation on a workspace, xfspaces leaves them alone. So you can, for example, let Variety rotate on WORK and HOME rotate its own photo folder.

Details:

- When per-workspace wallpapers are turned on, xfspaces unchecks *"Apply to all workspaces"* in *Settings → Desktop*; without that, XFCE shows a single wallpaper on all of them.
- In interleaved mode, each workspace changes less often: with 2 workspaces and Variety every 10 minutes, each one changes every 20.
- In interleaved mode, Variety's *"Next"* button may change the wallpaper of a workspace you are not viewing. The *only the visible workspace* mode does not have that effect.
- Many services (Variety among them) delete the previous image when setting a new one. xfspaces keeps a copy of each wallpaper in use in `~/.local/share/xfspaces/wallpapers/`, so no workspace is left blank. Do not delete that folder while you use the feature.

### Per-workspace desktop icons

Turn them on in the xfspaces menu (*Per-workspace desktop icons*), in *Properties → Desktop* or with `xfspaces icons on`. The icons already on the desktop stay on the workspace you are on when turning it on; the other workspaces start empty.

From then on, each workspace has its own desktop: what you save, create or drag to the desktop stays on the workspace you are on.

| You want… | Do this |
|---|---|
| An icon on all workspaces | *Properties → Desktop → Desktop icons shared by all workspaces*, or `xfspaces icons share NAME` |
| It to belong only to the current workspace again | Uncheck it in that same list, or `xfspaces icons unshare NAME` |
| To see how many icons each workspace keeps | `xfspaces icons` |
| To have everything together again | Uncheck *Per-workspace desktop icons* in the xfspaces menu, or `xfspaces icons off`: all icons go back to the desktop |

Details:

- For the icons to show, in *Settings → Desktop → Icons* the icon type must be *"File/launcher icons"*.
- **Files are not copied or deleted: they are moved.** The icons of the other workspaces are kept in `~/.local/share/xfspaces/desktops/1`, `…/2`, etc. (one per workspace, numbered as in the panel). If you are looking for a file you cannot see, it is there.
- **An open file is not moved.** If you have a desktop document open (or a download in progress to it) and switch workspaces, it stays visible on all of them until you close it; on the next switch it goes back to its workspace.
- If two workspaces have a file with the same name and one of them is open, the other shows up as `name (2)`. A file is never overwritten.
- Each icon's position is kept.
- Hidden files (those starting with a dot) are not moved.
- If you remove a workspace, its icons go to the desktop of the workspace you are on.
- If you pause xfspaces, the desktop keeps the icons of the workspace you were on, and new ones are added to that workspace.

### Automatic workspaces

Turn them on in the xfspaces menu (*Automatic workspaces*), in *Properties → Workspaces* or with `xfspaces auto on`. The workspaces you have at that moment become the **fixed** ones (they are never added or removed).

From then on, the switcher shows a **"+"** after the last workspace. It is not a workspace: there is no empty workspace waiting at the end, so XFCE's own "next / previous workspace" shortcuts, the mouse wheel and any other tool never stop at an empty one.

- **Clicking the "+"** creates a workspace at the end and takes you there. **Dragging a window onto it** (miniatures and icons views) creates one and moves the window, without taking you.
- **When workspaces at the end are left empty** and you are not on them, they are removed after 3 seconds. The one you are viewing is never removed: a new one stays while you are on it, and goes away when you leave it empty.

| You want…                                 | Do this                                                     |
|-------------------------------------------|-------------------------------------------------------------|
| Change how many are fixed                 | In the list of *Properties → Workspaces*, *Make fixed* or *Make automatic*; or `xfspaces auto fixed N` |
| Change their names (AUTO 4 by default)    | *Properties → Workspaces → Name of the automatic ones*, or `xfspaces auto prefix TEXT`: with `NEW_`, NEW_4; without text, just the number |
| Go to a new workspace                     | Click the "+", the xfspaces menu → *Go to an empty workspace*, or `xfspaces new` |
| Take the active window to a new workspace | `xfspaces new --move` (for a keyboard shortcut)             |
| Stop                                      | Uncheck *Automatic workspaces* in the xfspaces menu, or `xfspaces auto off`: the workspaces you have stay |

Details:

- **A workspace counts as used** while it has windows (minimized ones too; not those always visible), its own desktop icons (with per-workspace desktop icons on) or an application launched from it that is still loading.
- **Only empty workspaces at the end are removed.** One left empty in between stays until the ones after it are empty too. That way no workspace changes its number, and its wallpaper, desktop icons and assigned applications stay where they were.
- **New workspaces are named "AUTO" and their number** ("AUTO 4", "AUTO 5"…), not "Workspace 4". The prefix is changed in *Properties → Workspaces*; empty, they are named with just their number ("4"). When you change the prefix, those named that way take the new one; those you renamed by hand keep their name. If you remove, add or reorder workspaces and an automatic one changes number, its name changes too (AUTO5 becomes AUTO4). In the switcher the "+" is narrow; with a single button, it goes next to it (and *+ New workspace* at the end of its list).
- **To add or remove workspaces by hand**, use the list in *Properties → Workspaces*, which works together with automatic workspaces. In XFCE's workspace settings, turn this off first: otherwise xfspaces adjusts them again within seconds.
- **A recreated workspace keeps its wallpaper** from the last time it existed, if it had one of its own (xfdesktop keeps it per number).
- `xfspaces new` also works without automatic workspaces: it goes to the last workspace if it is empty, or adds one. With them, it always uses one after the fixed ones.

### The active window of each workspace

X has a single stacking order for all workspaces: an always visible window you activate on one workspace stays on top on the others too, and xfwm4 leaves it the focus when you return. xfspaces remembers the last window you activated on each workspace and, when you return, if the focus is on an always visible window (or on none), gives it back to that window and brings it to the front. It does nothing if:

- xfwm4 already focused a window of that workspace (for example, the one you took with you when switching);
- the last thing you activated there was the always visible window itself;
- that window was closed, minimized or moved to another workspace.

It comes on; to turn it off, *Properties → Workspaces → Remember the active window of each workspace*.

### The workspace name on screen

When you switch workspaces, its name appears for a moment (0.7 seconds) in the middle of the monitor where the pointer is, with a dot for each workspace and the current one highlighted. It does not take clicks or focus. It comes on; it is turned off in *Properties → Workspaces → Show the workspace name on screen*.

### Full screen on its own workspace

With *Properties → Workspaces → Full screen windows go to their own workspace* (off by default), a window that goes full screen (a video, a game, a presentation) moves to an empty workspace at the end, and you go with it: the rest of your windows stay where they were. When it leaves full screen it returns to its workspace, and you with it if you were looking at it. If you close it while full screen, you go back to its workspace.

- If the last workspace is not empty, one is added at the end; when the window leaves, it is removed (with automatic workspaces, they take care of it).
- If the window was alone on its workspace, it stays there.
- Windows that were already full screen when the daemon started (say, after a reinstall) are not moved.

### Save a workspace for later

The applications of a workspace are noted and its windows closed, after asking for confirmation:

- the current workspace, from the xfspaces menu (*Save this workspace and close its windows…*) or with `xfspaces save`;
- any workspace, by right-clicking it in the switcher (*Save «NAME» and close its windows…*), with the *Save* button under the list of *Properties → Workspaces*, or with `xfspaces save WS`.

The option is disabled on a workspace without windows. Later, *Restore* in the xfspaces menu or `xfspaces restore NAME` opens them again on an empty workspace (with `--here`, on the current one) and takes you there; the saved entry is forgotten (with `--keep`, it stays).

**Saved workspaces** in *Properties → Workspaces* lists them, each with its date and applications (hovering one shows the workspace it came from and the title each window had). There you change the name of one with a click, restore it (*Restore*, on an empty workspace, or *Restore here*), or forget it with the trash button. With *Keep it* checked, it stays on the list after restoring it: a way to open the same applications again another time. The list updates itself if you save or restore from the menus or the terminal.


- **Only the applications are reopened**, not what they had open: a browser opens a new window, unless it restores its session itself. It is the same as relaunching them from the menu, on the same workspace.
- Each application is recognized by its `.desktop` (by the window's class, as panels do); one without a `.desktop` is reopened with the same command and folder as its process.
- One launch per window: two Thunar windows give two windows.
- Closing a window is like closing it yourself: an application with unsaved changes asks.
- `xfspaces saved` lists them; `xfspaces saved forget NAME` forgets one. They are kept in `~/.config/xfspaces/saved.json`. The name is the workspace's (or `--name NAME`); `--keep-open` saves without closing.

### Your workspaces (the list)

*Properties → Workspaces → Your workspaces* replaces XFCE's workspace settings (*Settings → Workspaces*), which only add or remove at the end and do not reorder:

- **Each row** shows the number and the name, which you change with a click, and below it what it has: windows, applications that open there, fixed wallpaper, desktop icons and actions.
- **The buttons** add one after the selected one, remove it (with confirmation), move it up and down, or save it for later and close its windows (see [Save a workspace for later](#save-a-workspace-for-later)). You can also drag it by its handle. Each one carries what is its own, as explained below.
- **With automatic workspaces,** the fixed ones are at the top and the automatic ones below a line, without buttons: they come and go on their own. *Make fixed* (on an automatic one) and *Make automatic* (on the last fixed one) change where the line goes.
- **The list updates itself** if you change something from the switcher, the menu, the terminal or XFCE's settings.
- *XFCE options…* opens XFCE's settings, for the margins.

### Remove a workspace from the middle

From the list in *Properties → Workspaces*, the xfspaces menu (*Remove this workspace…*), by right-clicking it in the switcher (*Remove «NAME»…*) or with `xfspaces remove` (the current one) or `xfspaces remove WS`. It always asks for confirmation, except from the terminal. XFCE only removes the last workspace; xfspaces removes any.

The xfspaces menu and the switcher only remove an **automatic** workspace: on a fixed one (or with automatic workspaces off, when all of them are fixed), the option is disabled, so that a click does not remove a workspace you set up. Those are removed from the list in *Properties → Workspaces* or with `xfspaces remove`.

What happens when one is removed:

- **Its windows and desktop icons** go to the workspace before it (after it, if it is the first), and you go there if you were on it.
- **The workspaces after it move up one place** with everything xfspaces and XFCE keep by number: their windows, names, wallpapers, desktop icons, assigned applications, actions and fixed or interleaved wallpapers. With automatic workspaces, if it was a fixed one, there is one fixed less.
- **Its own name, wallpaper and actions are lost.** Applications assigned to it now open on the one that received its windows.
- **Shortcuts are by number:** "go to workspace 3" then goes to the one that is third.
- xfspaces pauses for a moment while doing it (so that nothing reacts to the halfway changes) and starts again. If it is cut off halfway (the session closes, the computer turns off), it is finished the next time xfspaces starts: the plan is kept in `~/.local/state/xfspaces/renumber.json`.

**Adding a workspace in the middle** works the same way: *Add a workspace after this one* in the xfspaces menu, *Add a workspace after «NAME»* when right-clicking one in the switcher, `xfspaces insert` (after the current one) or `xfspaces insert WS`. The new workspace is empty and is named with its number; the ones after it move down one place with everything that is theirs. With automatic workspaces, if it is added among the fixed ones or right after the last one, there is one fixed more.

### Reorder workspaces

**Drag a workspace in the switcher** to the place of another one: the button (buttons view), or the miniature from a spot without windows (miniatures and icons views; dragging a window still moves the window). The workspace takes that place and the ones in between move one place, each with all that is its own: windows, name, wallpaper, desktop icons, assigned applications and actions. While dragging a button, the one where it will go is highlighted; dropping it on the "+" takes it to the end. Also `xfspaces reorder WS POSITION` (POSITION counting from 1).

As when removing one, xfspaces pauses for a moment while doing it, resumes an interrupted change, and shortcuts like "go to workspace 3" then go to the one that is third. With automatic workspaces, the fixed ones are always the first N: moving one after them makes it automatic, and the one that takes its place becomes fixed.

### Workspace actions

In *Properties → Actions*, choose a workspace and what happens when you stay on it:

| Action | On entering | On leaving |
|--------|-------------|------------|
| **Do not disturb** | Notifications are not shown (they stay in the notification log) | Back to how it was |
| **Pause music and videos** | Players that support MPRIS (Spotify, VLC, the browser…) pause | Those xfspaces paused resume, if you did not touch them |
| **Keyboard layout** | Its code, like `us`, `es` or `us(intl)` with a variant | Back to how it was |
| **Audio output** | The one you choose (if it is connected: say, headphones) | Back to how it was |
| **Your own commands** | The *On entering* command | The *On leaving* command |

Each one needs a program; if it is missing, the action is disabled in Properties and says what is needed:

| Action | Needs |
|--------|-------|
| Do not disturb | xfce4-notifyd (XFCE's notifications) |
| Keyboard layout | `setxkbmap` |
| Audio output | `pactl` (PulseAudio, or PipeWire with pipewire-pulse) or `wpctl` (PipeWire with WirePlumber) |
| Pause music, your own commands | Nothing else |

Details:

- **With automatic workspaces, only the fixed ones have actions.** The automatic ones come and go, and their number does not identify anything: Properties only lists the fixed ones, and actions saved for a workspace that is no longer fixed are kept but not applied (`xfspaces actions` marks them as inactive). Without automatic workspaces, all of them can have actions.
- **They apply when you stay**: half a second after arriving. Going through several workspaces in a row (with the mouse wheel) triggers nothing on the ones you pass.
- **What you change yourself is respected.** If, while on the workspace, you switch the layout, the audio output or do not disturb by hand, xfspaces does not undo it on leaving.
- When going from one workspace with do not disturb (or a layout) to another that has it too, it stays; the original state comes back when you reach one without it.
- **Pausing xfspaces** (or turning actions off) also puts everything back. The original state is kept in `$XDG_RUNTIME_DIR/xfspaces-actions.json`, so a restarted daemon still knows it.
- At login, those of the workspace you start on are applied (with its *On entering* command).
- **Your own commands** run with `sh`, from your home folder, without waiting for them. They receive `XFSPACES_WORKSPACE` and `XFSPACES_WORKSPACE_NAME` (the workspace the command belongs to), `XFSPACES_EVENT` (`enter` or `leave`), and `XFSPACES_FROM`, `XFSPACES_TO` with their `_NAME` (numbers counting from 1). If one fails, the xfspaces log says so. xfspaces cannot undo what they do: put that in *On leaving*. For example, `nmcli connection up work-vpn` on entering and `nmcli connection down work-vpn` on leaving.
- `xfspaces actions` lists them; `xfspaces actions on|off` turns them on or off.

### Turning xfspaces on or off

- **Permanently:** *Properties → xfspaces → Start xfspaces when logging in*, `xfspaces autostart on|off`, or the **"xfspaces"** checkbox in *Settings → Session and Startup → Application Autostart* (all three are the same setting). The change takes effect from the next login. Without it, xfspaces starts paused: the panel plugin still works as a switcher, and *Resume xfspaces* in the xfspaces menu starts the rest.
- **Only in this session:** *Pause xfspaces* in the xfspaces menu, the *Pause* / *Resume* button in *Properties → xfspaces* (which also says whether xfspaces is active), a middle click on the tray icon, or `xfspaces stop` and `xfspaces start`. Paused, windows are not moved to their workspace and wallpapers, desktop icons, actions and automatic workspaces do not change; the switcher keeps working.
- **One feature:** with its checkbox in the xfspaces menu, in Properties, or with `xfspaces assign on|off`, `xfspaces launch on|off`, `xfspaces wallpaper off`, `xfspaces icons on|off`, `xfspaces auto on|off` and `xfspaces actions on|off`. *Open where launched* is only in *Properties → Applications* and the command.

### Commands

```
xfspaces status                          status of the daemon and each feature
xfspaces start | stop | toggle           control the daemon in this session
xfspaces daemon                          run the daemon in the foreground (useful for debugging)
xfspaces autostart [on | off]            start xfspaces with the session or not
xfspaces menu                            open the xfspaces menu
xfspaces tray on | off                   show / hide the icon in the panel's status tray
xfspaces preferences                     open the options in a dialog
xfspaces back                            go back to the previous workspace
xfspaces back --bind                     give it a keyboard shortcut (the first free key)
xfspaces --version                       show the version

xfspaces assign on | off                 turn application workspaces on / off
xfspaces assign list                     show the applications and their workspace
xfspaces assign APP WS                   APP always opens on WS
xfspaces assign APP always               APP always opens visible (on all workspaces)
xfspaces assign forget APP               APP opens where it is launched
xfspaces assign APP WS --title TEXT      only the windows of APP whose title contains TEXT

xfspaces launch on | off                 turn opening each application where launched on / off

xfspaces wallpaper                       show the wallpaper mode
xfspaces wallpaper off                   turn per-workspace wallpapers off
xfspaces wallpaper per-workspace [WS…]   the given WS keep their wallpaper
xfspaces wallpaper interleave [WS…]      in turns among the WS (or all)
xfspaces wallpaper visible               only on the visible workspace

xfspaces icons                           status of per-workspace desktop icons
xfspaces icons on | off                  turn on / off (off gathers them all)
xfspaces icons share NAME                NAME is shown on all workspaces
xfspaces icons unshare NAME              NAME belongs to the current workspace again

xfspaces auto                            automatic workspaces status
xfspaces auto on | off                   turn automatic workspaces on / off
xfspaces auto fixed N                    the first N workspaces are fixed
xfspaces new [--move]                    go to an empty workspace (with --move, taking the active window)

xfspaces go WS | next | prev             go to a workspace (if you are on it, back to the previous one)
xfspaces move WS | next | prev [--follow]  move the active window (with --follow, go with it)
xfspaces urgent [--bind]                 go to the window that needs attention

xfspaces save [WS] [--name NAME] [--keep-open]  save a workspace's applications and close its windows
xfspaces saved                           show the saved workspaces
xfspaces saved forget NAME               forget one
xfspaces restore NAME [--here] [--keep]  open its applications again on an empty workspace

xfspaces remove [WS]                     remove a workspace (the current one) from anywhere in the list
xfspaces insert [WS]                     add an empty workspace after one (the current one)
xfspaces reorder WS POSITION             move a workspace to another place (also by dragging it in the switcher)

xfspaces actions                         show the actions of each workspace
xfspaces actions on | off                turn workspace actions on / off

xfspaces shortcuts                       show the XFCE keyboard shortcuts related to workspaces
```

## How it works

- **Application workspaces:** the daemon uses libwnck to watch the windows. When a normal window of an application in the list appears (by its X11 class, `WM_CLASS`, stored in `~/.config/xfspaces/assign.json`), it sticks it or, if it is that application's only window, moves it to its workspace. Sticky windows from earlier versions (`sticky.json`) move to that list on their own as always visible; a backup is left, `sticky.json.migrado`.
- **Open where launched:** the daemon notes which workspace you were on at each moment, and listens to the startup notifications the panel, menus and launchers send when opening an application (`_NET_STARTUP_INFO`, with its ID, its program, its `.desktop` and sometimes its workspace). When a window appears, it finds out when and from where its application was launched, in order: by its startup ID (`_NET_STARTUP_ID`), if its notification arrived or it carries the launch time; by a recent notification of the same application (its window class, its `.desktop`'s or its program), even if the window carries no ID; or by the time its process started (`_NET_WM_PID`). If at that moment you were on another workspace, or the notification asked for another one, it moves it there.
- **Back to the previous workspace:** the daemon notes the last workspace other than the current one in `$XDG_RUNTIME_DIR/xfspaces-previous.json`; `xfspaces back` reads it and switches there with libwnck.
- **Removing a workspace (renumbering):** a map gives each old workspace number its new one (the removed one shares the number of the one receiving it). xfspaces first computes the end result of everything kept by number and saves it as a plan, and then applies it step by step (wallpapers in `xfce4-desktop`, windows, the count, names in `xfwm4`, the icon folders and its own files), saving its progress; each step leaves the final result and can be repeated, so an interrupted change is resumed. The icon folders first move to temporary names and then to their place, so that no two get mixed up. Reordering uses the same module, with a map where no workspace is removed; the panel plugin runs `xfspaces reorder` when a workspace is dropped.
- **Name on screen:** a GTK popup window (without focus, with an empty input shape so clicks go through), with transparency if there is a compositor.
- **Full screen:** the daemon watches each window's state (`_NET_WM_STATE_FULLSCREEN`, through libwnck); 300 ms after it goes full screen (some applications pass through it when opening), it moves it with `_NET_WM_DESKTOP` and notes where it came from.
- **Go, move, urgent:** short commands with libwnck. Taking over the shortcuts rewrites `xfce4-keyboard-shortcuts`: it removes `/xfwm4/custom/<keys>` and creates `/commands/custom/<keys>`, and the reverse.
- **Save for later:** `saved.json` stores, per window, its `.desktop` id (matched by `StartupWMClass` or its name) or the command line and working folder of its process (`/proc`). Restoring launches those with a `.desktop` with a startup notification for the target workspace, so "open where launched" also applies; the others open on the workspace you are on (the target).
- **Workspace actions:** half a second after a workspace switch (if it is still the active one), the daemon runs the *On leaving* command of the previous one, sets do not disturb (`/do-not-disturb` in the `xfce4-notifyd` xfconf channel), the layout (`setxkbmap`), the audio output (`pactl set-default-sink`, or `wpctl set-default` with the node's ID, looked up by its `node.name`) and pauses or resumes players (MPRIS over D-Bus), and runs the *On entering* command. Before changing something it notes how it was, and on restoring it only does so if it is still as xfspaces left it.
- **Active window of each workspace:** the daemon notes, per workspace, the last active window (`_NET_ACTIVE_WINDOW`, through libwnck). 60 ms after a workspace switch, if the active window is always visible or there is none, it activates the noted one with the X server time, which focuses it and raises it.
- **Attention notices:** the panel plugin asks libwnck which windows need attention (`_NET_WM_STATE_DEMANDS_ATTENTION` or the urgency hint in `WM_HINTS`) and redraws when that changes.
- **Automatic workspaces:** the daemon watches the windows with libwnck and, when something changes, computes how many workspaces there should be (the fixed ones, or up to the last used one or the one you are on) and changes the count with libwnck (`_NET_NUMBER_OF_DESKTOPS`), which xfwm4 obeys. It adds at once and removes after a delay. While they are on, it writes how many are fixed to `$XDG_RUNTIME_DIR/xfspaces-auto`, which the panel plugin reads to show the "+". The "+" is not a workspace: the plugin creates one when it is used (`_NET_NUMBER_OF_DESKTOPS`) and, once xfwm4 has it, goes there or moves the dragged window.
- **Wallpapers:** the daemon listens to xfconf changes (channel `xfce4-desktop`). A change that touches a single workspace is deliberate and respected. A change that touches several workspaces at once comes from an external service: it is applied where the mode says and undone on the rest, within milliseconds, before XFCE gets to draw it.
- **Icons:** when you switch workspaces, the daemon moves the desktop files to the folder of the workspace you leave and brings back those of the one you enter. It is a rename within the same disk: nothing is copied, it takes about 40 ms and xfdesktop draws the new icons together with the new wallpaper, without flicker. Before each step it saves its progress to disk, to finish an interrupted switch (for example, if the computer is turned off) the next time it starts.

It does not modify xfwm4, xfdesktop or any system file. The settings are in `~/.config/xfspaces/` (`features.json`, `assign.json`, `wallpaper.json`, `icons.json`, `auto.json`, `actions.json`, `saved.json`).

## Limitations

- **The workspace and "always visible" are chosen per application, or per window title.** If Firefox is set as always visible, all its new windows open stuck, except those that match a rule with a title.
- **Applications are recognized by their X11 class**, and windows that share it (for example, several web apps of the same browser) are told apart by their title. A title that changes more than 15 seconds after the window opens is not seen.
- **Open where launched needs to know when the application was launched.** If an application that was already open opens a new window without a startup ID and you did not launch it from the panel, a menu or a launcher (for example, from a terminal), it cannot be known and the window stays where it opens. In Flatpak, the process that reports the window is not the real one.
- **Only normal windows.** Dialogs, the panel and the desktop are not touched.
- **A service that changes the wallpaper of a single workspace** is taken as a deliberate change and always respected.
- **Icons are split by moving real files.** A program that stores a path to a desktop file (for example, "recent documents") will not find it while you are on another workspace.
- **The `~/.local/share/xfspaces/desktops` folder must be on the same disk as the desktop**; otherwise xfspaces does not turn per-workspace desktop icons on.
- **Automatic workspaces are only added and removed at the end.** Unlike GNOME, an empty workspace in between is not removed while there are used ones after it.
- **X11 only.** It does not work in a Wayland session.

## Code

- [bin/xfspaces](bin/xfspaces): the program. It runs the `xfspaces` package, from `~/.local/lib/xfspaces` once installed or from this folder.
- [xfspaces/](xfspaces/): the package (Python), one module per topic:
  - `paths.py` (where each file is), `settings.py` (the settings files), `describe.py` (the state in words), `i18n.py`;
  - one module per feature that is not only the daemon: `wallpaper.py`, `icons.py`, `renumber.py` (removing and reordering workspaces), `saved.py`, `shortcuts.py`, `system.py` (what workspace actions change: do not disturb, keyboard, audio, players);
  - `x11.py` (libwnck and libX11), `xfconf.py`, `process.py` (the daemon process);
  - [daemon/](xfspaces/daemon/): one class per feature, which connects its own signals; [commands/](xfspaces/commands/): the command line; [preferences/](xfspaces/preferences/): the Properties dialog, one module per tab; `menu.py`: the xfspaces menu; `tray.py`: the icon in the status tray.
- [panel-plugin/](panel-plugin/): the panel plugin (C). `xfspaces-plugin.h` has what the files share; each `.c` file starts by saying what it does, and [meson.build](meson.build) lists them.
- [icons/](icons/): the xfspaces icon, in color and symbolic (the one in the panel), and the symbolic one for paused (status tray).
- [data/](data/): the launcher of *xfspaces Settings* and the Autostart entry of the package.
- [debian/](debian/): the .deb package. [meson.build](meson.build) installs everything (the program too, with the `program` option, which install.sh turns off); `tools/build-deb.sh` builds it.

## Translations

The interface (the menu, the Properties dialog, the panel plugin and the command line messages) is written in English and translated with gettext. The translations are in [po/](po/) (`es.po`: Spanish); the installer and the plugin build compile them into `~/.local/share/locale`, and xfspaces uses the one that matches your desktop language (`LANG`, `LANGUAGE`).

- **Update the catalog** after changing texts in the code: `po/update-pot.sh`. It regenerates `po/xfspaces.pot` from the program (Python) and the plugin (C) and merges it into each `.po`.
- **Add a language:** `msginit -i po/xfspaces.pot -o po/LANG.po -l LANG`, translate it, and add `LANG` to `po/LINGUAS`.
- **Try another language:** for example `LANGUAGE=en xfspaces status`.

## Versions

The version is in [VERSION](VERSION) and the changes in [CHANGELOG.md](CHANGELOG.md), under *Unreleased* until the next version. To release one, `tools/bump-version.sh 0.2` changes it everywhere (the file, the program, the translation catalog) and moves the *Unreleased* changes to the new version, and adds the version to `debian/changelog`; then commit and create the tag (`git tag -a v0.2`). Pushing the tag (`git push origin v0.2`) makes GitHub build the .deb and publish it in a [Release](https://github.com/rod-farias/xfspaces/releases), with the notes of that version from the CHANGELOG ([release.yml](.github/workflows/release.yml)).

## Tests

In [tests/](tests/) (their messages are in Spanish):

- `test-wallpaper.sh`: the wallpaper modes on a test xfconf channel (it does not touch your wallpaper).
- `test-assign.py`: application workspaces and always visible applications, with an isolated daemon and its own windows (also that a window's menu does not change the list, and the `sticky.json` migration).
- `test-icons.py`: per-workspace desktop icons on a fake desktop, with the class directly and with the full daemon (it does not touch your desktop).
- `menu-test.py`: the xfspaces menu with simulated keyboard and mouse: closing it, and the checkbox of each feature (with an isolated configuration).
- `test-tray.py`: the icon in the status tray, with an isolated configuration and daemon, through D-Bus as the tray sees it (icon, menu, clicks, turning it off). A second xfspaces icon appears in the tray during the test.
- `test-tray-restart.py`: the tray icon when the tray goes away and comes back (as when the panel restarts) and when it starts before the tray, on a private D-Bus with a fake tray: no old-style (XEmbed) icon appears and the icon registers again. Your tray is not touched.
- `test-launch.py`: open where launched, with an isolated daemon and its own windows, also launched from a `.desktop` as from a menu. **It switches workspaces** for a few seconds and at the end goes back to the original one.
- `test-back.py`: `xfspaces back`, with an isolated daemon. **It switches workspaces** for a moment and at the end goes back to the original one.
- `test-actions.py`: workspace actions, with an isolated daemon that touches nothing of yours: do not disturb goes to a test xfconf channel, the layout to a fake `setxkbmap`, the audio output to a fake `pactl` and `wpctl`, and the music to a fake player (your players are not paused). It also checks that, without those programs, their actions are not applied. **It switches workspaces** a few times and at the end goes back to the original one.
- `test-go.py`: `xfspaces go`, `move` and `urgent` with an isolated daemon and its own windows, and taking over the shortcuts on a test xfconf channel (your shortcuts are not touched). **It switches workspaces** for a few seconds and at the end goes back to the original one.
- `test-remove.py`: removing a workspace from the middle. It adds three workspaces at the end with test windows, wallpapers on a test xfconf channel, fake icon folders and isolated settings, and removes the middle one; the change is cut off on purpose halfway and resumed by the isolated daemon. Your workspaces are not touched; your daemon is paused during the test and started again at the end.
- `test-insert.py`: adding a workspace in the middle, the same way as `test-remove.py` (three workspaces added at the end, a new one inserted after the first of them, cut off halfway and resumed). Your workspaces are not touched.
- `test-reorder.py`: reordering workspaces, the same way as `test-remove.py` (three workspaces added at the end, the last one moved to the place of the first). Your workspaces are not touched.
- `test-workspace-list.py`: the list in *Properties → Workspaces*, on the real desktop (three workspaces added at the end): renaming, moving up, adding, removing and reordering from the list, and, with automatic workspaces, the line between fixed and automatic ones and *Make fixed* / *Make automatic*. Your workspaces are not touched.
- `test-shortcuts.py`: setting, changing and removing the shortcuts of xfspaces commands, from the code and from Properties (with synthetic GTK key events), on a test xfconf channel (your shortcuts are not touched).
- `test-fullscreen.py`: full screen on its own workspace, with an isolated daemon and its own windows. **It adds and removes a workspace at the end.** Your daemon is paused during the test and started again at the end, which leaves the count of workspaces, their names and the active one as they were.
- `test-save.py`: saving and restoring a workspace, with its own windows (a test `.desktop` in its own `XDG_DATA_HOME`, and one recognized by its command). It works on the last workspace if it is empty, or on a new one at the end that it removes afterwards. Your daemon is paused during the test and started again at the end.
- `test-focus.py`: the active window of each workspace, with an isolated daemon and two test windows (a normal one and an always visible one). **It switches workspaces** a few times and at the end goes back to the original one. Your daemon is paused during the test (it also remembers the active window) and started again at the end.
- `test-auto.py`: automatic workspaces, with an isolated daemon and its own windows. **It adds and removes workspaces at the end** for about half a minute. Your daemon is paused during the test and started again at the end, which leaves the count of workspaces, their names and the active one as they were.
- `test-attention.py`: the attention notices on your real panel: a test window on the next workspace asks for attention, and each panel is captured before, with and after the notice. It does not switch workspaces.
- `visual-test.sh`: records the screen while Variety changes the wallpaper and looks for flashes. **It changes your real wallpaper** during the test and at the end asks Variety to put the original image back.
- `visual-icons.sh`: records the screen while switching workspaces with test icons and measures how long they take to change. Your desktop files are not moved, but **it switches workspaces and hides your windows** for a few seconds.

The tests in [tests/unit/](tests/unit/) need no desktop: they check the renumbering plans, the settings, the application rules, taking over the shortcuts, that the commands do not fail without a display, and that no function hides the translation function `_()` behind a parameter of the same name, all on temporary folders.

```sh
python3 -m unittest discover -s tests/unit
po/update-pot.sh --check     # every text of the program is translated
```

On GitHub, [continuous integration](.github/workflows/ci.yml) runs them on each push, together with the lint (pyflakes, pycodestyle, isort), the build of the panel plugin with warnings as errors, the translation check and building the .deb package.

## Uninstalling

**The .deb package:** first, if you use per-workspace desktop icons, gather them on the desktop with `xfspaces icons off` (the package is removed for every user, and does not do it for you); then

```sh
sudo apt remove xfspaces
```

**install.sh:**

```sh
./install.sh --remove
```

First it brings the icons of all workspaces back to the desktop. Then it removes the program, the translations, the Autostart entry, the icon and the panel plugin. The settings (`~/.config/xfspaces/`) and the wallpaper copies (`~/.local/share/xfspaces/`) are kept: if a workspace uses one of those copies, deleting them would leave it blank.

## Troubleshooting

- **The daemon does not seem to work:** check `xfspaces status`. To see what it does, stop it and run it in the foreground with `xfspaces stop && xfspaces daemon`: it shows each window it moves to its workspace or sticks, and each wallpaper it accepts or undoes. When it starts from Autostart, its messages go to `~/.xsession-errors`.
- **A workspace was left with a blank wallpaper:** the image was deleted and there was no copy (for example, if you deleted `~/.local/share/xfspaces/`). Choose another wallpaper for that workspace in *Settings → Desktop* or ask your service for the next image.
- **A desktop file is missing:** it probably belongs to another workspace. Look for it in `~/.local/share/xfspaces/desktops/` or run `xfspaces icons off` to gather all icons on the desktop.
- **The panel disappeared after installing:** run `xfce4-panel &` in a normal terminal. To go back to the previous settings, use the backup `~/.config/xfspaces/panel-backup-*.txt` or simply `./install.sh --remove`.
- **The installer says the panel did not close:** the panel probably has a dialog open (for example, "Unable to load the plugin"). Answer the dialog and run the installer again.
- **Installing from the VS Code terminal (snap):** the installer already runs the panel commands with the XFCE session environment. Still, if something fails, run `./install.sh` from a normal XFCE terminal.
