#!/usr/bin/env bash
set -euo pipefail
: "${APPIMAGE_RUNTIME:?Indique un runtime x86_64 local verificado}"
[[ $(uname -m) == x86_64 && -s $APPIMAGE_RUNTIME && -x $1/InkMile ]]
app=$(mktemp -d)
trap 'rm -rf "$app"' EXIT
mkdir -p "$app/usr/bin"
cp -a "$1/." "$app/usr/bin/"
cp distribution/inkmile.{desktop,svg} "$app/"
ln -s inkmile.svg "$app/.DirIcon"
printf '%s\n' '#!/bin/sh' 'exec "${APPDIR:-$(dirname "$0")}/usr/bin/InkMile" "$@"' > "$app/AppRun"
chmod 755 "$app" "$app/AppRun"
ARCH=x86_64 appimagetool --runtime-file "$APPIMAGE_RUNTIME" "$app" "$2"
