#!/usr/bin/env bash
# DDC es lento: serializar escrituras y descartar valores anteriores al último movimiento.
set -eu
runtime="${XDG_RUNTIME_DIR:?}/victus-samsung-brightness"
mkdir -p "$runtime"

case "${1:-get}" in
  get)
    if value=$(ddcutil --model LF24T35 --terse getvcp 10 2>/dev/null); then
      value=$(awk '$1 == "VCP" && $2 == "10" {print $4}' <<< "$value")
      if [[ "$value" =~ ^[0-9]+$ ]]; then
        printf '{"available":true,"value":%s}\n' "$value"
        exit 0
      fi
    fi
    printf '{"available":false,"value":0}\n'
    ;;
  set)
    value="${2:?}"
    [[ "$value" =~ ^[0-9]+$ ]] && (( value >= 0 && value <= 100 )) || exit 1
    (( value == 99 )) && value=100
    token="$(date +%s%N)-$$"
    temp=$(mktemp "$runtime/pending.XXXXXXXX")
    printf '%s %s\n' "$token" "$value" > "$temp"
    mv "$temp" "$runtime/pending"
    sleep 0.2
    exec 9>"$runtime/lock"
    flock -x 9
    read -r latest latest_value < "$runtime/pending"
    [[ "$latest" == "$token" ]] || exit 0
    ddcutil --model LF24T35 setvcp 10 "$latest_value" >/dev/null
    eww poll samsung_brightness >/dev/null 2>&1 || true
    ;;
esac
