#!/usr/bin/env python3
"""Compara transacciones de SQLite sobre bases sintéticas, no la base real."""
import json
import os
from pathlib import Path
import sqlite3
import statistics
import subprocess
import sys
import tempfile
import time

OUT = Path(__file__).resolve().parent
SCHEMA = 'CREATE TABLE samples (ts REAL NOT NULL, cpu_temp REAL, cpu_load REAL, gpu_temp REAL, igpu_temp REAL, ssd_temp REAL, down_bps REAL, up_bps REAL, top_process TEXT)'
ROW = (45., 12., None, 40., 39., 1000., 500., 'prueba')
SAMPLES = 120
EXISTING = 4490

def stats():
    result = {}
    for line in Path('/proc/self/io').read_text().splitlines():
        key, _, value = line.partition(':')
        result[key] = int(value)
    return result

def run(mode):
    batch_size = {'immediate': 1, 'batch3': 3, 'batch12': 12}[mode]
    with tempfile.TemporaryDirectory(prefix='.sqlite-bench-', dir=OUT) as folder:
        dbpath = Path(folder) / 'history.sqlite3'
        db = sqlite3.connect(dbpath)
        db.execute(SCHEMA)
        db.execute('CREATE INDEX samples_ts ON samples(ts)')
        base = time.time() - EXISTING * 5
        db.executemany('INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?)',
                       ((base + i * 5, *ROW) for i in range(EXISTING)))
        db.commit()
        initial = stats()
        started = time.perf_counter()
        visibility = None
        for i in range(SAMPLES):
            stamp = base + (EXISTING + i) * 5
            db.execute('INSERT INTO samples VALUES (?,?,?,?,?,?,?,?,?)', (stamp, *ROW))
            db.execute('DELETE FROM samples WHERE ts < ?', (stamp - 86400,))
            if (i + 1) % batch_size == 0:
                db.commit()
            if i == 10:
                reader = sqlite3.connect(f'file:{dbpath}?mode=ro', uri=True)
                visibility = reader.execute('SELECT COUNT(*) FROM samples').fetchone()[0]
                reader.close()
        db.commit()
        elapsed = time.perf_counter() - started
        final = stats()
        count = db.execute('SELECT COUNT(*) FROM samples').fetchone()[0]
        mode_actual = db.execute('PRAGMA journal_mode').fetchone()[0]
        synchronous = db.execute('PRAGMA synchronous').fetchone()[0]
        db.close()
        assert count == EXISTING + SAMPLES
        return dict(mode=mode, seconds=round(elapsed, 4), rows=count,
                    visible_after_11=visibility, journal_mode=mode_actual,
                    synchronous=synchronous, write_bytes=final['write_bytes']-initial['write_bytes'],
                    syscw=final['syscw']-initial['syscw'])

if len(sys.argv) == 2:
    print(json.dumps(run(sys.argv[1])))
else:
    results = []
    for mode in ['immediate', 'batch12', 'batch12', 'immediate', 'immediate', 'batch12']:
        p = subprocess.run([sys.executable, __file__, mode], capture_output=True, text=True, check=True)
        result = json.loads(p.stdout)
        results.append(result)
        print(json.dumps(result), flush=True)
    (OUT / 'sqlite_benchmark.json').write_text(json.dumps(results, indent=2) + '\n')
