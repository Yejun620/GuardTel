"""Build the standalone demo from public committed aggregates, never records."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COMMIT = '2efdbd681717e1a4417780bef1baeea20c1c60d8'
sources = []


def read(path):
    raw = subprocess.check_output(['git', 'show', f'{COMMIT}:{path}'], cwd=ROOT)
    sources.append({'path': path, 'commit': COMMIT,
                    'sha256': hashlib.sha256(raw).hexdigest()})
    return json.loads(raw)


cutoff = read('docs/results/mean_cutoff_v1/summary.json')['roles']['cutoff_test']['operating_points']
simple = read('docs/results/simple_evidence_v1/summary.json')
integer = read('docs/studies/25_integer_noise_utility/results/summary.json')
points = []
for target, label, unit, scale in [('sum_bytes', 'Totals', 'million bytes', 1_000_000),
                                   ('mean_duration', 'Averages', 'minutes', 60_000)]:
    rows = [row for key, row in integer['matched_exact_checks'].items()
            if key.startswith('full_') and key.endswith(target)]
    assert len(rows) == 5 and all(r['matched_answer_count'] == 28 for r in rows)
    def fraction(x):
        return Fraction(x['numerator'], x['denominator'])
    before = [float(fraction(r['adaptive_sum_absolute_error']) / 28 / scale) for r in rows]
    after = [float(fraction(r['projected_sum_absolute_error']) / 28 / scale) for r in rows]
    reduction = [100 * float(fraction(r['mae_reduction_fraction'])) for r in rows]
    points.append({'target': target, 'label': label, 'unit': unit,
                   'before': before, 'after': after, 'reduction': reduction,
                   'matched': 28, 'replicates': 5})
data = {'source_commit': COMMIT, 'sources': sources, 'cutoff': cutoff,
        'fallback': simple['metrics'], 'storage': simple['storage'], 'precision': points,
        'new_experiments_executed': 0}
template = (HERE / 'demo_template.html.in').read_text()
script = (HERE / 'demo_app.js').read_text()
encoded = json.dumps(data, separators=(',', ':'), ensure_ascii=False).replace('</', '<' + chr(92) + '/')
output = template.replace('@@DEMO_DATA@@', encoded).replace('@@DEMO_SCRIPT@@', script)
assert not re.search(r'@@[A-Z_]+@@|\{\{[A-Z_]+\}\}', output)
(HERE / 'mini_demo.html').write_text(output)
print(json.dumps({'output': str(HERE / 'mini_demo.html'), 'source_blobs': len(sources),
                  'new_experiments_executed': 0, 'bytes': len(output.encode())}))
