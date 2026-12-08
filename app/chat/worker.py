"""Retained-only GuardTel worker for the chat demo (JSON lines on stdin/stdout).

Installs the read/import boundary first (raw records, truths, finals and offline modules are denied),
then serves two operations from the retained bundle only:
  {"op": "ask", "query": <backend QuerySpec>}   -> GuardTel hybrid decision + evidence (verified tier)
  {"op": "raw", "query": <chat query>}           -> raw estimate computed on the generated tables (raw tier)
  {"op": "status"}
"""
import json
import math
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
EXTRA_WORDS = ('truth', 'graded', 'reserved_final', 'new_final_', 'final_queries')


def install_boundary():
    from app.final_demo_service import install_boundary as base
    attempts = base()

    def hook(event, args):
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            name = Path(os.fsdecode(args[0])).name.lower()
            if any(w in name for w in EXTRA_WORDS):
                attempts.append(name)
                raise PermissionError('Truth/final reads are unavailable to serving')
    sys.addaudithook(hook)
    return attempts


def clean(x):
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if hasattr(x, 'item'):
        return clean(x.item())
    return x


class Raw:
    """Arbitrary aggregates on the retained generated pools, averaged over pools and scaled to the archive."""

    def __init__(self, service):
        import numpy as np
        self.np = np
        item = service.index['pools']
        path = Path(item['path'])
        path = path if path.is_absolute() else ROOT / path
        with np.load(path) as archive:
            self.cols = {c: archive[c].astype(np.int64) for c in archive.files}
        c = service.contract
        self.k, self.n, self.archive_rows = len(c['pool_seeds']), c['per_pool_rows'], c['archive_rows']
        self.pool = np.repeat(np.arange(self.k), self.n)
        self.cols['TOTAL_BYTES'] = self.cols['IN_BYTES'] + self.cols['OUT_BYTES']
        self.cols['TOTAL_PKTS'] = self.cols['IN_PKTS'] + self.cols['OUT_PKTS']
        from studio.ports import CATEGORY_BY_PORT
        self.cat_by_port = CATEGORY_BY_PORT

    def column(self, name):
        np = self.np
        if name in ('DST_CATEGORY', 'SRC_CATEGORY'):
            if name not in self.cols:
                ports = self.cols['L4_DST_PORT' if name.startswith('DST') else 'L4_SRC_PORT']
                uniq, inv = np.unique(ports, return_inverse=True)
                labels = np.array([self.cat_by_port.get(int(p), 'Other') for p in uniq], dtype=object)
                self.cols[name] = labels[inv]
            return self.cols[name]
        return self.cols[name]

    def mask(self, preds):
        np = self.np
        m = np.ones(self.k * self.n, dtype=bool)
        for p in preds:
            col = self.column(p['column'])
            op = p['op']
            if op == 'in':
                m &= np.isin(col, p['values'])
            elif op == 'not_in':
                m &= ~np.isin(col, p['values'])
            elif op == 'between':
                m &= (col >= p['values'][0]) & (col <= p['values'][1])
            else:
                v = p['value']
                m &= {'eq': col == v, 'ne': col != v, 'lt': col < v, 'le': col <= v, 'gt': col > v, 'ge': col >= v}[op]
        return m

    def agg(self, fn, values, matched):
        np = self.np
        scale = self.archive_rows / self.n
        if fn == 'count':
            return matched * scale
        if fn == 'share':
            return matched / self.n
        if fn == 'sum':
            return float(values.sum()) * scale
        if values.size == 0:
            return None
        if fn == 'distinct':
            return float(len(np.unique(values)))
        return float({'mean': np.mean, 'median': np.median, 'min': np.min, 'max': np.max}[fn](values))

    def ask(self, q):
        np = self.np
        m = self.mask(q['predicates'])
        fn, col = q['function'], q['column']
        vals = self.column(col) if col else None
        support = [int((m & (self.pool == p)).sum()) for p in range(self.k)]
        out = dict(pools=self.k, rows_per_pool=self.n, scale=self.archive_rows / self.n,
                   support=sum(support) / self.k)
        if not q['group_by']:
            per = []
            for p in range(self.k):
                sel = m & (self.pool == p)
                per.append(self.agg(fn, vals[sel] if vals is not None else np.empty(0), int(sel.sum())))
            per = [v for v in per if v is not None]
            out.update(value=sum(per) / len(per) if per else None, per_pool=per)
            return out
        keys = self.column(q['group_by'])
        table = {}
        for p in range(self.k):
            sel = m & (self.pool == p)
            kk = keys[sel]
            vv = vals[sel] if vals is not None else None
            for key in np.unique(kk):
                hit = kk == key
                v = self.agg(fn, vv[hit] if vv is not None else np.empty(0), int(hit.sum()))
                if v is not None:
                    table.setdefault(key.item() if hasattr(key, 'item') else key, []).append(v)
        fill = fn in ('count', 'sum', 'share')
        rows = [(k, (sum(v) + (0 if not fill else 0)) / (self.k if fill else len(v))) for k, v in table.items()]
        rows.sort(key=lambda r: r[1], reverse=(q['order'] != 'asc'))
        out.update(value=None, groups=len(rows), table=rows[:q['limit'] or 10])
        return out


def main():
    attempts = install_boundary()
    from app.backend_api import UnifiedBackend, response
    backend = UnifiedBackend('hybrid')
    service = backend.hybrid
    raw = Raw(service)
    status = dict(ready=True, engine='hybrid', archive_rows=service.contract['archive_rows'],
                  threshold=service.threshold, pools=raw.k, rows_per_pool=raw.n,
                  boundary='Python audit hooks in a separate worker; not an OS sandbox', privacy_guarantee_claimed=False)
    print(json.dumps(clean(status)), flush=True)
    witness = None
    temporal = None
    temporal_path = os.environ.get('GUARDTEL_TEMPORAL_BUNDLE')
    for line in sys.stdin:
        try:
            req = json.loads(line)
            op = req.get('op')
            if op == 'status':
                res = dict(ok=True, status=status, forbidden_attempts=list(attempts))
            elif op == 'ask':
                h = service.ask(req['query'])
                rec = response(req['query'], 'hybrid', backend.versions, backend.contract, h, None)
                res = dict(ok=True, record=rec, evidence=h)
            elif op == 'raw':
                res = dict(ok=True, result=raw.ask(req['query']))
            elif op == 'witness':        # Sunghyun's four-model engine (PrvTel output only), loaded on first use
                if witness is None:
                    from app.witness_engine import WitnessEngine
                    witness = WitnessEngine()
                res = dict(ok=True, result=witness.ask_chat(req['query']))
            elif op == 'temporal':
                if not temporal_path:
                    res = dict(ok=True, result=dict(decision='ABSTAIN', reason='no_temporal_bundle', value=None))
                else:
                    if temporal is None:
                        from app.temporal_guard import TemporalArchive
                        temporal = TemporalArchive.from_file(temporal_path)
                    res = dict(ok=True, result=temporal.ask(req['kind'], req['profile'], req['start'], req['end']))
            else:
                raise ValueError('unknown op')
            if attempts:
                raise PermissionError('Unexpected forbidden read: ' + ', '.join(map(str, attempts)))
        except Exception as exc:  # report and keep serving
            res = dict(ok=False, error=f'{type(exc).__name__}: {exc}')
        print(json.dumps(clean(res), allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
