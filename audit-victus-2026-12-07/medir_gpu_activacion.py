#!/usr/bin/env python3
"""Activa la GPU abriendo su render node y compara el efecto del recolector."""
import csv
import datetime
import os
import pathlib
import signal
import subprocess
import time

pci = pathlib.Path('/sys/bus/pci/devices/0000:03:00.0')
bat = pathlib.Path('/sys/class/power_supply/BAT0')
hdmi = pathlib.Path('/sys/class/drm/card1-HDMI-A-1/status')
unit = 'victus-monitor.service'

def read(path):
    return path.read_text().strip()

def command(action):
    return subprocess.run(['systemctl', '--user', action, unit], check=True,
                          capture_output=True, text=True)

def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, interrupted)
if command('is-active').stdout.strip() != 'active':
    raise SystemExit('El servicio no estaba activo; no se modificó')
if read(hdmi) != 'disconnected' or read(bat / 'status') != 'Discharging':
    raise SystemExit('Se requiere batería y HDMI desconectado')
nodes = list((pci / 'drm').glob('renderD*'))
if len(nodes) != 1:
    raise SystemExit(f'Se esperaba un render node; hay {len(nodes)}')
node = pathlib.Path('/dev/dri') / nodes[0].name
fields = ['timestamp', 'monotonic_s', 'phase', 'runtime_status', 'power_state',
          'runtime_suspended_ms', 'runtime_active_ms', 'power_uw']
try:
    with pathlib.Path(__file__).with_name('gpu_activacion.csv').open('w', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        print('Estado inicial:', read(pci / 'power/runtime_status'), flush=True)
        fd = os.open(node, os.O_RDONLY | os.O_CLOEXEC)
        os.close(fd)
        for phase in ['collector_on', 'collector_off']:
            if phase == 'collector_off':
                command('stop')
            print(phase, flush=True)
            for i in range(13):
                if read(hdmi) != 'disconnected' or read(bat / 'status') != 'Discharging':
                    raise RuntimeError('Cambió alimentación o HDMI')
                writer.writerow(dict(timestamp=datetime.datetime.now().astimezone().isoformat(),
                    monotonic_s=round(time.monotonic(), 3), phase=phase,
                    runtime_status=read(pci / 'power/runtime_status'),
                    power_state=read(pci / 'power_state'),
                    runtime_suspended_ms=read(pci / 'power/runtime_suspended_time'),
                    runtime_active_ms=read(pci / 'power/runtime_active_time'),
                    power_uw=read(bat / 'power_now')))
                output.flush()
                if i != 12:
                    time.sleep(5)
finally:
    command('start')
    print('Servicio restaurado:', command('is-active').stdout.strip(), flush=True)
