#!/usr/bin/env python3
"""Comparación exploratoria 144/60/144 Hz; restaura el modo inicial."""
import csv
import datetime
import json
import pathlib
import signal
import subprocess
import time

bat = pathlib.Path('/sys/class/power_supply/BAT0')
backlight = pathlib.Path('/sys/class/backlight/amdgpu_bl2/brightness')
hdmi = pathlib.Path('/sys/class/drm/card1-HDMI-A-1/status')

def read(path):
    return path.read_text().strip()

def monitor():
    result = subprocess.run(['hyprctl', '-j', 'monitors'], capture_output=True, text=True, check=True)
    displays = json.loads(result.stdout)
    if len(displays) != 1 or displays[0]['name'] != 'eDP-1':
        raise RuntimeError('Se requiere únicamente eDP-1')
    return displays[0]

def change(rate):
    rule = f'hl.monitor({{ output = "eDP-1", mode = "1920x1080@{rate}", position = "0x0", scale = 1, disabled = false }})'
    result = subprocess.run(['hyprctl', 'eval', rule],
                            capture_output=True, text=True, check=True)
    if result.stdout.strip() != 'ok':
        raise RuntimeError(f'Hyprland rechazó el modo: {result.stdout.strip()}')
    actual = monitor()
    if abs(actual['refreshRate'] - rate) > 1:
        raise RuntimeError(f'Frecuencia inesperada: {actual["refreshRate"]}')

def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, interrupted)
initial = monitor()
if (initial['width'], initial['height'], initial['x'], initial['y'], initial['scale']) != (1920, 1080, 0, 0, 1) or abs(initial['refreshRate'] - 144) > 1:
    raise SystemExit('Modo inicial distinto del esperado; no se modificó')
if read(hdmi) != 'disconnected' or read(bat / 'status') != 'Discharging':
    raise SystemExit('Se requiere batería y HDMI desconectado')

fields = ['timestamp', 'monotonic_s', 'phase', 'refresh_hz', 'brightness', 'hdmi',
          'battery_status', 'power_uw', 'energy_uwh']
try:
    with pathlib.Path(__file__).with_name('pantalla_aba.csv').open('w', newline='') as output:
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for phase, hz in [('A1', 144), ('B', 60), ('A2', 144)]:
            change(hz)
            print(f'{phase}: {hz} Hz, estabilización 30 s, medición 60 s', flush=True)
            time.sleep(30)
            for i in range(7):
                row = dict(timestamp=datetime.datetime.now().astimezone().isoformat(),
                           monotonic_s=round(time.monotonic(), 3), phase=phase,
                           refresh_hz=monitor()['refreshRate'], brightness=read(backlight),
                           hdmi=read(hdmi), battery_status=read(bat / 'status'),
                           power_uw=read(bat / 'power_now'), energy_uwh=read(bat / 'energy_now'))
                writer.writerow(row)
                output.flush()
                if row['hdmi'] != 'disconnected' or row['battery_status'] != 'Discharging' or abs(row['refresh_hz'] - hz) > 1:
                    raise RuntimeError('Cambió una precondición; prueba interrumpida')
                if i != 6:
                    time.sleep(10)
finally:
    change(144)
    print('Modo restaurado:', monitor()['refreshRate'], flush=True)
