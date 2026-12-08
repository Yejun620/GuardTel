"""Reuse the pinned v2 CPU policies on the third source without changing them."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import types

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts.paper_cic_gpu_common import *


def boundary():
    from scripts.paper_serving_worker import boundary as base
    denied = base()
    archive = (ROOT / read(DEFS / 'protocol.json')['archive']['path']).resolve()
    old_external = archive.parent
    def audit(event, args):
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            raw = (path == archive or path == old_external / 'source_rows.npy' or
                (old_external in path.parents and path.suffix in ('.zip', '.partial')))
            labels = any(word in path.parts for word in ('offline_labels', 'evaluation', 'analysis'))
            if raw or labels:
                denied.append(str(path)); raise PermissionError('CIC serving cannot read original rows or labels')
    sys.addaudithook(audit)
    return denied


def adapter():
    # Only path injection in an isolated child; all policy arithmetic stays pinned.
    source = ROOT / 'scripts/paper_cpu_extension_worker.py'
    impl = types.ModuleType('scripts._cic_cpu_policy')
    impl.__file__ = str(source)
    exec(compile(source.read_text(), str(source), 'exec'), impl.__dict__)
    impl.OUT = OUT; impl.DEFS = OUT / 'evaluation_config'
    impl.queries = lambda workload: read(DEFS / 'queries.json')
    impl.feature_path = feature_path
    impl.install_boundary = boundary
    return impl


def configure():
    p = read(DEFS / 'protocol.json'); verify(p['files']); verify(p['protected_files'])
    banks = {}; retained = dict(p['retained_files'])
    copula = read(OUT / 'copula/completed.json')
    for seed in SEEDS:
        kinds = {}
        for family in ('native', 'tvae'):
            result = read(OUT / 'jobs' / f'cic_{family}_{seed}' / 'completed.json')['result']
            if result['archive']['sha256'] != p['archive']['sha256']: raise ValueError('Cross-archive bank')
            if result['generated_rows'] != 100000: raise ValueError('Wrong bank size')
            kinds[family] = result['bank']; retained[result['bank']] = result['bank_sha256']
        entry = next(x for x in copula['banks'] if x['seed'] == seed)
        kinds['copula'] = entry['path']; retained[entry['path']] = entry['sha256']
        banks[str(seed)] = kinds
    verify(retained)
    p['retained_files'] = retained
    p['cohorts'] = {COHORT: dict(dataset=DATASET, archive=p['archive'],
        primary_generator='PrvTel eight-field non-private adaptation', banks=banks)}
    path = OUT / 'evaluation_config/protocol.json'
    if path.exists():
        if read(path) != p: raise ValueError('Evaluation inventory changed')
    else: write(path, p, exclusive=True)


def child(action, base=None):
    command = [PYTHON, '-B', str(Path(__file__).resolve()), '--action', action]
    if base: command += ['--base', base]
    subprocess.run(command, cwd=ROOT, env=ENV, check=True)


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--action'); parser.add_argument('--base')
    args = parser.parse_args()
    if args.action:
        impl = adapter()
        if args.action == 'extract': impl.extract_action(COHORT, 'transfer')
        elif args.action == 'summary': impl.summary_features('transfer')
        elif args.action == 'decide': impl.decide_action(COHORT, 'transfer', args.base)
        else: raise ValueError(args.action)
        return
    configure(); impl = adapter()
    child('extract'); child('summary')
    # These read only calibration rows. Evaluation labels are generated after all seals.
    for base in ('grid', 'histogram'): impl.calibrate(COHORT, 'transfer', base)
    for base in ('grid', 'histogram'): child('decide', base)
    for base in ('grid', 'histogram'):
        path = OUT / f'evaluation/transfer/{COHORT}_{base}.json'
        if not path.exists(): impl.summarize(COHORT, 'transfer', base)
    p = read(DEFS / 'protocol.json'); verify(p['files']); verify(p['protected_files'])
    rows = []
    for base in ('grid', 'histogram'):
        rows += read(OUT / f'evaluation/transfer/{COHORT}_{base}.json')['rows']
    write(OUT / 'evaluation/summary.json', dict(status='completed', dataset=p['dataset'], seeds=SEEDS,
        rows=rows, scope=p['scope'], protocol_sha256=sha(DEFS / 'protocol.json'),
        serving_raw_reads=0, serving_label_reads=0, utc=now(), **FLAGS), exclusive=True)


if __name__ == '__main__': main()
