#!/bin/sh
set -eu

# Rofi solicita las imágenes al dibujar sus filas. GdkPixbuf las escala al
# tamaño del tema. La caché privada desaparece al cerrar este menú.
if [ "${1:-}" = "--thumbnail" ]; then
    XDG_CACHE_HOME="$CLIPHIST_SOURCE_CACHE" cliphist decode "$2" > "$3"
    exit
fi

work=$(mktemp -d "${XDG_RUNTIME_DIR:-/tmp}/cliphist-rofi.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
trap 'exit 1' HUP INT TERM
export CLIPHIST_SOURCE_CACHE="${XDG_CACHE_HOME:-$HOME/.cache}"

cliphist list > "$work/history"
gawk -v ids="$work/ids" -v limit="${MAX_ITEMS:-250}" -v images="${ONLY_IMAGES:-0}" '
    NR > limit { exit }
    {
        tab = index($0, "\t")
        id = substr($0, 1, tab - 1)
        label = substr($0, tab + 1)
        if (id !~ /^[0-9]+$/) next
        if (match(label, /^\[\[ binary data [^]]* ([[:alnum:]]+) ([0-9]+)x([0-9]+) \]\]$/, img)) {
            printf "Imagen %s · %s × %s%cicon%c%s\n", toupper(img[1]), img[2], img[3], 0, 31, "thumbnail://" id
        } else {
            if (images == 1) next
            print label
        }
        print id > ids
    }
' "$work/history" > "$work/rows"

theme=${ROFI_THEME:-"$HOME/.config/rofi/cliphist/style.rasi"}
row=0
filter=
while :; do
    status=0
    selection=$(XDG_CACHE_HOME="$work" rofi -dmenu -i -show-icons -no-custom \
        -format 'i f' -selected-row "$row" -filter "$filter" \
        -p "${ROFI_PROMPT:-Portapapeles}" -theme "$theme" -kb-custom-1 Alt+v \
        -preview-cmd "\"$0\" --thumbnail {input} {output}" < "$work/rows") || status=$?
    case $status in
        0|10) ;;
        *) exit 0 ;;
    esac
    # El índice sigue siendo el de la lista original, incluso tras filtrar.
    row=${selection%% *}
    filter=${selection#* }
    case $row in ''|*[!0-9]*) exit 0 ;; esac
    id=$(sed -n "$((row + 1))p" "$work/ids")
    cliphist decode "$id" > "$work/selected"
    [ "$status" -eq 10 ] || break

    # Las imágenes ya se ven en el panel lateral. Leer solo entradas de texto.
    if ! grep -Iq . "$work/selected"; then continue; fi
    expand -t 4 "$work/selected" | fold -s -w 78 > "$work/reader"
    if rofi -dmenu -i -no-custom -p "Texto completo" -theme "$theme" \
        -theme-str 'history-preview { children: [ listview ]; }
                    element { children: [ element-text ]; }
                    listview { lines: 14; }
                    entry { placeholder: "Buscar en el texto…"; }
                    textbox-hint { str: "Enter · copiar todo     Esc · volver"; }' \
        < "$work/reader" > /dev/null; then
        break
    fi
done
wl-copy < "$work/selected"
