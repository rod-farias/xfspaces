#!/bin/sh
# Regenera po/xfspaces.pot con los textos del programa (Python), del plugin del
# panel (C) y del instalador (shell), y actualiza las traducciones (po/*.po).
# xgettext necesita un lenguaje por pasada: por eso no basta con el objetivo
# "xfspaces-pot" de meson.
#
# Con --check no escribe nada: extrae los textos a una carpeta temporal y falla
# si a alguna traducción le falta uno, lo tiene dudoso (fuzzy) o no compila
# (para la integración continua).
set -e
cd "$(dirname "$0")/.."
VERSION=$(cat VERSION)
CHECK=no
if [ "${1:-}" = "--check" ]; then CHECK=yes; fi
OUT=po
if [ "$CHECK" = yes ]; then
    OUT=$(mktemp -d)
    trap 'rm -rf "$OUT"' EXIT
fi

xgettext --language=Python --keyword=_ --keyword=ngettext:1,2 --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output="$OUT/python.pot" \
    $(find xfspaces -name '*.py' | sort)
xgettext --language=C --keyword=_ --keyword=N_ --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output="$OUT/c.pot" \
    panel-plugin/*.c
xgettext --language=Shell --keyword=gettext --keyword=eval_gettext --from-code=UTF-8 \
    --package-name=xfspaces --package-version="$VERSION" --add-comments=TRANSLATORS: --output="$OUT/shell.pot" install.sh
msgcat --use-first "$OUT/python.pot" "$OUT/c.pot" "$OUT/shell.pot" --output-file="$OUT/xfspaces.pot"
rm -f "$OUT/python.pot" "$OUT/c.pot" "$OUT/shell.pot"

if [ "$CHECK" = yes ]; then
    status=0
    for po in po/*.po; do
        if ! msgfmt --check --output-file=/dev/null "$po"; then
            echo "$po: no compila" >&2; status=1
        fi
        # cada texto del código, traducido (msgcmp falla si falta o está sin traducir)
        if ! msgcmp "$po" "$OUT/xfspaces.pot"; then
            echo "$po: faltan traducciones (po/update-pot.sh y traducir)" >&2; status=1
        fi
        if [ -n "$(msgattrib --only-fuzzy --no-obsolete "$po")" ]; then
            echo "$po: tiene traducciones dudosas (fuzzy)" >&2; status=1
        fi
    done
    exit $status
fi

for po in po/*.po; do
    msgmerge --quiet --update --backup=none --no-fuzzy-matching "$po" po/xfspaces.pot
done
