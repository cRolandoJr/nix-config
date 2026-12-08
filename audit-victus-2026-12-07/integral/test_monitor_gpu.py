#!/usr/bin/env python3
"""Ejecuta metrics.py con sysfs temporal; las FIFO detectan lecturas indebidas."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

candidate = Path(sys.argv.pop(1)).resolve()

class MonitorGpuTest(unittest.TestCase):
    def exercise(self, blocked):
        with tempfile.TemporaryDirectory(prefix='victus-monitor-test-') as folder:
            root = Path(folder)
            drm = root / 'drm'
            hwmon = root / 'hwmon'
            hwmon.mkdir()
            for card, ident in [('card1', '0x743f'), ('card2', '0x1681')]:
                dev = drm / card / 'device'
                (dev / 'hwmon/hwmon0').mkdir(parents=True)
                (dev / 'device').write_text(ident)
                for field, value in [('gpu_busy_percent', '23'), ('hwmon/hwmon0/temp1_input', '45000')]:
                    path = dev / field
                    if card == 'card1' and field == blocked:
                        os.mkfifo(path)
                    else:
                        path.write_text(value)
            src = candidate.read_text()
            src = src.replace('/sys/class/drm', str(drm)).replace('/sys/class/hwmon', str(hwmon))
            fixture = root / 'metrics.py'
            fixture.write_text(src)
            control = os.environ.get('VICTUS_POSITIVE_CONTROL') == '1'
            process = subprocess.Popen([sys.executable, str(fixture), '--base'],
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if control:
                fifo = drm / 'card1/device' / blocked
                deadline = time.monotonic() + 1.5
                while True:
                    try:
                        fd = os.open(fifo, os.O_WRONLY | os.O_NONBLOCK)
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            process.kill()
                            process.communicate()
                            self.fail('control positivo: no hubo lector de la FIFO')
                        time.sleep(0.02)
                os.write(fd, b'23' if blocked == 'gpu_busy_percent' else b'45000')
                os.close(fd)
            try:
                stdout, stderr = process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                self.fail(f'metrics.py leyó el sensor dedicado prohibido: {blocked}')
            self.assertEqual(process.returncode, 0, stderr)
            actual = json.loads(stdout)
            self.assertEqual(actual['dgpu_load'], '23%' if control else '—')
            self.assertEqual(actual['dgpu_temp'], '45°C' if control else '—')
            self.assertEqual(actual['igpu_load'], '23%')
            self.assertEqual(actual['igpu_temp'], '45°C')

    def test_no_lee_carga_dedicada(self):
        self.exercise('gpu_busy_percent')

    def test_no_lee_temperatura_dedicada(self):
        self.exercise('hwmon/hwmon0/temp1_input')

if __name__ == '__main__':
    unittest.main(verbosity=2)
