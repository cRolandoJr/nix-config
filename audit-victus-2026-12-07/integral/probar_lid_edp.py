#!/usr/bin/env python3
"""Comprueba apagado y recuperación de eDP con HDMI activo, siempre restaurando."""
import json
import signal
import subprocess
import time

def run(*args):
    return subprocess.run(['hyprctl', *args], capture_output=True, text=True, check=True).stdout.strip()

def states():
    return {m['name']: m for m in json.loads(run('-j', 'monitors', 'all'))}

def expect(name, disabled):
    for _ in range(20):
        current = states()
        if name in current and current[name]['disabled'] == disabled:
            return current
        time.sleep(.25)
    raise RuntimeError(f'{name}: no alcanzó disabled={disabled}')

def interrupt(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, interrupt)
initial = states()
if any(name not in initial or initial[name]['disabled'] for name in ('eDP-1', 'HDMI-A-1')):
    raise SystemExit('Se requieren eDP y HDMI activos; no se cambió nada')
edp = initial['eDP-1']
if (edp['width'], edp['height'], round(edp['refreshRate']), edp['x'], edp['y'], edp['scale']) != (1920, 1080, 144, 0, 0, 1):
    raise SystemExit('El estado inicial de eDP no coincide con la configuración; no se cambió nada')
try:
    if run('eval', 'hl.monitor({ output = "eDP-1", disabled = true })') != 'ok':
        raise RuntimeError('Hyprland rechazó desactivar eDP')
    now = expect('eDP-1', True)
    if 'HDMI-A-1' not in now or now['HDMI-A-1']['disabled']:
        raise RuntimeError('HDMI dejó de estar activo')
    print('eDP desactivado; HDMI sigue activo', flush=True)
finally:
    response = run('eval', 'hl.monitor({ output = "eDP-1", mode = "1920x1080@144", position = "0x0", scale = 1, disabled = false })')
    if response != 'ok':
        raise RuntimeError(f'No se aceptó restaurar eDP: {response}')
    result = expect('eDP-1', False)
    print(f'eDP restaurado: {result["eDP-1"]["refreshRate"]} Hz', flush=True)
