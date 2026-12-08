#!/usr/bin/env python3
"""Diagnóstico agregado de sesión; no guarda títulos ni argumentos privados."""
import csv
import datetime
import json
import os
from pathlib import Path
import subprocess
import time

out = Path(__file__).with_name('integral')
def run(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=15)
        return p.returncode, p.stdout, p.stderr[:200]
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, '', str(e)

data = {'timestamp': datetime.datetime.now().astimezone().isoformat()}
rc, stdout, _ = run(['hyprctl', '-j', 'clients'])
if rc == 0:
    clients = json.loads(stdout)
    data['clients'] = {'count': len(clients), 'xwayland': sum(bool(c.get('xwayland')) for c in clients),
                       'fullscreen': sum(bool(c.get('fullscreen')) for c in clients)}
else:
    data['clients'] = {'exit': rc}
rc, stdout, _ = run(['hyprctl', '-j', 'monitors'])
if rc == 0:
    data['monitors'] = [{k: m.get(k) for k in ['name', 'refreshRate', 'vrr', 'activelyTearing',
        'directScanoutTo', 'solitary', 'solitaryBlockedBy']} for m in json.loads(stdout)]
data['libvirt'] = {}
for state, flags in [('all', ['--all']), ('running', [])]:
    rc, stdout, stderr = run(['virsh', '-c', 'qemu:///system', 'list', *flags, '--name'])
    data['libvirt'][state] = {'exit': rc, 'count': len([x for x in stdout.splitlines() if x.strip()]) if rc == 0 else None,
                              'error': stderr if rc != 0 else ''}
data['gpu_holders'] = []
data['proc_fd_unreadable'] = 0
for p in Path('/proc').iterdir():
    if not p.name.isdigit():
        continue
    try:
        fds = list((p / 'fd').iterdir())
    except (OSError, PermissionError):
        data['proc_fd_unreadable'] += 1
        continue
    devices = set()
    for fd in fds:
        try:
            target = os.readlink(fd)
            if target.startswith('/dev/dri/'):
                devices.add(target)
        except OSError:
            continue
    if devices:
        try:
            name = (p / 'comm').read_text().strip()
        except OSError:
            name = '?'
        data['gpu_holders'].append({'pid': int(p.name), 'comm': name, 'devices': sorted(devices)})
data['xdg_config_dirs'] = os.environ.get('XDG_CONFIG_DIRS', '')
interrupts = Path('/proc/interrupts')
try:
    data['interrupts_first_line'] = interrupts.read_text().splitlines()[0]
except (OSError, IndexError) as e:
    data['interrupts_error'] = type(e).__name__
rc, stdout, stderr = run(['vmstat', '1', '10'])
data['vmstat_exit'] = rc
(out / 'vmstat.txt').write_text(stdout + stderr)
(out / 'sesion.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(data, indent=2, ensure_ascii=False))
