#!/usr/bin/env python3
"""Compara referencias directas de perfiles activos sin evaluar derivaciones."""
import datetime
import json
from pathlib import Path
import subprocess

profiles = {'sistema': Path('/run/current-system/sw'),
            'home': Path('/etc/profiles/per-user/rolando')}
data = {'timestamp': datetime.datetime.now().astimezone().isoformat(), 'profiles': {}}
for label, path in profiles.items():
    resolved = str(path.resolve(strict=True))
    result = subprocess.run(['nix-store', '--query', '--references', resolved],
                            capture_output=True, text=True, timeout=30)
    data['profiles'][label] = {'path': resolved, 'exit': result.returncode,
        'references': sorted(result.stdout.splitlines()), 'stderr': result.stderr}
if all(value['exit'] == 0 for value in data['profiles'].values()):
    a = set(data['profiles']['sistema']['references'])
    b = set(data['profiles']['home']['references'])
    data['common_direct_references'] = sorted(a & b)
out = Path(__file__).with_name('paquetes_instalados.json')
out.write_text(json.dumps(data, indent=2) + '\n')
print(json.dumps({'results': {k: {'exit': v['exit'], 'count': len(v['references']), 'error': v['stderr']}
                             for k,v in data['profiles'].items()},
                  'common': data.get('common_direct_references')}, indent=2))
