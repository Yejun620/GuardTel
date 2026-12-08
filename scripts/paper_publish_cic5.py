"""Publish completed five-seed aggregate evidence, never scored query records."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.paper_common import FLAGS, now, read, sha, verify, write
from scripts.paper_publish_closeout import aggregate_only, scored

NAME = 'paper_cic_five_seed_2026-12-08_v2'
SOURCE = ROOT / 'runs' / NAME
DEST = ROOT / 'docs/results' / NAME


def publish():
    protocol = ROOT / 'configs' / NAME / 'protocol.json'
    p = read(protocol)
    verify(p['files'])
    verify(p['protected_files'])
    assert read(SOURCE / 'completed.json')['status'] == 'completed'
    assert read(SOURCE / 'cpu/final5seed/completed.json')['status'] == 'completed'
    DEST.mkdir(parents=True, exist_ok=True)
    files, sources = {}, {}

    def add(source, name):
        value = aggregate_only(name, read(source))
        assert not scored(value)
        write(DEST / name, value)
        files[name] = sha(DEST / name)
        sources[name] = dict(source=str(source.relative_to(ROOT)), source_sha256=sha(source))

    for name in ('completed.json', 'gpu_completed.json'):
        add(SOURCE / name, name)
    add(SOURCE / 'cpu/final5seed/evaluation/summary.json', 'evaluation_summary.json')
    add(SOURCE / 'cpu/final5seed/resources/results.json', 'serving_resources.json')
    costs = []
    for job in p['jobs']:
        source = SOURCE / 'jobs' / job['id'] / 'completed.json'
        add(source, 'jobs/' + job['id'] + '.json')
        done = read(source)
        costs.append(dict(id=job['id'], family=job['family'], seed=job['seed'],
                          epochs=job['epochs'], seconds=done['seconds'],
                          torch_peak_allocated_mib=done['result']['torch_peak_mib'],
                          process_peak_gpu_mib=read(SOURCE / 'monitor' / (job['id'] + '.json'))['peak_mib']))
    write(DEST / 'training_costs.json', dict(rows=costs,
        scope='Four additional fits; earlier 42/43/44 checkpoints reused. Shared-host wall times, not exclusive GPU costs.', **FLAGS))
    files['training_costs.json'] = sha(DEST / 'training_costs.json')
    write(DEST / 'manifest.json', dict(status='completed', files=files, sources=sources,
        protocol_sha256=sha(protocol), scope=p['scope'],
        native_and_tvae_training_seeds=[42,43,44,48,49], copula_fits_per_archive=1,
        resource_children=45, numeric_evidence='paper/results/draft7_evidence.json',
        per_question_labels_included=False, raw_archives_included=False,
        generated_banks_included=False, weights_included=False, utc=now(), **FLAGS))
    print(dict(status='published_aggregates', files=len(files), scored_examples_exported=0))


if __name__ == '__main__':
    publish()
