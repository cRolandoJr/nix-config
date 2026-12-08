#!/usr/bin/env python3
"""Prueba en hardware el script propuesto sin modificar el script activo."""
import csv
import datetime
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

base = Path(__file__).resolve().parent
out = base / 'integral'
pci = Path('/sys/bus/pci/devices/0000:03:00.0')
bat = Path('/sys/class/power_supply/BAT0')
hdmi = Path('/sys/class/drm/card1-HDMI-A-1/status')
original = base.parent / 'dotfiles/eww/.config/eww/monitor/metrics.py'
candidate = out / 'metrics_propuesto.py'
unit = 'victus-monitor.service'

def read(path):
    return path.read_text().strip()

def command(action):
    return subprocess.run(['systemctl', '--user', action, unit], check=True,
                          capture_output=True, text=True).stdout.strip()

def interrupt(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, interrupt)
if command('is-active') != 'active' or read(pci / 'power/runtime_status') != 'suspended':
    raise SystemExit('Se requiere el servicio activo y GPU inicialmente suspendida')
if read(bat / 'status') != 'Discharging' or read(hdmi) != 'disconnected':
    raise SystemExit('Se requiere batería y HDMI desconectado')
nodes = list((pci / 'drm').glob('renderD*'))
if len(nodes) != 1:
    raise SystemExit('No se pudo identificar un único render node')

def activate():
    fd = os.open('/dev/dri/' + nodes[0].name, os.O_RDONLY | os.O_CLOEXEC)
    os.close(fd)

fields = ['timestamp', 'monotonic_s', 'phase', 'runtime_status', 'power_state',
          'runtime_suspended_ms', 'runtime_active_ms', 'battery_uw', 'metrics_rc']
try:
    command('stop')
    with (out / 'parche_gpu_hardware.csv').open('w', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for phase, script in [('A1', original), ('B', candidate), ('A2', original)]:
            if phase in ('A1', 'A2'):
                activate()
            print(phase, flush=True)
            for index in range(13):
                tick = time.monotonic()
                if read(hdmi) != 'disconnected' or read(bat / 'status') != 'Discharging':
                    raise RuntimeError('Cambió la alimentación o HDMI')
                proc = subprocess.run([sys.executable, str(script), '--base'],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                      timeout=4, text=True)
                if proc.returncode != 0:
                    raise RuntimeError(f'metrics terminó con {proc.returncode}: {proc.stderr[:200]}')
                writer.writerow(dict(timestamp=datetime.datetime.now().astimezone().isoformat(),
                    monotonic_s=round(time.monotonic(), 3), phase=phase,
                    runtime_status=read(pci / 'power/runtime_status'), power_state=read(pci / 'power_state'),
                    runtime_suspended_ms=read(pci / 'power/runtime_suspended_time'),
                    runtime_active_ms=read(pci / 'power/runtime_active_time'),
                    battery_uw=read(bat / 'power_now'), metrics_rc=proc.returncode))
                output.flush()
                if index != 12:
                    time.sleep(max(0, tick + 5 - time.monotonic()))
finally:
    time.sleep(12)
    suspended_before_restore = read(pci / 'power/runtime_status')
    active = command('start')
    restored = command('is-active')
    print(f'GPU antes de restaurar: {suspended_before_restore}; servicio: {restored}', flush=True)
