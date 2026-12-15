#!/usr/bin/env bash
# Estado y control de k3s desde Waybar; no cambia el perfil de energía.

UNITS=(k3s.service)
SYSTEMCTL=/run/current-system/sw/bin/systemctl
ICON="<span size='12pt'>󱃾</span>"
ICON_OFF="$ICON /"

# `is-active` devuelve "inactive" tanto si el unit está parado como si NO EXISTE,
# así que no alcanza para decidir. `is-enabled` sí distingue (da "not-found").
exists() { [ "$(systemctl is-enabled "$1" 2>/dev/null)" != "not-found" ]; }

# Estado del servicio consultado directamente en systemd.
state() {
  local any_exists=0 any_active=0 u
  for u in "${UNITS[@]}"; do
    exists "$u" || continue
    any_exists=1
    [ "$(systemctl is-active "$u" 2>/dev/null)" = active ] && any_active=1
  done
  if [ "$any_exists" = 0 ]; then
    echo absent
  elif [ "$any_active" = 1 ]; then
    echo running
  else
    echo stopped
  fi
}

emit() {
  case "$(state)" in
    running)
      printf '{"text":"%s","class":"running","tooltip":"k3s activo\\nClick para detenerlo"}\n' "$ICON"
      ;;
    stopped)
      printf '{"text":"%s","class":"stopped","tooltip":"k3s detenido\\nClick para iniciarlo"}\n' "$ICON_OFF"
      ;;
    absent)
      printf '{"text":"%s","class":"absent","tooltip":"k3s no está declarado en esta config\\nNada que togglear"}\n' "$ICON_OFF"
      ;;
  esac
}

case "${1:-status}" in
  toggle)
    case "$(state)" in
      absent)
        notify-send -u low -a "k3s" "Nada que togglear" \
          "k3s no está declarado en esta config."
        exit 0
        ;;
      running) action=stop ;;
      stopped) action=start ;;
    esac

    done_units=()
    for u in "${UNITS[@]}"; do
      exists "$u" || continue
      sudo "$SYSTEMCTL" "$action" "$u" && done_units+=("${u%.service}")
    done

    if [ "$action" = stop ]; then
      notify-send -a "k3s" -i input-gaming \
        "k3s detenido" "Parados: ${done_units[*]:-nada}"
    else
      notify-send -a "k3s" -i input-gaming \
        "k3s activo" "De vuelta: ${done_units[*]:-nada}"
    fi
    pkill -RTMIN+11 waybar 2>/dev/null || true
    ;;
  *)
    emit
    ;;
esac
