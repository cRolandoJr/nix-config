#!/bin/sh
set -eu

result=$(mktemp "${XDG_RUNTIME_DIR:-/tmp}/rofi-calc.XXXXXXXX")
trap 'rm -f -- "$result"' EXIT
trap 'exit 1' HUP INT TERM

# Copiar la salida de rofi-calc como texto, sin interpolarla en un comando.
# El archivo también evita esperar por aplicaciones que hereden stdout.
rofi -show combi -modes combi,calc -combi-modes drun,window -terse \
    -theme "$HOME/.config/rofi/launcher.rasi" > "$result" || exit "$?"

if [ -s "$result" ]; then
    printf '%s' "$(cat "$result")" | wl-copy
fi
