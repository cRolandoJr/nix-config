#!/usr/bin/env bash
# waybar-nixos-status.sh — JSON output para custom/nixos.
# Muestra:  <gen> 󰎃    (símbolo NixOS coloreado: rojo dirty / verde clean)
# Tooltip:  versión, kernel, status del flake, fecha rebuild.

set -euo pipefail

ICON=$''   # nf-linux-nixos (símbolo NixOS NerdFont)
FLAKE_DIR="$HOME/projects/nix-config"
SYSTEM_PROFILE="${NIXOS_SYSTEM_PROFILE:-/nix/var/nix/profiles/system}"
NIXOS_VER_FILE="${NIXOS_VERSION_FILE:-/run/current-system/nixos-version}"

# Generation actual del system profile (sin sudo).
GEN=$(basename "$(readlink "$SYSTEM_PROFILE" 2>/dev/null)" | grep -oE '[0-9]+' || echo "?")

# Versión NixOS major.minor (e.g. "26.05").
VER=$(cut -d. -f1-2 "$NIXOS_VER_FILE" 2>/dev/null || echo "?")

KERNEL=$(uname -r)

# Última rebuild — sin segundos para que entre en una línea.
LAST=$(stat -c '%y' "$SYSTEM_PROFILE" 2>/dev/null | cut -d: -f1-2 || echo "?")

# Estado del flake (git porcelain).
DIRTY_COUNT=0
FLAKE_LABEL="clean"
if [ -d "$FLAKE_DIR/.git" ]; then
  DIRTY_COUNT=$(git -C "$FLAKE_DIR" status --porcelain 2>/dev/null | wc -l)
  if [ "$DIRTY_COUNT" -gt 0 ]; then
    FLAKE_LABEL="dirty ($DIRTY_COUNT archivos)"
  fi
fi

if [ "$DIRTY_COUNT" -eq 0 ]; then
  ICON_COLOR="#3b82f6"   # azul NixOS oficial
  CLASS="clean"
else
  ICON_COLOR="#f87171"   # rojo Deep Ocean
  CLASS="dirty"
fi

# btrbk es oneshot: inactive es normal y el resultado no prueba copia externa.
SNAP_RESULT="$(systemctl show btrbk-home.service -p Result --value 2>/dev/null || true)"
SNAP_FINISHED="$(systemctl show btrbk-home.service -p ExecMainExitTimestamp --value 2>/dev/null || true)"
if [ -z "$SNAP_FINISHED" ] || [ -z "$SNAP_RESULT" ]; then
  SNAP_RUN="sin datos de ejecución"
elif [ "$SNAP_RESULT" = success ]; then
  SNAP_RUN="última ejecución correcta: $SNAP_FINISHED"
else
  SNAP_RUN="última ejecución: $SNAP_RESULT ($SNAP_FINISHED)"
fi

SNAP_LAST="no disponible"
for SNAP_PATH in /.snapshots/home/@home.*; do
  [ -d "$SNAP_PATH" ] || continue
  SNAP_NAME=${SNAP_PATH##*/}
  if [[ "$SNAP_NAME" =~ ^@home\.([0-9]{4})([0-9]{2})([0-9]{2})T([0-9]{2})([0-9]{2})$ ]]; then
    SNAP_LAST="${BASH_REMATCH[1]}-${BASH_REMATCH[2]}-${BASH_REMATCH[3]} ${BASH_REMATCH[4]}:${BASH_REMATCH[5]}"
  fi
done

TEXT="<span color='$ICON_COLOR' size='20pt'>$ICON</span>"
TOOLTIP="NixOS $VER\nGen $GEN | Kernel $KERNEL\nFlake: $FLAKE_LABEL\nRebuild: $LAST\nSnapshot local: $SNAP_LAST\nbtrbk: $SNAP_RUN"

printf '{"text":"%s","tooltip":"%s","class":"%s"}\n' "$TEXT" "$TOOLTIP" "$CLASS"
