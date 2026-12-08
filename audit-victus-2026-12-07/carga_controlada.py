#!/usr/bin/env python3
"""A/B/A CPU: prioridad normal/baja; aborto térmico y sin cambios persistentes."""
import csv
import datetime
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import queue
import signal
import statistics
import time

mp.set_start_method('fork')
out = Path(__file__).with_name('integral')
out.mkdir(exist_ok=True)
cpu_temp = next(p for p in Path('/sys/class/hwmon').glob('hwmon*')
                if (p / 'name').read_text().strip() == 'k10temp') / 'temp1_input'
bat = Path('/sys/class/power_supply/BAT0')
hdmi = Path('/sys/class/drm/card1-HDMI-A-1/status')
brightness = Path('/sys/class/backlight/amdgpu_bl2/brightness')
MAX_TEMP_C = 85.0
PHASE_SEC = 30
WORKERS = 12

def read(path):
    return path.read_text().strip()

def worker(stop, result, low_priority):
    if low_priority:
        os.nice(10)
    block = b'victus-cpu-audit' * 256
    n = 0
    while not stop.is_set():
        for _ in range(512):
            hashlib.sha256(block).digest()
        n += 512
    result.put((n, os.getpriority(os.PRIO_PROCESS, 0)))

def stop_signal(signum, frame):
    raise KeyboardInterrupt(f'signal {signum}')

for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
    signal.signal(sig, stop_signal)

if read(bat / 'status') != 'Discharging' or read(hdmi) != 'disconnected':
    raise SystemExit('Se requiere batería y HDMI desconectado')
if int(read(cpu_temp)) / 1000 >= 65:
    raise SystemExit('Temperatura inicial de CPU >= 65 °C; no se inició')
initial_brightness = read(brightness)
summary = []
fields = ['timestamp', 'phase', 'elapsed_s', 'temp_c', 'battery_uw', 'battery_energy_uwh',
          'brightness', 'cpu_psi_some_avg10', 'io_psi_some_avg10']
with (out / 'carga_cpu.csv').open('w', newline='') as file:
    writer = csv.DictWriter(file, fieldnames=fields)
    writer.writeheader()
    for phase, low in [('A1', False), ('B', True), ('A2', False)]:
        stop = mp.Event()
        results = mp.Queue()
        workers = [mp.Process(target=worker, args=(stop, results, low)) for _ in range(WORKERS)]
        times, powers, temperatures = [], [], []
        start = time.monotonic()
        reason = 'completed'
        try:
            for process in workers:
                process.start()
            next_tick, next_sample = time.monotonic(), time.monotonic()
            while time.monotonic() - start < PHASE_SEC:
                next_tick += 0.01
                time.sleep(max(0, next_tick - time.monotonic()))
                now = time.monotonic()
                times.append(max(0, (now - next_tick) * 1000))
                if now >= next_sample:
                    temp = int(read(cpu_temp)) / 1000
                    watts = int(read(bat / 'power_now'))
                    temperatures.append(temp)
                    powers.append(watts)
                    def psi(name):
                        return read(Path('/proc/pressure') / name).splitlines()[0].split()[1].split('=')[1]
                    writer.writerow(dict(timestamp=datetime.datetime.now().astimezone().isoformat(),
                        phase=phase, elapsed_s=round(now-start, 3), temp_c=temp, battery_uw=watts,
                        battery_energy_uwh=read(bat / 'energy_now'), brightness=read(brightness),
                        cpu_psi_some_avg10=psi('cpu'), io_psi_some_avg10=psi('io')))
                    file.flush()
                    if temp >= MAX_TEMP_C:
                        reason = 'temperature_limit'
                        break
                    if read(bat / 'status') != 'Discharging' or read(hdmi) != 'disconnected' or read(brightness) != initial_brightness:
                        reason = 'condition_changed'
                        break
                    next_sample = now + 1
        finally:
            stop.set()
            for process in workers:
                if process.pid is None:
                    continue
                process.join(timeout=3)
                if process.is_alive():
                    process.terminate()
                    process.join(timeout=3)
            counts = []
            for _ in workers:
                try:
                    counts.append(results.get(timeout=0.5))
                except queue.Empty:
                    break
            if reason == 'completed' and (len(counts) != WORKERS or any(p.exitcode != 0 for p in workers)):
                reason = 'worker_error'
            ordered = sorted(times)
            pct = lambda q: ordered[min(len(ordered)-1, int(q * len(ordered)))] if ordered else None
            summary.append(dict(phase=phase, seconds=round(time.monotonic()-start, 3),
                reason=reason, workers=WORKERS, workers_reported=len(counts),
                iterations=sum(count for count, _ in counts),
                reported_nice=sorted(set(nice for _, nice in counts)),
                temp_max_c=max(temperatures, default=None),
                power_mean_w=round(statistics.mean(powers)/1e6, 3) if powers else None,
                probe_p50_ms=pct(.50), probe_p95_ms=pct(.95), probe_p99_ms=pct(.99),
                probe_max_ms=max(times, default=None)))
            (out / 'carga_cpu_resumen.json').write_text(json.dumps(summary, indent=2) + '\n')
            print(json.dumps(summary[-1]), flush=True)
        if reason != 'completed':
            break
        time.sleep(15)
