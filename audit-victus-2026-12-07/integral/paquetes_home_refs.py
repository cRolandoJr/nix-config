#!/usr/bin/env python3
"""Desciende al home-manager-path del perfil instalado antes de comparar."""
import json
from pathlib import Path
import subprocess

directory = Path(__file__).resolve().parent
previous = json.loads((directory / 'paquetes_instalados.json').read_text())
home = previous['profiles']['home']['references']
paths = [p for p in home if p.endswith('-home-manager-path')]
assert len(paths) == 1, paths
p = subprocess.run(['nix-store', '--query', '--references', paths[0]],
                   capture_output=True, text=True, timeout=30)
data = {'home_path': paths[0], 'exit': p.returncode, 'stderr': p.stderr}
if p.returncode == 0:
    refs = sorted(p.stdout.splitlines())
    system = set(previous['profiles']['sistema']['references'])
    data['home_references'] = refs
    data['common'] = sorted(system & set(refs))
    data['control_python_home'] = any('-python3-' in x for x in refs)
    data['control_system'] = len(system) > 0
(directory / 'paquetes_home_refs.json').write_text(json.dumps(data, indent=2) + '\n')
print(json.dumps({k: v for k, v in data.items() if k != 'home_references'}, indent=2))
