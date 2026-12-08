#!/usr/bin/env python3
"""Verifica reglas Lua en una salida virtual, sin deshabilitar la pantalla real."""
import json
import re
import signal
import subprocess
import time

def run(*args):
    p = subprocess.run(['hyprctl', *args], capture_output=True, text=True, check=True)
    return p.stdout.strip()

def monitors():
    return json.loads(run('-j', 'monitors', 'all'))

def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, interrupted)
before = {m['name'] for m in monitors()}
created = None
try:
    result = run('output', 'create', 'headless')
    time.sleep(1)
    added = {m['name'] for m in monitors()} - before
    if len(added) != 1:
        raise RuntimeError(f'Salida nueva no identificada: {added}; respuesta: {result}')
    created = added.pop()
    if not re.fullmatch(r'HEADLESS-\d+', created):
        raise RuntimeError(f'Nombre de salida inesperado: {created}')
    print('Salida virtual:', created, flush=True)
    for disabled in (True, False):
        value = 'true' if disabled else 'false'
        response = run('eval', f'hl.monitor({{ output = "{created}", disabled = {value} }})')
        if response != 'ok':
            raise RuntimeError(response)
        time.sleep(1)
        current = next((m for m in monitors() if m['name'] == created), None)
        if current is None or current['disabled'] != disabled:
            raise RuntimeError(f'Estado inesperado después de disabled={value}: {current}')
        print(f'disabled={value}: verificado', flush=True)
finally:
    if not created:
        added = {m['name'] for m in monitors()} - before
        if len(added) == 1 and re.fullmatch(r'HEADLESS-\d+', next(iter(added))):
            created = next(iter(added))
    if created:
        result = run('output', 'remove', created)
        print('Salida virtual removida:', result, flush=True)
    current = {m['name']: m for m in monitors()}
    if 'eDP-1' in before and ('eDP-1' not in current or current['eDP-1']['disabled']):
        raise RuntimeError('eDP-1 no figura activo al finalizar')
