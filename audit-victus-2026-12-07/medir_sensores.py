#!/usr/bin/env python3
"""Una lectura aislada por sensor, únicamente si la GPU ya está suspendida."""
import datetime
import json
import pathlib
import signal
import subprocess
import time

device = pathlib.Path('/sys/bus/pci/devices/0000:03:00.0')
unit = 'victus-monitor.service'
results = []

def command(action):
    return subprocess.run(['systemctl', '--user', action, unit], check=True,
                          capture_output=True, text=True)

def read(path):
    try:
        return path.read_text().strip()
    except OSError as error:
        return f'{error.__class__.__name__}: errno {error.errno}'

def stop(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, stop)

if command('is-active').stdout.strip() != 'active':
    raise SystemExit('El servicio no estaba activo; no se modificó')

try:
    command('stop')
    temp = list(device.glob('hwmon/hwmon*/temp1_input'))
    if len(temp) != 1:
        raise RuntimeError(f'Se esperaba un sensor térmico; se encontraron {len(temp)}')
    for label, sensor in [('busy', device / 'gpu_busy_percent'), ('temp', temp[0])]:
        time.sleep(15)
        before = read(device / 'power/runtime_status')
        row = {'timestamp': datetime.datetime.now().astimezone().isoformat(),
               'sensor': label, 'before': before}
        if before == 'suspended':
            row['value_or_error'] = read(sensor)
            row['after'] = read(device / 'power/runtime_status')
            row['power_state_after'] = read(device / 'power_state')
        else:
            row['skipped'] = 'GPU no suspendida'
        results.append(row)
        print(json.dumps(row), flush=True)
finally:
    command('start')
    pathlib.Path(__file__).with_name('sensores.json').write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + '\n')
    print('Servicio restaurado:', command('is-active').stdout.strip(), flush=True)
