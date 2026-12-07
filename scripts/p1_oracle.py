"""P1-5/P1-6: executor parity and offline calibration truths (OFFLINE ONLY).

1. Parity: numpy executor vs team_demo.execute_query on all calibration and
   development queries, on the raw archive and on one saved 20k synthetic output.
2. Truths: calibration truth and true support -> runs/oracle/calibration_v1_truth.json.
3. Sanity: development truths must equal examples/development_evaluation/development_truth.json.
No model estimate is computed here. The final suite is not read.
"""
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from guardtel.contract import load_contract, sha256_file  # noqa: E402
from guardtel.executor import ColumnarTable  # noqa: E402
from guardtel.oracle import load_archive, support_bin, truths  # noqa: E402
from guardtel.team_demo import execute_query  # noqa: E402
from guardtel.query import COLUMNS  # noqa: E402


def rows_of(table):
    arrays = [table.arrays[c].tolist() for c in COLUMNS]
    return [dict(zip(COLUMNS, values)) for values in zip(*arrays)]


def parity(table, queries, archive_rows):
    rows = rows_of(table)
    mismatches, t_list, t_np = [], 0.0, 0.0
    for q in queries:
        t0 = time.perf_counter(); ref = execute_query(rows, q, archive_rows); t1 = time.perf_counter()
        new = table.execute(q, archive_rows); t2 = time.perf_counter()
        t_list += t1 - t0; t_np += t2 - t1
        same = (ref['defined'] == new['defined'] and ref['synthetic_support'] == new['synthetic_support'])
        if same and ref['defined']:
            a, b = ref['estimate'], new['estimate']
            same = a == b if q['aggregate']['function'] != 'mean' else abs(a - b) <= 1e-9 * max(abs(a), 1.0)
        if not same:
            mismatches.append({'id': q['id'], 'reference': ref['estimate'], 'numpy': new['estimate']})
    return {'queries': len(queries), 'mismatches': mismatches,
            'ms_per_query_list': round(1000 * t_list / len(queries), 3),
            'ms_per_query_numpy': round(1000 * t_np / len(queries), 3)}


def main():
    contract = load_contract()
    n = contract['archive']['rows']
    cal_path = ROOT / contract['suites']['calibration']['path']
    calibration = json.loads(cal_path.read_text())['queries']
    development = json.loads((ROOT / contract['suites']['development']['path']).read_text())['queries']
    archive = load_archive(contract)
    synthetic = ColumnarTable.from_csv(ROOT / 'examples/development_evaluation/native_nonprivate_seed42.csv')
    report = {'parity_raw_archive': parity(archive, calibration + development, n),
              'parity_saved_synthetic_seed42': parity(synthetic, calibration + development, n)}

    dev_truth = json.loads((ROOT / 'examples/development_evaluation/development_truth.json').read_text())['answers']
    dev = truths(development, contract, archive)
    report['development_truth_mismatches'] = [k for k, v in dev_truth.items() if dev[k]['truth'] != v]

    cal = truths(calibration, contract, archive)
    histogram, undefined = {}, 0
    for q in calibration:
        k = str(len(q['predicates'])); agg = q['aggregate']['function']
        b = support_bin(cal[q['id']]['true_support'], contract)
        histogram.setdefault(k, {}).setdefault(agg, {}).setdefault(b, 0)
        histogram[k][agg][b] += 1
        undefined += not cal[q['id']]['defined']
    supports = [v['true_support'] for v in cal.values()]
    trigger = contract['calibration']['revision_trigger']
    zero_share = sum(s == 0 for s in supports) / len(supports)
    big_share = sum(s >= 100 for s in supports) / len(supports)
    report['calibration_support'] = {
        'by_complexity_aggregate_bin': histogram, 'undefined_mean_truths': undefined,
        'zero_support_share': round(zero_share, 4), 'support100_share': round(big_share, 4),
        'revision_triggered': zero_share > trigger['max_zero_support_share'] or big_share < trigger['min_support100_share']}

    out = ROOT / 'runs/oracle/calibration_v1_truth.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'calibration_sha256': sha256_file(cal_path),
                               'archive_sha256': contract['archive']['sha256'],
                               'serving_use_permitted': False, 'privacy_guarantee_claimed': False,
                               'answers': cal}, indent=1) + '\n')
    report['truth_file'] = str(out.relative_to(ROOT))
    report['truth_sha256'] = sha256_file(out)
    (ROOT / 'runs/p1').mkdir(parents=True, exist_ok=True)
    (ROOT / 'runs/p1/oracle_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: (v if k.startswith('calibration') or k.startswith('truth') or k == 'development_truth_mismatches'
                          else {kk: (len(vv) if kk == 'mismatches' else vv) for kk, vv in v.items()})
                      for k, v in report.items()}, indent=1))
    ok = (not report['development_truth_mismatches']
          and not report['parity_raw_archive']['mismatches']
          and not report['parity_saved_synthetic_seed42']['mismatches'])
    sys.exit(0 if ok else 1)


if __name__ == '__main__':
    main()
