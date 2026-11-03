"""Compare developmental archive queries; this is not held-out evaluation."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    base = ROOT / 'runs/nf_unsw_nb15_v2'
    names = ['pilot_nonprivate_seed42', 'pilot_nonprivate_seed42_e50', 'pilot_nonprivate_seed42_e100']
    summaries = [json.loads((base / name / 'summary.json').read_text()) for name in names]
    for key in ('training_reference_sha256', 'seed', 'upstream_commit', 'training_rows', 'training_columns', 'encoded_features'):
        if any(s[key] != summaries[0][key] for s in summaries[1:]):
            raise ValueError(f'Incomparable runs: {key} differs')
    for s in summaries:
        if s['privacy'] != 'none' or not all(s['checks'].values()):
            raise ValueError('Run checks/privacy mismatch')
    queries = [q['query'] for q in summaries[0]['query_diagnostics']]
    indexed = [{q['query']: q for q in s['query_diagnostics']} for s in summaries]
    rows = []
    for query in queries:
        row = {'query': query, 'true': indexed[0][query]['true']}
        for summary, diagnostics in zip(summaries, indexed):
            if diagnostics[query]['true'] != row['true']:
                raise ValueError('Different reference query result')
            row[str(summary['epochs'])] = diagnostics[query]
        rows.append(row)
    note = ('Independent runs initialized with seed 42 on the same 20,000 rows; not checkpoint continuations. '
            'Native beta schedule depends on total epochs, so this compares training budgets with the upstream schedule. '
            'Each run reloads its lowest training reconstruction-loss checkpoint, not necessarily its last epoch. '
            'Queries use the training archive for development only. No held-out fidelity or DP guarantee. '
            'All-flows count is fixed by generated row count; rare queries with true count 1 are unstable. '
            'More epochs do not establish convergence or fix preprocessing/model limitations.')
    out = base / 'epoch_comparison'
    out.mkdir(exist_ok=False)
    (out / 'comparison.json').write_text(json.dumps({'runs': names, 'note': note, 'queries': rows}, indent=2) + '\n')
    lines = ['# Epoch budget comparison', '', note, '', '| Query | True | 20 epochs error | 50 epochs error | 100 epochs error |', '|---|---:|---:|---:|---:|']
    for row in rows:
        errors = [row[str(n)]['relative_error'] for n in (20, 50, 100)]
        cells = ['n/a' if v is None else f'{v:.1%}' for v in errors]
        lines.append(f"| {row['query']} | {row['true']:g} | " + ' | '.join(cells) + ' |')
    report = '\n'.join(lines) + '\n'
    (out / 'report.md').write_text(report)
    print(report)

if __name__ == '__main__':
    main()
