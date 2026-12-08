"""Analysis (2): coverage/error against retained bytes for summaries only, model tables only, and
summary-first + both-check (GuardTel) combinations, on the frozen public-broad workload.

Phases: `synopses DS` and `tables DS` are label-free (serving-side features); `analyze` scores them.
Smaller model tables are row prefixes of the existing 100k generated banks (generated rows are i.i.d. draws);
COUNT/SUM are scaled to the 100k archive by ConditionalTable. No generator is retrained or re-sampled.
"""
from paper_review_cpu_common import *  # noqa: F401,F403
import io
import sys as _sys
import numpy as np

D = OUT / 'storage'
SIZES = (6250, 12500, 25000, 50000, 100000)
CAPS_KIB = (32, 64, 128, 256, 512, 1024, 2048, 4096, 8192)
SYN_ROOTS = dict(
    new100k=['runs/paper_submission_cpu_2026-12-05/synopses/new100k', 'runs/paper_cpu_extension_2026-12-06_v1/richer_synopses/new100k'],
    ton100k=['runs/paper_submission_cpu_2026-12-05/synopses/ton100k', 'runs/paper_cpu_extension_2026-12-06_v1/richer_synopses/ton100k'],
    cic100k=['runs/paper_cpu_extension_2026-12-06_v1/external/synopses', 'runs/paper_cpu_closeout_2026-12-08_v1/rich_synopses'])


def candidates(ds):
    out = []
    for root in SYN_ROOTS[ds]:
        for c in read(ROOT / root / 'selection.json')['candidates']:
            out.append(dict(c, family='refined' if 'rich' in root else 'original'))
    return out


def synopses(ds):
    from app.submission_stats import ConditionalSynopsis
    from app.conditional_histogram import HistogramSynopsis
    from scripts.build_submission_synopses import total_bytes
    qs = read(QUERIES); cands = candidates(ds); n = len(qs)
    pts = np.full((len(cands), n), np.nan); status = np.zeros((len(cands), n), 'uint8'); nonempty = np.zeros((len(cands), n), bool)
    for i, c in enumerate(cands):
        eng = (HistogramSynopsis if c['kind'] == 'histogram' else ConditionalSynopsis)(ROOT / c['path'])
        assert total_bytes(ROOT / c['path']) == c['bytes']
        for j, q in enumerate(qs):
            g = eng.evaluate(q)
            if g['point'] is not None and g['certified']:
                pts[i, j] = g['point']
            status[i, j] = 2 if g['empty_certified'] else 1 if g['certified'] else 0
            nonempty[i, j] = bool(g['nonempty_certified'])
        print(ds, 'synopsis', i + 1, len(cands), c['path'], flush=True)
    np.savez_compressed(D / f'synopses_{ds}.npz', points=pts, status=status, nonempty=nonempty)
    write(D / f'synopses_{ds}.json', dict(candidates=cands, sha256=sha(D / f'synopses_{ds}.npz'), label_reads=0, utc=now()))


def nbytes(values):
    buf = io.BytesIO(); np.savez_compressed(buf, values=values); return len(buf.getvalue())


def tables(ds):
    from app.submission_stats import ConditionalTable
    qs = read(QUERIES); banks = read(FIVE / 'config/protocol.json')['cohorts']['cpu_' + ds]['banks']
    seeds = sorted(banks); kinds = ('native', 'tvae', 'copula')
    point = np.full((len(seeds), 3, len(SIZES), len(qs)), np.nan); support = np.zeros(point.shape)
    bsupport = np.zeros((len(seeds), len(SIZES), len(qs))); size = np.zeros((len(seeds), 3, len(SIZES)), 'int64')
    for si, s in enumerate(seeds):
        for ki, k in enumerate(kinds):
            path = ROOT / banks[s][k]; values = np.load(path, allow_pickle=False)['values']; assert values.shape == (100000, 8)
            for ni, n in enumerate(SIZES):
                v = values[:n]; size[si, ki, ni] = path.stat().st_size if n == 100000 else nbytes(v)
                t = ConditionalTable(v, 100000)
                batches = [ConditionalTable(b, 100000) for b in np.array_split(v, 5)] if k == 'native' else []
                for j, q in enumerate(qs):
                    a = t.evaluate(q); support[si, ki, ni, j] = a['support']
                    if a['point'] is not None:
                        point[si, ki, ni, j] = a['point']
                    if batches:
                        bsupport[si, ni, j] = np.mean([b.evaluate(q)['support'] for b in batches])
            print(ds, 'table', s, k, flush=True)
    np.savez_compressed(D / f'tables_{ds}.npz', point=point, support=support, batch_support=bsupport, bytes=size,
                        seeds=np.asarray(seeds), sizes=np.asarray(SIZES))
    write(D / f'tables_{ds}.json', dict(sha256=sha(D / f'tables_{ds}.npz'), banks=banks, label_reads=0, utc=now(),
          note='bytes: actual bank file size at 100k rows; np.savez_compressed size of the row prefix otherwise'))


def metric(points, ta, idx):
    """points: (..., n_questions). Pooled numeric coverage and shown-answer risk on idx."""
    p = points[..., idx]; numeric = np.isfinite(p); wrong = wrong_array(points, ta, .5)[..., idx]
    a = int(numeric.sum()); return dict(answers=a, pairs=int(p.size), coverage=a / p.size, serious=int(wrong.sum()),
                                        risk=int(wrong.sum()) / a if a else None)


