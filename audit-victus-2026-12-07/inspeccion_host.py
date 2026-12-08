#!/usr/bin/env python3
"""Inspección puntual: guarda solo campos y salidas técnicas seleccionadas."""
import datetime
import json
from pathlib import Path
import re
import signal
import subprocess
import time

out = Path(__file__).with_name('integral')
out.mkdir(exist_ok=True)

def run(args, timeout=20):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return {'exit': p.returncode, 'stdout': p.stdout, 'stderr': p.stderr[:500]}
    except (OSError, subprocess.TimeoutExpired) as e:
        return {'error': str(e)}

data = {'timestamp': datetime.datetime.now().astimezone().isoformat(), 'mounts': {}}
for target in ['/', '/home', '/nix', '/var/log']:
    data['mounts'][target] = run(['findmnt', '-n', '-o', 'TARGET,FSTYPE,OPTIONS', '-T', target])
data['disk_free'] = run(['df', '-B1', '/nix'])
data['nix_generations'] = run(['nix-env', '--list-generations', '-p', '/nix/var/nix/profiles/system'])
config = run(['nix', 'config', 'show', '--json'])
if config.get('exit') == 0:
    parsed = json.loads(config['stdout'])
    data['nix_config'] = {key: parsed[key]['value'] for key in
        ['max-jobs', 'cores', 'auto-optimise-store', 'sandbox', 'max-substitution-jobs'] if key in parsed}
else:
    data['nix_config_error'] = config.get('stderr', config.get('error'))

services = ['libvirtd.service', 'libvirt-guests.service', 'podman.socket', 'podman.service',
            'systemd-oomd.service', 'ananicy-cpp.service', 'NetworkManager.service',
            'k3s.service', 'ollama.service', 'lactd.service']
data['services'] = {}
props = ['ActiveState', 'SubState', 'UnitFileState', 'Triggers', 'TriggeredBy',
         'Wants', 'Requires', 'After', 'MemoryCurrent', 'CPUUsageNSec']
for unit in services:
    args = ['systemctl', 'show', unit]
    for prop in props:
        args.extend(['-p', prop])
    data['services'][unit] = run(args)

virsh = run(['virsh', '-c', 'qemu:///system', 'list', '--all', '--name'])
data['libvirt_domain_count'] = len([s for s in virsh.get('stdout', '').splitlines() if s.strip()]) if virsh.get('exit') == 0 else None
data['libvirt_query_exit'] = virsh.get('exit', virsh.get('error'))
def interrupted(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(sig, interrupted)
gpu_status = Path('/sys/bus/pci/devices/0000:03:00.0/power/runtime_status')
before = gpu_status.read_text().strip()
collector = run(['systemctl', '--user', 'is-active', 'victus-monitor.service'])
try:
    gl = run(['glxinfo', '-B'])
    data['opengl'] = {'exit': gl.get('exit', gl.get('error')), 'lines': [line for line in gl.get('stdout', '').splitlines()
        if re.search(r'direct rendering|OpenGL (vendor|renderer|core profile version|version)', line, re.I)]}
    va = run(['vainfo', '--display', 'wayland'])
    data['vaapi'] = {'exit': va.get('exit', va.get('error')), 'lines': [line for line in
        (va.get('stdout', '') + va.get('stderr', '')).splitlines() if 'Driver version' in line or 'VAProfile' in line][:30]}
    vk = run(['vulkaninfo', '--summary'], timeout=30)
    data['vulkan'] = {'exit': vk.get('exit', vk.get('error')), 'lines': [line for line in
        vk.get('stdout', '').splitlines() if re.search(r'apiVersion|driverVersion|vendorID|deviceID|deviceName|driverName', line)]}
finally:
    after = gpu_status.read_text().strip()
    data['gpu_runtime'] = {'before_vulkan': before, 'after_vulkan': after}
    if before == 'suspended' and after == 'active' and collector.get('stdout', '').strip() == 'active':
        stopped = run(['systemctl', '--user', 'stop', 'victus-monitor.service'])
        try:
            time.sleep(12)
            data['gpu_runtime']['after_pause'] = gpu_status.read_text().strip()
        finally:
            started = run(['systemctl', '--user', 'start', 'victus-monitor.service'])
            data['gpu_runtime']['collector_stop_exit'] = stopped.get('exit')
            data['gpu_runtime']['collector_start_exit'] = started.get('exit')
data['autostart'] = {}
for directory in [Path('/etc/xdg/autostart'), Path.home() / '.config/autostart']:
    data['autostart'][str(directory)] = sorted(p.name for p in directory.glob('*.desktop'))
data['trace_access'] = {}
for p in [Path('/sys/kernel/tracing/available_events'), Path('/sys/kernel/debug/tracing/available_events')]:
    try:
        with p.open() as stream:
            data['trace_access'][str(p)] = {'read': True, 'positive_control': bool(stream.readline())}
    except OSError as e:
        data['trace_access'][str(p)] = {'read': False, 'errno': e.errno}
(out / 'host.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
print(json.dumps({key: data[key] for key in ['timestamp', 'mounts', 'nix_config', 'libvirt_domain_count',
      'libvirt_query_exit', 'opengl', 'vaapi', 'vulkan', 'autostart', 'trace_access']}, indent=2))
