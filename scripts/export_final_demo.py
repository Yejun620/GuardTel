#!/usr/bin/env python3
"""Export retained-only demo state and separate aggregate presentation evidence.

No training, raw archive reads, query scoring or policy changes. The live bundle
uses the original final-evaluated seed42 policy, never a selected followup model.
"""
import hashlib
import json
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
BUNDLE = ROOT / 'artifacts/serving/final_demo_v1'
EVIDENCE = ROOT / 'docs/results/final_demo_2026-11-26.json'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, indent=2, allow_nan=False) + '\n'
    if path.exists():
        if path.read_text() != text:
            raise ValueError('Existing export differs; preserve it: ' + str(path))
    else:
        with path.open('x') as stream:
            stream.write(text)


def main():
    final = ROOT / 'runs/team_final_2026-11-22'
    freeze = json.loads((final / 'freeze.json').read_text())
    source = ROOT / freeze['runtimes']['42']['path'] / 'serving_index.json'
    if sha(source) != freeze['files'][str(source.relative_to(ROOT))]:
        raise ValueError('Original final runtime changed')
    index = json.loads(source.read_text())
    BUNDLE.mkdir(parents=True, exist_ok=True)

    def retained(spec, name):
        original = ROOT / spec['path']
        if sha(original) != spec['sha256']:
            raise ValueError('Original retained evidence changed')
        target = BUNDLE / name
        if target.exists():
            if sha(target) != spec['sha256']:
                raise ValueError('Exported retained evidence differs')
        else:
            shutil.copyfile(original, target)
        return dict(path=str(target.relative_to(ROOT)), sha256=sha(target))

    index['pools'] = retained(index['pools'], 'generated_pools.npz')
    index['references'] = {name: retained(spec, name + '.csv') for name, spec in index['references'].items()}
    index['summary'] = retained(index['summary'], 'summary.json')
    save(BUNDLE / 'serving_index.json', index)
    from app.team_scale import ScaleService
    from app.query_dsl import parse
    service = ScaleService(BUNDLE)
    examples = [
        ('count where IN_BYTES < 65536 and L4_DST_PORT != 27017',
         'Count flows below 64 KiB outside destination port 27017', '목적지 포트가 27017이 아닌 64 KiB 미만 흐름 수'),
        ('count where L4_DST_PORT != 88 and PROTOCOL != 6',
         'Count non-TCP flows outside destination port 88', '목적지 포트가 88이 아닌 비 TCP 흐름 수'),
        ('sum IN_BYTES where L4_DST_PORT != 88 and PROTOCOL != 6',
         'Total bytes for the same non-TCP flows', '같은 비 TCP 흐름들의 총 수신 바이트'),
        ('count where PROTOCOL = 17 and L4_DST_PORT = 53',
         'Count UDP flows to destination port 53', '목적지 포트 53으로 향하는 UDP 흐름 수'),
    ]
    questions = []
    for text, english, korean in examples:
        record = service.ask(parse(text))
        questions.append(dict(text=text, en=english, ko=korean, expected_decision=record['decision']))
    if {q['expected_decision'] for q in questions} != {'ANSWER', 'SUMMARY', 'ABSTAIN'}:
        raise ValueError('Public demo examples no longer exercise all three routes')
    save(BUNDLE / 'questions.json', dict(scope='Previously public development predicates; no correctness labels', questions=questions))
    files = {p.name: dict(sha256=sha(p), bytes=p.stat().st_size) for p in BUNDLE.iterdir()
             if p.is_file() and p.name != 'manifest.json'}
    save(BUNDLE / 'manifest.json', dict(
        version='final-demo-retained-v1', archive_rows=100000, primary_training_seed=42,
        policy='team-scale-tail-precision-v2', source_runtime_sha256=sha(source),
        source_freeze_sha256=sha(final / 'freeze.json'), files=files,
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False,
        sampling='Fixed generated tables; no fresh model generation per request',
        oracle_answers_included=False, model_weights_included=False))
    report_path = final / 'report.json'
    report = json.loads(report_path.read_text())
    values = {p: {k: v['mean'] for k, v in m.items()} for p, m in report['mean_per_seed'].items()}
    sequence = ROOT / 'runs/team_experiment_sequence_2026-11-24'
    followups = []
    for stage in ('stage1_seed_extension', 'stage2_disjoint_archive', 'stage3_log_standard'):
        path = sequence / stage / 'comparison.json'
        result = json.loads(path.read_text())
        entry = dict(stage=stage, scope='development_only', metrics={
            p: {k: v['mean'] for k, v in m.items()} for p, m in result['aggregate']['development'].items()},
            adopted=False, source_sha256=sha(path))
        if 'combined_six_seed_development' in result:
            entry['combined_six_seed'] = {k: v['mean'] for k, v in result['combined_six_seed_development']['hybrid'].items()}
        followups.append(entry)
    save(EVIDENCE, dict(
        scope='Stored aggregate research results, separate from the online worker',
        demo=dict(archive_rows=100000, primary_training_seed=42,
                  retained_MiB=round(sum(v['bytes'] for v in files.values())/2**20, 2)),
        final=dict(unique_queries=144, seeds=[42, 43, 44], metrics=values,
                   source_sha256=sha(report_path), holdout_exhausted=True), followups=followups,
        limitations=['Serious-error rate is measured among answered questions.',
                     'The final comparison improves on G2 at their own fixed coverages; it is not a universal error guarantee.',
                     'Summary-supported queries account for the observed improvement; general queries retain G2 behavior.',
                     'Followup results are development evidence and do not replace the original final evaluation.'],
        privacy_guarantee_claimed=False, paper_numerical_reproduction_claimed=False))
    print(json.dumps(dict(bundle=str(BUNDLE), retained_MiB=round(sum(v['bytes'] for v in files.values())/2**20, 2),
                          routes=[q['expected_decision'] for q in questions], evidence=str(EVIDENCE))))


if __name__ == '__main__':
    main()
