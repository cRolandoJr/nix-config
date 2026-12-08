#!/usr/bin/env python3
"""Reintento de la evaluación de Home Manager sin builds durante evaluación."""
import json
from pathlib import Path
import subprocess
import time

out = Path(__file__).with_name('integral')
previous = json.loads((out / 'paquetes_nix.json').read_text())
start = time.monotonic()
p = subprocess.run(['nix', '--option', 'allow-import-from-derivation', 'false',
    'eval', '--offline', '--json', '.#nixosConfigurations.victus.config.home-manager.users.rolando.home.packages',
    '--apply', 'xs: map (p: { name = p.name; drv = p.drvPath; }) xs'],
    capture_output=True, text=True, timeout=180)
data = {'exit': p.returncode, 'seconds': round(time.monotonic()-start, 3), 'stderr': p.stderr}
if p.returncode == 0:
    packages = json.loads(p.stdout)
    system = previous['evaluations']['sistema']['packages']
    by_drv = {x['drv']: x['name'] for x in system}
    data['home_packages'] = packages
    data['shared_exact_derivations'] = [x for x in packages if x['drv'] in by_drv]
(out / 'paquetes_home_sin_ifd.json').write_text(json.dumps(data, indent=2) + '\n')
print(json.dumps({'exit': data['exit'], 'seconds': data['seconds'],
                  'stderr': data['stderr'], 'shared': data.get('shared_exact_derivations')}, indent=2))
