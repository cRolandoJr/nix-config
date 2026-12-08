#!/usr/bin/env python3
"""Captura anónima y puntual de memoria, PSI, ZRAM y temperaturas."""
import datetime
import json
from pathlib import Path

result = {'timestamp': datetime.datetime.now().astimezone().isoformat()}
keys = {'MemTotal', 'MemFree', 'MemAvailable', 'Buffers', 'Cached', 'SwapCached',
        'SwapTotal', 'SwapFree', 'SReclaimable', 'Shmem', 'Dirty', 'Writeback'}
mem = {}
for line in Path('/proc/meminfo').read_text().splitlines():
    name, _, value = line.partition(':')
    if name in keys:
        mem[name + '_kib'] = int(value.split()[0])
result['meminfo'] = mem
for name, path in {'pressure_cpu': '/proc/pressure/cpu', 'pressure_memory': '/proc/pressure/memory',
                   'pressure_io': '/proc/pressure/io', 'swaps': '/proc/swaps',
                   'zram_mm_stat': '/sys/block/zram0/mm_stat',
                   'zram_comp_algorithm': '/sys/block/zram0/comp_algorithm',
                   'zram_disksize': '/sys/block/zram0/disksize',
                   'zswap_enabled': '/sys/module/zswap/parameters/enabled',
                   'thp': '/sys/kernel/mm/transparent_hugepage/enabled',
                   'thp_defrag': '/sys/kernel/mm/transparent_hugepage/defrag',
                   'swappiness': '/proc/sys/vm/swappiness',
                   'overcommit_memory': '/proc/sys/vm/overcommit_memory'}.items():
    try:
        result[name] = Path(path).read_text().strip()
    except OSError as error:
        result[name] = {'errno': error.errno}
result['temperatures'] = []
for hwmon in Path('/sys/class/hwmon').glob('hwmon*'):
    try:
        name = (hwmon / 'name').read_text().strip()
        if name not in ('k10temp', 'nvme', 'spd5118', 'acpitz'):
            continue
        for sensor in hwmon.glob('temp*_input'):
            result['temperatures'].append({'device': name, 'input': sensor.name,
                                          'millidegrees_c': int(sensor.read_text())})
    except (OSError, ValueError):
        continue
Path(__file__).with_name('integral').joinpath('memoria.json').write_text(
    json.dumps(result, indent=2, ensure_ascii=False) + '\n')
print(json.dumps(result, indent=2, ensure_ascii=False))
