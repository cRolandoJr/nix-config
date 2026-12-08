#!/usr/bin/env python3
"""Prueba A/B/A con contadores runtime PM y batería, sin leer sensores GPU."""
import csv
import datetime
import pathlib
import signal
import subprocess
import time

OUT = pathlib.Path(__file__).with_name('gpu_aba.csv')
PCI = pathlib.Path('/sys/bus/pci/devices/0000:03:00.0/power')
BAT = pathlib.Path('/sys/class/power_supply/BAT0')
HDMI = pathlib.Path('/sys/class/drm/card1-HDMI-A-1/status')
UNIT = 'victus-monitor.service'

def read(path):
    try:
        return path.read_text().strip()
    except OSError as error:
        return 'ERROR:' + str(error)

def command(*args):
    return subprocess.run(['systemctl', '--user', *args, UNIT], check=True,
                          capture_output=True, text=True)

def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, interrupted)

initial = command('is-active').stdout.strip()
if initial != 'active' or read(HDMI) != 'disconnected' or read(BAT / 'status') != 'Discharging':
    raise SystemExit('Precondiciones incumplidas: servicio activo, HDMI desconectado y batería descargando requeridos')

fields = ['timestamp', 'monotonic_s', 'phase', 'service', 'hdmi', 'battery_status',
          'power_uw', 'energy_uwh', 'runtime_status', 'runtime_suspended_ms',
          'runtime_active_ms', 'power_state']
try:
    with OUT.open('w', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for phase, action in [('A1', None), ('B', 'stop'), ('A2', 'start')]:
            if action:
                command(action)
            print(f'{phase}: estabilización 30 s, muestreo 120 s', flush=True)
            time.sleep(30)
            for i in range(13):
                row = dict(timestamp=datetime.datetime.now().astimezone().isoformat(),
                           monotonic_s=round(time.monotonic(), 3), phase=phase,
                           service=command('is-active').stdout.strip() if phase != 'B' else 'inactive',
                           hdmi=read(HDMI), battery_status=read(BAT / 'status'),
                           power_uw=read(BAT / 'power_now'), energy_uwh=read(BAT / 'energy_now'),
                           runtime_status=read(PCI / 'runtime_status'),
                           runtime_suspended_ms=read(PCI / 'runtime_suspended_time'),
                           runtime_active_ms=read(PCI / 'runtime_active_time'),
                           power_state=read(PCI.parent / 'power_state'))
                writer.writerow(row)
                output.flush()
                if row['hdmi'] != 'disconnected' or row['battery_status'] != 'Discharging':
                    raise RuntimeError('Cambió HDMI o alimentación; prueba interrumpida')
                if i != 12:
                    time.sleep(10)
finally:
    if initial == 'active':
        command('start')
        print('Estado inicial restaurado:', command('is-active').stdout.strip(), flush=True)
