"""Retained-only child worker for the presentation demo; never loads evaluation.

The HTTP wrapper and stored aggregate research results are separate from this
process. Install the read/import boundary before loading the serving modules.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUNDLE = ROOT / 'artifacts/serving/final_demo_v1'


def install_boundary():
    attempts = []
    forbidden = [ROOT / p for p in (
        'data', 'runs/oracle', 'runs/team_final_2026-11-22',
        'runs/team_experiment_sequence_2026-11-24',
        'docs/results', 'configs/evaluation/query_split_v1/final_queries.json',
        'configs/integration/team_scale_v2_2026-11-21/reserved_final.json')]

    def hook(event, args):
        if event == 'import' and args[0] in ('guardtel.oracle', 'guardtel.offline'):
            attempts.append(args[0])
            raise PermissionError('Offline imports are unavailable to serving')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if (any(path == p or p in path.parents for p in forbidden)
                    or any(word in path.name.lower() for word in ('truth', 'graded'))):
                attempts.append(str(path))
                raise PermissionError('Original records, truths and evaluator results are unavailable to serving')

    sys.addaudithook(hook)
    try:
        (ROOT / 'data/__demo_boundary_probe__').open()
        raise AssertionError('Raw-read boundary did not activate')
    except PermissionError:
        pass
    try:
        __import__('guardtel.oracle')
        raise AssertionError('Offline-import boundary did not activate')
    except PermissionError:
        pass
    attempts.clear()
    return attempts


def verified_bundle(bundle):
    bundle = Path(bundle).resolve()
    manifest = json.loads((bundle / 'manifest.json').read_text())
    if (manifest['version'] != 'final-demo-retained-v1' or manifest['privacy_guarantee_claimed'] is not False
            or manifest['primary_training_seed'] != 42 or manifest['oracle_answers_included']):
        raise ValueError('Unexpected presentation bundle')
    for name, specification in manifest['files'].items():
        path = bundle / name
        if path.is_symlink() or path.resolve().parent != bundle:
            raise ValueError('Unsafe retained bundle entry')
        if hashlib.sha256(path.read_bytes()).hexdigest() != specification['sha256']:
            raise ValueError('Retained presentation file changed: ' + name)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, default=DEFAULT_BUNDLE)
    args = parser.parse_args()
    sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
    attempts = install_boundary()
    manifest = verified_bundle(args.bundle)
    from app.team_scale import ScaleService
    from app.query_dsl import parse, render
    service = ScaleService(args.bundle)
    print(json.dumps(dict(ready=True, archive_rows=manifest['archive_rows'], training_seed=42,
                          boundary='Python audit hooks and separate worker; not an OS sandbox',
                          forbidden_attempts=attempts, privacy_guarantee_claimed=False)), flush=True)
    for line in sys.stdin:
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or set(request) != {'text'} or not isinstance(request['text'], str) or len(request['text']) > 2000:
                raise ValueError('Enter one COUNT or SUM(IN_BYTES) query')
            query = parse(request['text'])
            if query['aggregate']['function'] not in ('count', 'sum'):
                raise ValueError('This integrated demo supports COUNT and SUM(IN_BYTES). MEAN is a separate research path.')
            record = service.ask(query)
            if attempts:
                raise PermissionError('Serving attempted to read offline state')
            record['query_text'] = render(query)
            print(json.dumps(dict(ok=True, record=record, scored=False), allow_nan=False), flush=True)
        except (ValueError, PermissionError) as error:
            print(json.dumps(dict(ok=False, error=str(error))), flush=True)


if __name__ == '__main__':
    main()
