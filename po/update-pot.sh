#!/bin/sh
# Regenera po/xfspaces.pot con los textos del programa (Python), del plugin del
# panel (C) y del instalador (shell), y actualiza las traducciones (po/*.po).
# xgettext necesita un lenguaje por pasada: por eso no basta con el objetivo
# "xfspaces-pot" de meson.
set -e
cd "$(dirname "$0")/.."
VERSION=$(cat VERSION)
xgettext --language=Python --keyword=_ --keyword=ngettext:1,2 --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output=po/python.pot \
    $(find xfspaces -name '*.py' | sort)
xgettext --language=C --keyword=_ --keyword=N_ --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output=po/c.pot \
    panel-plugin/*.c
xgettext --language=Shell --keyword=gettext --keyword=eval_gettext --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output=po/shell.pot install.sh
msgcat --use-first po/python.pot po/c.pot po/shell.pot --output-file=po/xfspaces.pot
rm -f po/python.pot po/c.pot po/shell.pot
for po in po/*.po; do
    msgmerge --quiet --update --backup=none --no-fuzzy-matching "$po" po/xfspaces.pot
done
