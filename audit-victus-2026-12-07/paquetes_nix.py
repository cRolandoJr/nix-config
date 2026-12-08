#!/usr/bin/env python3
"""Compara derivaciones de paquetes de sistema y Home Manager, sin builds."""
import datetime
import json
from pathlib import Path
import subprocess
import time

out = Path(__file__).with_name('integral')
attrs = {
    'sistema': '.#nixosConfigurations.victus.config.environment.systemPackages',
    'home': '.#nixosConfigurations.victus.config.home-manager.users.rolando.home.packages',
}
data = {'timestamp': datetime.datetime.now().astimezone().isoformat(), 'evaluations': {}}
for label, attr in attrs.items():
    started = time.monotonic()
    p = subprocess.run(['nix', 'eval', '--offline', '--json', attr, '--apply',
                        'xs: map (p: { name = p.name; drv = p.drvPath; }) xs'],
                       capture_output=True, text=True, timeout=180)
    data['evaluations'][label] = {'exit': p.returncode, 'seconds': round(time.monotonic() - started, 3)}
    if p.returncode != 0:
        data['evaluations'][label]['error'] = p.stderr[:500]
        continue
    data['evaluations'][label]['packages'] = json.loads(p.stdout)
if all('packages' in x for x in data['evaluations'].values()):
    groups = {key: {p['drv']: p['name'] for p in value['packages']}
              for key, value in data['evaluations'].items()}
    data['shared_exact_derivations'] = [dict(drv=drv, name=groups['sistema'][drv])
        for drv in sorted(groups['sistema'].keys() & groups['home'].keys())]
(out / 'paquetes_nix.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({'evaluations': {k: {x: y for x, y in v.items() if x != 'packages'}
      for k, v in data['evaluations'].items()}, 'shared': data.get('shared_exact_derivations', [])},
      indent=2, ensure_ascii=False))
