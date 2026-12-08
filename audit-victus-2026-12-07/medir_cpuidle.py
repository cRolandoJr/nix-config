#!/usr/bin/env python3
"""Mide deltas de residencia cpuidle por CPU durante 30 segundos."""
import csv
import datetime
import pathlib
import time

root = pathlib.Path('/sys/devices/system/cpu')

def snapshot():
    rows = {}
    for cpu in root.glob('cpu[0-9]*'):
        if not cpu.name[3:].isdigit():
            continue
        for state in (cpu / 'cpuidle').glob('state*'):
            try:
                rows[(cpu.name, state.name)] = (
                    (state / 'name').read_text().strip(),
                    int((state / 'time').read_text()),
                    int((state / 'usage').read_text()),
                )
            except (OSError, ValueError):
                continue
    return rows

start = time.monotonic()
before = snapshot()
time.sleep(30)
after = snapshot()
end = time.monotonic()
stamp = datetime.datetime.now().astimezone().isoformat()
with pathlib.Path(__file__).with_name('cpuidle.csv').open('w', newline='') as output:
    writer = csv.writer(output)
    writer.writerow(['timestamp_end', 'duration_s', 'cpu', 'state', 'name',
                     'time_delta_us', 'usage_delta'])
    for key in sorted(before.keys() & after.keys()):
        old, new = before[key], after[key]
        if old[0] == new[0]:
            writer.writerow([stamp, round(end - start, 3), *key, new[0],
                             new[1] - old[1], new[2] - old[2]])
print(f'{len(before.keys() & after.keys())} estados, {end - start:.2f} segundos')
