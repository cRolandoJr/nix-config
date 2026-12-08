#!/usr/bin/env python3
"""Abre el sidebar si no tiene daemon y restaura el estado previo."""
import json
from pathlib import Path
import signal
import subprocess
import tempfile
import time
from types import SimpleNamespace

config = Path.home() / '.config/eww/monitor'

def call(*args):
    with tempfile.TemporaryFile(mode='w+') as stdout, tempfile.TemporaryFile(mode='w+') as stderr:
        result = subprocess.run(['eww', '-c', str(config), *args], stdout=stdout, stderr=stderr,
                                text=True, timeout=10)
        stdout.seek(0)
        stderr.seek(0)
        return SimpleNamespace(returncode=result.returncode, stdout=stdout.read(), stderr=stderr.read())

def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, interrupted)
opened = False
try:
    monitors = json.loads(subprocess.run(['hyprctl', '-j', 'monitors'], capture_output=True,
                                         text=True, check=True).stdout)
    focused = next(m for m in monitors if m['focused'])
    result = call('open', 'sidebar', '--screen', str(focused['id']))
    if result.returncode:
        raise RuntimeError(result.stderr)
    opened = True
    time.sleep(4)
    windows = call('active-windows')
    if windows.returncode or 'sidebar' not in windows.stdout:
        raise RuntimeError(f'Sidebar no figura abierto; open={result.stdout!r} {result.stderr!r}; '
                           f'active={windows.stdout!r} {windows.stderr!r}')
    result = call('get', 'data')
    if result.returncode:
        raise RuntimeError(result.stderr)
    data = json.loads(result.stdout)
    assert data['dgpu_temp'] == '—' and data['dgpu_load'] == '—'
    assert data['igpu_temp'] != '—' and data['igpu_load'] != '—'
    print('EWW: datos de dedicada no disponibles; integrada disponible', flush=True)
finally:
    if opened:
        call('close', 'sidebar')
    # Antes del ensayo se comprobó que no había daemon para esta configuración.
    result = call('kill')
    print('Daemon temporal cerrado:', result.returncode, flush=True)
