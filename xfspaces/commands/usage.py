"""El texto de ayuda de la línea de comandos."""
import sys

from ..i18n import _

USAGE = _("""xfspaces: workspace improvements for XFCE.

Application workspaces
    An application always opens on its workspace, even if you launch it from
    another one or it starts on its own at login (usually only its first
    window: the next ones stay where you open them), or always visible, on
    all workspaces (all its windows).

Open where launched
    If you launch an application and switch workspaces while it loads, its
    window opens on the workspace where you launched it.
    If the application moves its new window to another workspace right
    away (Firefox restoring its session), it comes back.

Per-workspace wallpapers
    Wallpaper services (Variety, WallpaperDownloader, scripts...) put the same
    image on every workspace. xfspaces decides where each new wallpaper is
    applied: on some workspaces, in turns, or only on the visible one.

Per-workspace desktop icons
    Each workspace shows its own files on the desktop. When you switch
    workspaces, xfspaces stores the icons of the one you leave and brings
    back those of the other.

Automatic workspaces
    The "+" of the switcher (or xfspaces new) creates a workspace at the end,
    and the empty ones at the end are removed when you leave them.

Workspace actions
    When you stay on a workspace: do not disturb, a keyboard layout, an audio
    output, pause the music, or your own commands on entering and leaving.
    All but the commands go back to how they were when you leave.

Usage:
    xfspaces start | stop | toggle | status   control the daemon in this session
    xfspaces doctor                           check what may keep xfspaces from
                                              working, and how to fix it
    xfspaces daemon                           run the daemon (Autostart)
    xfspaces autostart [on | off]             start xfspaces with the session or
                                              not (the Autostart entry)
    xfspaces menu                             show the menu (panel click)
    xfspaces tooltip                          show the status as text (panel
                                              plugin tooltip)
    xfspaces tray on | off                    show / hide the xfspaces icon in the
                                              panel's status tray
    xfspaces tray                             run that icon (Autostart)
    xfspaces preferences                      show the options in a dialog
                                              (panel plugin Properties)
    xfspaces back                             go back to the previous workspace
                                              (for a keyboard shortcut)
    xfspaces back --bind                      give it a keyboard shortcut (the
                                              first free one of Super+Tab,
                                              Super+BackSpace, Super+Escape...)

    xfspaces assign on | off                  turn application workspaces
                                              on / off
    xfspaces assign list                      show the applications and their workspace
    xfspaces assign APP WS                    APP always opens on WS
    xfspaces assign APP always                APP always opens visible (on
                                              all workspaces)
    xfspaces assign forget APP                APP opens where it is launched
    xfspaces assign APP WS --title TEXT       only the windows of APP whose title
                                              contains TEXT (before the rule of
                                              APP); also with always
    xfspaces assign forget APP --title TEXT   forget that rule

    xfspaces launch on | off                  turn opening each application
                                              where launched on / off
    xfspaces launch keep on | off             bring back new windows that their
                                              application moves on / off

    xfspaces wallpaper                        show the wallpaper mode
    xfspaces wallpaper off                    turn per-workspace wallpapers off
    xfspaces wallpaper per-workspace [WS...]  the given WS keep their wallpaper
    xfspaces wallpaper interleave [WS...]     in turns among the WS (or all)
    xfspaces wallpaper visible                only on the visible workspace

    xfspaces icons                            show the desktop icons status
    xfspaces icons on | off                   turn on / off (off gathers them all)
    xfspaces icons share NAME                 NAME is shown on all workspaces
    xfspaces icons unshare NAME               NAME belongs to the current workspace again

    xfspaces auto                             show the automatic workspaces status
    xfspaces auto on | off                    turn automatic workspaces on / off
                                              (a new one with "+")
    xfspaces auto fixed N                     the first N workspaces are fixed
    xfspaces auto prefix [TEXT]               name the automatic ones TEXT and
                                              their number (AUTO4); without
                                              TEXT, just the number
    xfspaces new [--move]                     go to an empty workspace (with
                                              --move, taking the active window)
    xfspaces remove [WS]                      remove a workspace (the current one),
                                              from anywhere in the list: its
                                              windows go to the one before it
    xfspaces remove --undo                    bring back the last one removed, with
                                              all that was its own
    xfspaces insert [WS]                      add a workspace after the current one
                                              (or WS), with what is after it in order
    xfspaces reorder WS POSITION              move a workspace to another place
                                              (POSITION from 1), with all that is
                                              its own; also by dragging it in the
                                              switcher
    xfspaces go WS | next | prev              go to a workspace (if you are on it,
                                              back to the previous one)
    xfspaces move WS | next | prev [--follow] move the active window (with
                                              --follow, go with it)
    xfspaces urgent [--bind]                  go to the window that needs
                                              attention (--bind: give it a
                                              keyboard shortcut)

    xfspaces save [WS] [--name NAME] [--keep-open]
                                              save a workspace's applications
                                              and close its windows
    xfspaces saved                            show the saved workspaces
    xfspaces saved forget NAME                forget a saved workspace
    xfspaces restore NAME [--here] [--keep]   open its applications again, on
                                              an empty workspace (or this one)

    xfspaces actions                          show the actions of each workspace
    xfspaces actions on | off                 turn workspace actions on / off
                                              (they are set in Properties)

    xfspaces export FILE                      save all the settings of xfspaces to a
                                              file
    xfspaces import FILE                      replace the settings with those of that
                                              file (the previous ones are kept)

    xfspaces shortcuts                        show the XFCE keyboard shortcuts
                                              related to workspaces
    xfspaces shortcuts go | move on | off     give the shortcuts of going to a
                                              workspace / moving the window to
                                              xfspaces go / move --follow (or back)
    xfspaces shortcuts manage on | off        give the shortcuts of adding a workspace
                                              next to the current one / removing the
                                              current one to xfspaces insert / remove
                                              (or back)
    xfspaces --version                        show the version

WS is a workspace name (e.g. HOME) or its number counting from 1.
""")


def usage_error():
    """Muestra la ayuda en stderr; devuelve el código de un uso incorrecto."""
    print(USAGE.strip(), file=sys.stderr)
    return 2
