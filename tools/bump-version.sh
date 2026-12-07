#!/bin/sh
# Sube la versión de xfspaces en todos los lugares donde figura:
#   VERSION (lo lee meson), la constante VERSION del programa
#   (xfspaces/__init__.py), el catálogo de
#   traducciones (po/), debian/changelog (una entrada nueva) y CHANGELOG.md,
#   donde lo que estaba en [Unreleased] pasa a la versión nueva, con la fecha
#   de hoy.
# Uso: tools/bump-version.sh 0.2
# Después: revisa CHANGELOG.md, haz el commit y crea el tag (git tag -a v0.2).
set -eu
cd "$(dirname "$0")/.."

new=${1:-}
if ! printf '%s' "$new" | grep -Eq '^[0-9]+(\.[0-9]+){1,2}$'; then
    echo "Uso: $0 VERSIÓN   (por ejemplo, 0.2 o 1.0.1)" >&2
    exit 2
fi
old=$(cat VERSION)
if [ "$new" = "$old" ]; then
    echo "La versión ya es $old." >&2
    exit 1
fi

printf '%s\n' "$new" > VERSION
sed -i "s/^VERSION = \"[^\"]*\"/VERSION = \"$new\"/" xfspaces/__init__.py
grep -q "^VERSION = \"$new\"" xfspaces/__init__.py ||
    { echo "No encontré la constante VERSION en xfspaces/__init__.py." >&2; exit 1; }

python3 - "$old" "$new" <<'EOF'
import datetime, re, sys
old, new = sys.argv[1], sys.argv[2]
path = "CHANGELOG.md"
text = open(path, encoding="utf-8").read()
today = datetime.date.today().isoformat()
if "## [Unreleased]" not in text:
    sys.exit("CHANGELOG.md no tiene una sección [Unreleased].")
text = text.replace("## [Unreleased]", f"## [Unreleased]\n\n## [{new}] - {today}", 1)
repo = "https://github.com/rod-farias/xfspaces"
text = re.sub(r"^\[Unreleased\]: .*$", f"[Unreleased]: {repo}/compare/v{new}...HEAD\n"
              f"[{new}]: {repo}/compare/v{old}...v{new}", text, count=1, flags=re.M)
open(path, "w", encoding="utf-8").write(text)
EOF

# debian/changelog: la versión del paquete, con el mismo mantenedor
maintainer=$(sed -n 's/^ -- \(.*>\)  .*/\1/p' debian/changelog | head -1)
{
    printf 'xfspaces (%s) unstable; urgency=medium\n\n' "$new"
    printf '  * New version: see CHANGELOG.md.\n\n'
    printf ' -- %s  %s\n\n' "$maintainer" "$(LC_ALL=C date -R)"
    cat debian/changelog
} > debian/changelog.new
mv debian/changelog.new debian/changelog

sed -i "s/\"Project-Id-Version: xfspaces [^\\\\]*\\\\n\"/\"Project-Id-Version: xfspaces $new\\\\n\"/" po/*.po
po/update-pot.sh

echo "Versión: $old → $new. Revisa CHANGELOG.md, haz el commit y crea el tag v$new."