def analyze():
    qs = read(QUERIES); fam = np.asarray([q['family'] for q in qs])
    floors = np.asarray([PRIMARY_FLOORS[f] for f in fam]); split = np.asarray([q['split'] for q in qs])
    result = dict(points=[], caps=[], checks=[])
    for ds in DATASETS:
        ta = truth_arrays(qs, read(label_path(ds))['rows'], PRIMARY_FLOORS)
        idx = dict(calibration=(split == 'calibration') & (ta['support'] > 0), evaluation=(split == 'evaluation') & (ta['support'] > 0))
        S = np.load(D / f'synopses_{ds}.npz'); cands = candidates(ds)
        assert [c['path'] for c in cands] == [c['path'] for c in read(D / f'synopses_{ds}.json')['candidates']]
        T = np.load(D / f'tables_{ds}.npz'); P = T['point']; B = T['bytes']; seeds = T['seeds'].tolist()
        # sealed-decision consistency check at 100k rows for primary_off
        with np.load(FIVE / f'serving/fresh/cpu_{ds}_grid.npz') as a:
            mi = a['methods'].tolist().index('primary_off'); sealed = a['points'][:, mi]
        same = np.array_equal(np.isfinite(sealed), np.isfinite(P[:, 0, -1])) and np.allclose(sealed[np.isfinite(sealed)], P[:, 0, -1][np.isfinite(sealed)])
        result['checks'].append(dict(dataset=ds, prefix100k_matches_sealed_primary_points=bool(same))); assert same
        configs = []
        for ci, c in enumerate(cands):
            configs.append(dict(kind='summary_only', label=f"{c['family']}:{c['path'].split('/')[-2]}/{c['path'].split('/')[-1]}",
                                bytes=int(c['bytes']), pts=S['points'][ci][None, :]))
        for ki, k in enumerate(('PrvTel', 'TVAE', 'Copula')):
            for ni, n in enumerate(SIZES):
                configs.append(dict(kind=f'model_only_{k}', label=f'{k} {n} rows', bytes=int(np.median(B[:, ki, ni])),
                                    bytes_range=[int(B[:, ki, ni].min()), int(B[:, ki, ni].max())], pts=P[:, ki, ni]))
        for ci, c in enumerate(cands):
            st = S['status'][ci]; shown = st != 0
            positive = np.isin(fam, ('count', 'sum')) | S['nonempty'][ci]
            for ni, n in enumerate(SIZES):
                prim = P[:, 0, ni]; scale = np.maximum(.5 * np.abs(prim), floors)
                veto = np.maximum(np.abs(P[:, 1, ni] - prim), np.abs(P[:, 2, ni] - prim)) / scale
                present = np.isfinite(prim) & (T['batch_support'][:, ni] > 0)
                allow = present & positive[None, :] & ~shown[None, :] & np.isfinite(veto) & (veto <= 1)
                pts = np.where(allow, prim, np.broadcast_to(S['points'][ci], prim.shape))
                total = B[:, :, ni].sum(axis=1)
                configs.append(dict(kind='guardtel_summary_then_both', label=f"{c['family']}:{c['path'].split('/')[-1]} + 3x{n} rows",
                                    bytes=int(c['bytes'] + np.median(total)), bytes_range=[int(c['bytes'] + total.min()), int(c['bytes'] + total.max())],
                                    pts=pts, added=allow))
        for cfg in configs:
            row = dict(dataset=ds, kind=cfg['kind'], label=cfg['label'], bytes=cfg['bytes'], bytes_range=cfg.get('bytes_range'))
            for sname, ix in idx.items():
                row[sname] = metric(cfg['pts'], ta, ix)
                if 'added' in cfg:
                    add = cfg['added'][:, ix]; bad = wrong_array(cfg['pts'], ta, .5)[:, ix] & add
                    row[sname]['model_added'] = int(add.sum()); row[sname]['model_added_unsafe'] = int(bad.sum())
            result['points'].append(row)
        for cap in CAPS_KIB:
            for kind in sorted({r['kind'] for r in result['points'] if r['dataset'] == ds}):
                feas = [r for r in result['points'] if r['dataset'] == ds and r['kind'] == kind and r['bytes'] <= cap * 1024]
                if not feas:
                    result['caps'].append(dict(dataset=ds, cap_kib=cap, kind=kind, available=False)); continue
                ok = [r for r in feas if r['calibration']['risk'] is not None and r['calibration']['risk'] <= .05]
                pick = max(ok or feas, key=lambda r: (r['calibration']['coverage'], -r['bytes']))
                result['caps'].append(dict(dataset=ds, cap_kib=cap, kind=kind, available=True, label=pick['label'], bytes=pick['bytes'],
                    calibration_risk_target_met=bool(ok), calibration=pick['calibration'], evaluation=pick['evaluation']))
        print(ds, 'configs', len(configs), flush=True)
    result.update(selection_rule='Per cap and family: among configurations whose (median-seed) retained bytes <= cap, choose the one '
        'with the highest calibration-split nonempty numeric coverage among those with calibration shown-answer risk <= 5%; '
        'if none meets 5%, the highest-coverage configuration (flagged). Evaluation-split values are reported for the pick.',
        bytes_accounting='Retained data files only (synopsis directory bytes; generated-table npz bytes); excludes code, configuration, '
        'query files and generator weights, as in the paper Table IV.', sizes=SIZES, caps_kib=CAPS_KIB, utc=now(), **FLAGS)
    write(D / 'storage_results.json', result)


if __name__ == '__main__':
    D.mkdir(parents=True, exist_ok=True)
    cmd = _sys.argv[1]
    if cmd == 'analyze':
        analyze()
    else:
        {'synopses': synopses, 'tables': tables}[cmd](_sys.argv[2])
