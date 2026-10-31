"""CPU regressions for dependency resolution; no VAE training or final queries."""
import csv
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from prvtel_privbayes_runtime import audit_dependencies


class PrivBayesCompatibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='privbayes-compat-tests-', dir=ROOT / 'runs')
        cls.folder = Path(cls.temp.name)
        cls.fixture = cls.folder / 'telemetry.csv'
        cls.columns = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
                       'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS']
        cls.rows = [[(53, 443, 8080)[i % 3], (53, 443)[i % 2], (6, 17)[i % 2],
                     64 * (1 + i % 23), 32 * (1 + i % 17), 1 + i % 11, 1 + i % 7,
                     10 * (1 + i % 19)] for i in range(128)]
        with cls.fixture.open('w') as handle:
            writer = csv.writer(handle); writer.writerow(cls.columns); writer.writerows(cls.rows)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def run_cli(self, source, output, *extra):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', OMP_NUM_THREADS='1',
                   OPENBLAS_NUM_THREADS='1', MKL_NUM_THREADS='1')
        return subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/run_prvtel_privbayes.py'),
                               '--input', str(source), '--out', str(output), *extra],
                              cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)

    def test_native_noise_generation_and_output_protection(self):
        outputs = []
        for eps in ('1', '2'):
            output = self.folder / ('epsilon' + eps)
            run = self.run_cli(self.fixture, output, '--epsilon', eps)
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            report = json.loads((output / 'manifest.json').read_text())
            self.assertEqual(report['status'], 'completed')
            self.assertEqual(report['generated_rows'], 128)
            self.assertEqual(report['columns'], self.columns)
            self.assertEqual(report['parameters']['histogram_bins'], 100)
            self.assertEqual(report['runtime']['cpu_workers'], 1)
            self.assertFalse(report['privacy_guarantee_validated'])
            loaded = report['runtime']['loaded_modules']
            self.assertIn('/external/PrvTel/scripts/privbayes/DataSynthesizer/', loaded['DataSynthesizer.DataDescriber'])
            self.assertIn('/site-packages/DataSynthesizer/lib/', loaded['DataSynthesizer.lib.PrivBayes'])
            outputs.append((output / 'synthetic.csv').read_bytes())
        self.assertNotEqual(outputs[0], outputs[1], 'Positive epsilon should affect the exercised noise path.')
        original = hashlib.sha256((output / 'manifest.json').read_bytes()).hexdigest()
        repeat = self.run_cli(self.fixture, output)
        self.assertNotEqual(repeat.returncode, 0)
        self.assertEqual(original, hashlib.sha256((output / 'manifest.json').read_bytes()).hexdigest())

    def test_optional_ip_encoding_roundtrip(self):
        source = self.folder / 'with-ip.csv'
        with source.open('w') as handle:
            writer = csv.writer(handle)
            writer.writerow(['IPV4_SRC_ADDR', *self.columns])
            writer.writerows([[f'192.0.2.{1 + i % 3}', *row] for i, row in enumerate(self.rows)])
        output = self.folder / 'ip-output'
        result = self.run_cli(source, output, '--ip-cols', 'IPV4_SRC_ADDR')
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        with (output / 'synthetic.csv').open() as handle:
            generated = list(csv.DictReader(handle))
        self.assertEqual(len(generated), 128)
        for row in generated:
            self.assertIn(str(ipaddress.IPv4Address(row['IPV4_SRC_ADDR'])), ['192.0.2.1', '192.0.2.2', '192.0.2.3'])

    def test_zero_noise_mode_is_rejected(self):
        output = self.folder / 'must-not-exist'
        result = self.run_cli(self.fixture, output, '--epsilon', '0')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('positive', result.stderr)
        self.assertFalse(output.exists())

    def test_mixed_package_import_is_rejected(self):
        code = "import sys;sys.path.insert(0,'scripts');import DataSynthesizer;from prvtel_privbayes_runtime import load_runtime;load_runtime()"
        result = subprocess.run([sys.executable, '-B', '-c', code], cwd=ROOT,
                                capture_output=True, text=True, timeout=10)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('already imported', result.stderr)

    def test_source_drift_is_rejected(self):
        config = json.loads((ROOT / 'configs/prvtel_privbayes_compat.json').read_text())
        config['installed_files']['lib/PrivBayes.py'] = '0' * 64
        altered = self.folder / 'unapproved-config.json'
        altered.write_text(json.dumps(config))
        with self.assertRaisesRegex(RuntimeError, 'Unaudited source change'):
            audit_dependencies(altered)


if __name__ == '__main__':
    unittest.main()
