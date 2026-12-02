#!/usr/bin/env bash
# Toggle del monitor en la pantalla enfocada, independiente del hub.
config="$HOME/.config/eww/monitor"
mon=$(hyprctl monitors -j 2>/dev/null | jq -r '.[] | select(.focused) | .id')
if eww -c "$config" active-windows 2>/dev/null | grep -q '^sidebar:'; then
  eww -c "$config" close sidebar
else
  eww -c "$config" open sidebar --screen "${mon:-0}"
fi
