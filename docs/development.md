# xfspaces: development

**English** | [Español](development.es.md)

The code, translations, versions and tests. For using xfspaces, see the [guide](guide.md).

## Code

- [bin/xfspaces](../bin/xfspaces): the program. It runs the `xfspaces` package, from `~/.local/lib/xfspaces` once installed or from this folder.
- [xfspaces/](../xfspaces/): the package (Python), one module per topic:
  - `paths.py` (where each file is), `settings.py` (the settings files), `describe.py` (the state in words), `i18n.py`;
  - one module per feature that is not only the daemon: `wallpaper.py`, `icons.py`, `renumber.py` (removing and reordering workspaces), `saved.py`, `shortcuts.py`, `system.py` (what workspace actions change: do not disturb, keyboard, audio, players);
  - `x11.py` (libwnck and libX11), `xfconf.py`, `process.py` (the daemon process);
  - [daemon/](../xfspaces/daemon/): one class per feature, which connects its own signals; [commands/](../xfspaces/commands/): the command line; [preferences/](../xfspaces/preferences/): the Properties dialog, one module per tab; `menu.py`: the xfspaces menu; `tray.py`: the icon in the status tray.
- [panel-plugin/](../panel-plugin/): the panel plugin (C). `xfspaces-plugin.h` has what the files share; each `.c` file starts by saying what it does, and [meson.build](../meson.build) lists them.
- [icons/](../icons/): the xfspaces icon, in color and symbolic (the one in the panel), and the symbolic one for paused (status tray).
- [data/](../data/): the launcher of *xfspaces Settings* and the Autostart entry of the package.
- [debian/](../debian/): the .deb package. [meson.build](../meson.build) installs everything (the program too, with the `program` option, which install.sh turns off); `tools/build-deb.sh` builds it.

## Translations

The interface (the menu, the Properties dialog, the panel plugin and the command line messages) is written in English and translated with gettext. The translations are in [po/](../po/) (`es.po`: Spanish); the installer and the plugin build compile them into `~/.local/share/locale`, and xfspaces uses the one that matches your desktop language (`LANG`, `LANGUAGE`).

- **Update the catalog** after changing texts in the code: `po/update-pot.sh`. It regenerates `po/xfspaces.pot` from the program (Python) and the plugin (C) and merges it into each `.po`.
- **Add a language:** `msginit -i po/xfspaces.pot -o po/LANG.po -l LANG`, translate it, and add `LANG` to `po/LINGUAS`.
- **Try another language:** for example `LANGUAGE=en xfspaces status`.

## Versions

The version is in [VERSION](../VERSION) and the changes in [CHANGELOG.md](../CHANGELOG.md), under *Unreleased* until the next version. To release one, `tools/bump-version.sh 0.2` changes it everywhere (the file, the program, the translation catalog) and moves the *Unreleased* changes to the new version, and adds the version to `debian/changelog`; then commit and create the tag (`git tag -a v0.2`). Pushing the tag (`git push origin v0.2`) makes GitHub build the .deb and publish it in a [Release](https://github.com/rod-farias/xfspaces/releases), with the short summary at the start of that version in the CHANGELOG, the install command and a link to the CHANGELOG ([release.yml](../.github/workflows/release.yml)). Write that summary (a sentence or two, before the first `###`) before tagging.

## Tests

In [tests/](../tests/) (their messages are in Spanish):

- `test-wallpaper.sh`: the wallpaper modes on a test xfconf channel (it does not touch your wallpaper).
- `test-assign.py`: application workspaces and always visible applications, with an isolated daemon and its own windows (also that a window brought back to the active workspace is returned, and one that its application moves to another workspace, that a window's menu does not change the list, and the `sticky.json` migration). Your daemon is paused during the test and started again at the end.
- `test-icons.py`: per-workspace desktop icons on a fake desktop, with the class directly and with the full daemon (it does not touch your desktop).
- `menu-test.py`: the xfspaces menu with simulated keyboard and mouse: closing it, and the checkbox of each feature (with an isolated configuration).
- `test-tray.py`: the icon in the status tray, with an isolated configuration and daemon, through D-Bus as the tray sees it (icon, menu, clicks, rebuilding the menu without GTK warnings, turning it off). A second xfspaces icon appears in the tray during the test.
- `test-tray-restart.py`: the tray icon when the tray goes away and comes back (as when the panel restarts) and when it starts before the tray, on a private D-Bus with a fake tray: no old-style (XEmbed) icon appears and the icon registers again. Your tray is not touched.
- `test-launch.py`: open where launched, with an isolated daemon and its own windows, also launched from a `.desktop` as from a menu, and a window that its application moves to another workspace right after opening (it comes back, with the option on and off). **It switches workspaces** for a few seconds and at the end goes back to the original one. Your daemon is paused during the test and started again at the end.
- `test-back.py`: `xfspaces back`, with an isolated daemon. **It switches workspaces** for a moment and at the end goes back to the original one.
- `test-actions.py`: workspace actions, with an isolated daemon that touches nothing of yours: do not disturb goes to a test xfconf channel, the layout to a fake `setxkbmap`, the audio output to a fake `pactl` and `wpctl`, and the music to a fake player (your players are not paused). It also checks that, without those programs, their actions are not applied. **It switches workspaces** a few times and at the end goes back to the original one.
- `test-go.py`: `xfspaces go`, `move` and `urgent` with an isolated daemon and its own windows, and taking over the shortcuts on a test xfconf channel (your shortcuts are not touched). **It switches workspaces** for a few seconds and at the end goes back to the original one.
- `test-remove.py`: removing a workspace from the middle. It adds three workspaces at the end with test windows, wallpapers on a test xfconf channel, fake icon folders and isolated settings, and removes the middle one; the change is cut off on purpose halfway and resumed by the isolated daemon. Your workspaces are not touched; your daemon is paused during the test and started again at the end. It also removes and undoes (`xfspaces remove --undo`) from several places, and checks that everything goes back as it was.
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

The tests in [tests/unit/](../tests/unit/) need no desktop: they check the renumbering plans, the settings, the application rules, taking over the shortcuts, that the commands do not fail without a display, and that no function hides the translation function `_()` behind a parameter of the same name, all on temporary folders.

```sh
python3 -m unittest discover -s tests/unit
po/update-pot.sh --check     # every text of the program is translated
```

On GitHub, [continuous integration](../.github/workflows/ci.yml) runs them on each push, together with the lint (pyflakes, pycodestyle, isort), the build of the panel plugin with warnings as errors, the translation check and building the .deb package.
