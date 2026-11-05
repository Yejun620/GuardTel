"""Four-arm synthetic integration only; never loads telemetry or scores a suite."""
import argparse
import json
from pathlib import Path
import numpy as np
from research import count_adapters as counts
from research import generator_adapters as gen
from research.nf_ton_iot import serving_encoding
from research.ton_workload import build


def run(out):
    encoding = serving_encoding()
    domain = dict(protocol=4, port=6, bytes=len(encoding['byte_edges']) - 1,
                  packets=len(encoding['packet_edges']) - 1)
    rng = np.random.default_rng(107)
    rows = np.column_stack([rng.integers(n, size=48) for n in domain.values()])
    measured = counts.measure(rows, domain, [list(domain)], public_n=48, epsilon=2., seed=7)
    source = gen.common_input(measured, encoding=encoding)
    generator = gen.fit_generator(source, hidden=8, latent=2, epochs=2,
                                  training_rows=128, batch_size=32, serving_draws=128)
    queries = [q for q in build() if q['split'] == 'development']
    hybrid = gen.fit_hybrid(source, generator, queries, byte_cap=16384)
    pgm = gen.fit_pgm_shared(measured, source, iterations=200)
    out.mkdir(parents=True, exist_ok=False)
    records = []
    for name, state in [('flat', source), ('generator', generator), ('hybrid', hybrid), ('pgm_full_grid_control', pgm)]:
        folder = out / name
        size = counts.save(state, folder, encoding=encoding)
        loaded = counts.load(folder)
        for q in [{}, {'protocol': [0]}, {f: [0] for f in domain}]:
            np.testing.assert_allclose(counts.answer(state, q), counts.answer(loaded, q), atol=1e-7)
        records.append(dict(arm=name, complete_retained_bytes=size,
                            input_release_sha256=state['private_input']['release_sha256'],
                            measurement_sha256=state['private_input']['measurement_sha256'],
                            source_epsilon=state['private_input']['ledger']['epsilon_total'],
                            additional_epsilon=state['private_input']['downstream_epsilon']))
    result = dict(scope='invented 48-row fixture on public categorical domain; no real-data benchmark',
                  records=records, hybrid_summary_fields=[s['fields'] for s in hybrid['summaries']],
                  real_records_loaded=False, real_queries_scored=False)
    (out / 'smoke_result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True, help='New temporary or ignored directory')
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    if args.out.resolve().is_relative_to(root) and not args.out.resolve().is_relative_to(root / 'research/runs'):
        raise ValueError('Synthetic artifacts must stay temporary or under ignored research/runs')
    if args.out.exists():
        raise FileExistsError(args.out)
    run(args.out)
