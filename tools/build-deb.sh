#!/bin/sh
# Arma el paquete .deb de xfspaces en dist/, a partir de los archivos del
# repositorio (los de git, con los cambios sin commit): en una copia aparte,
# para no dejar en el proyecto lo que deja dpkg-buildpackage.
# Uso: tools/build-deb.sh
# Necesita dpkg-dev, debhelper y las dependencias de compilación de
# debian/control (dpkg-checkbuilddeps dice cuáles faltan).
set -eu
cd "$(dirname "$0")/.."

version=$(cat VERSION)
deb_version=$(dpkg-parsechangelog -S Version)
if [ "$version" != "$deb_version" ]; then
    echo "VERSION dice $version y debian/changelog, $deb_version: usa tools/bump-version.sh." >&2
    exit 1
fi
dpkg-checkbuilddeps

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/xfspaces-$version"
# los archivos de git (también los nuevos, aún sin commit), no build/ ni dist/
git ls-files -z --cached --others --exclude-standard |
    tar -c --null -T - | tar -x -C "$work/xfspaces-$version"
(cd "$work/xfspaces-$version" && dpkg-buildpackage -b -us -uc >"$work/build.log" 2>&1) || {
    tail -40 "$work/build.log" >&2
    exit 1
}
mkdir -p dist
cp "$work"/*.deb dist/
ls dist/*"_$version"_*.deb
