#!/usr/bin/env python3
"""Compara los diagnósticos del verificador antes y después del cambio de tapa."""
import pathlib
import re
import shutil
import subprocess
import tempfile

repo = pathlib.Path('/home/rolando/projects/nix-config')
root = repo / 'dotfiles/hypr/.config/hypr'
baseline = subprocess.run(['git', 'show', 'HEAD:dotfiles/hypr/.config/hypr/configs/binds.lua'],
                          cwd=repo, capture_output=True, text=True, check=True).stdout
with tempfile.TemporaryDirectory(prefix='hypr-verify-') as tmp:
    base = pathlib.Path(tmp) / 'base'
    new = pathlib.Path(tmp) / 'new'
    shutil.copytree(root, base)
    shutil.copytree(root, new)
    (base / 'configs/binds.lua').write_text(baseline)
    results = {}
    for label, path in [('base', base), ('actual', new)]:
        result = subprocess.run(['Hyprland', '--config', str(path / 'hyprland.lua'), '--verify-config'],
                                capture_output=True, text=True, timeout=30)
        text = result.stdout + result.stderr
        errors = sorted(re.findall(r"unknown config key '[^']+'|unknown field '[^']+'", text))
        results[label] = (result.returncode, errors)
        print(f'{label}: exit={result.returncode}, diagnosticos={len(errors)}')
    if results['base'] != results['actual']:
        print('base:', results['base'])
        print('actual:', results['actual'])
        raise SystemExit(1)
    print('Los diagnósticos coinciden con el baseline.')
