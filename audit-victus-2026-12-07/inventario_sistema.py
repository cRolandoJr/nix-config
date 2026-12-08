#!/usr/bin/env python3
"""Inventario sin argumentos, entornos ni contenido de archivos privados."""
import csv
import datetime
import json
import os
from pathlib import Path
import subprocess
import time

DEST = Path(__file__).with_name('integral')
DEST.mkdir(exist_ok=True)
PROC = Path('/proc')
HZ = os.sysconf('SC_CLK_TCK')
PAGE = os.sysconf('SC_PAGE_SIZE')

def get(path):
    try:
        return path.read_text()
    except (OSError, PermissionError):
        return ''

def snapshot():
    result = {}
    for path in PROC.iterdir():
        if not path.name.isdigit():
            continue
        try:
            stat = get(path / 'stat')
            f = stat[stat.rfind(')') + 2:].split()
            status = get(path / 'status')
            memory = get(path / 'smaps_rollup')
            io = get(path / 'io')
            cgroup = get(path / 'cgroup')
            def item(data, key):
                for line in data.splitlines():
                    if line.startswith(key + ':'):
                        return int(line.split()[1])
                return None
            pid = int(path.name)
            result[pid] = dict(pid=pid, comm=get(path / 'comm').strip(),
                ppid=int(f[1]), start=int(f[19]), ticks=int(f[11]) + int(f[12]),
                rss_kib=int(f[21]) * PAGE // 1024,
                pss_kib=item(memory, 'Pss'), read_bytes=item(io, 'read_bytes'),
                write_bytes=item(io, 'write_bytes'),
                voluntary=item(status, 'voluntary_ctxt_switches'),
                involuntary=item(status, 'nonvoluntary_ctxt_switches'),
                cgroup=cgroup.strip().partition('::')[2])
        except (IndexError, ValueError, OSError):
            continue
    return result

commands = {
    'unidades_sistema': ['systemctl', 'list-units', '--all', '--no-pager', '--plain'],
    'unidades_usuario': ['systemctl', '--user', 'list-units', '--all', '--no-pager', '--plain'],
    'archivos_unidad_sistema': ['systemctl', 'list-unit-files', '--no-pager', '--plain'],
    'archivos_unidad_usuario': ['systemctl', '--user', 'list-unit-files', '--no-pager', '--plain'],
    'timers_sistema': ['systemctl', 'list-timers', '--all', '--no-pager'],
    'sockets_sistema': ['systemctl', 'list-sockets', '--all', '--no-pager'],
    'sockets_usuario': ['systemctl', '--user', 'list-sockets', '--all', '--no-pager'],
    'arranque_tiempo': ['systemd-analyze', 'time'],
    'arranque_blame': ['systemd-analyze', 'blame', '--no-pager'],
    'arranque_critico': ['systemd-analyze', 'critical-chain', '--no-pager'],
}
meta = {'started': datetime.datetime.now().astimezone().isoformat(), 'commands': {}}
for label, args in commands.items():
    completed = subprocess.run(args, capture_output=True, text=True, timeout=30)
    (DEST / f'{label}.txt').write_text(completed.stdout + completed.stderr)
    meta['commands'][label] = completed.returncode
start = time.monotonic()
first = snapshot()
time.sleep(30)
second = snapshot()
duration = time.monotonic() - start
rows = []
for pid, end in second.items():
    old = first.get(pid)
    if not old or old['start'] != end['start']:
        continue
    row = {k: end[k] for k in ('pid', 'ppid', 'comm', 'cgroup', 'rss_kib', 'pss_kib')}
    row['cpu_pct_one_core'] = round(100 * (end['ticks'] - old['ticks']) / HZ / duration, 3)
    for key in ('read_bytes', 'write_bytes', 'voluntary', 'involuntary'):
        a, b = old[key], end[key]
        row[key + '_delta'] = b - a if a is not None and b is not None else None
    rows.append(row)
fields = ['pid', 'ppid', 'comm', 'cgroup', 'rss_kib', 'pss_kib', 'cpu_pct_one_core',
          'read_bytes_delta', 'write_bytes_delta', 'voluntary_delta', 'involuntary_delta']
with (DEST / 'procesos_30s.csv').open('w', newline='') as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
meta.update(duration_s=round(duration, 3), seen_before=len(first), seen_after=len(second),
            matched=len(rows), ended=datetime.datetime.now().astimezone().isoformat())
(DEST / 'inventario_meta.json').write_text(json.dumps(meta, indent=2) + '\n')
print(json.dumps(meta, indent=2))
