"""Policy-record validation (contract v2 §5). Standard library only; serving-safe.

One record per (policy, query). A record states what every retained source reported,
the candidate the policy would answer with, and the deployed decision. Truth-derived
fields are forbidden anywhere in the record.

{"query_id": str, "policy": str, "decision": "ANSWER" | "ABSTAIN", "reason": str,
 "candidate": null | {"source": str, "estimate": float >= 0, "risk": float},
 "sources": {name: {"support": "exact" | "approximate" | "unsupported", "estimate": float >= 0 | null}},
 "latency_ms": float >= 0}
"""
import math

REQUIRED = ('query_id', 'policy', 'decision', 'reason', 'candidate', 'sources', 'latency_ms')


def _number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and not math.isnan(x)


def _forbidden_paths(obj, forbidden, path=''):
    if isinstance(obj, dict):
        for k, v in obj.items():
            here = f'{path}.{k}' if path else str(k)
            if k in forbidden:
                yield here
            yield from _forbidden_paths(v, forbidden, here)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _forbidden_paths(v, forbidden, f'{path}[{i}]')


def record_errors(record, contract):
    spec = contract['policy_record']
    errors = [f'forbidden field: {p}' for p in _forbidden_paths(record, set(spec['forbidden_fields']))]
    missing = [k for k in REQUIRED if k not in record]
    if missing:
        return errors + [f'missing fields: {missing}']
    if record['decision'] not in spec['decisions']:
        errors.append(f'decision must be one of {spec["decisions"]}')
    if not _number(record['latency_ms']) or record['latency_ms'] < 0 or math.isinf(record['latency_ms']):
        errors.append('latency_ms must be a finite non-negative number')
    sources = record['sources']
    if not isinstance(sources, dict) or not sources:
        errors.append('sources must be a non-empty object')
        sources = {}
    for name, s in sources.items():
        if not isinstance(s, dict) or s.get('support') not in spec['support_status']:
            errors.append(f'source {name}: support must be one of {spec["support_status"]}')
            continue
        e = s.get('estimate')
        if s['support'] == 'unsupported':
            if e is not None:
                errors.append(f'source {name}: unsupported sources report estimate null')
        elif not (_number(e) and math.isfinite(e) and e >= 0):
            errors.append(f'source {name}: estimate must be finite and non-negative')
    c = record['candidate']
    if c is None:
        if record['decision'] == 'ANSWER':
            errors.append('ANSWER requires a candidate')
    else:
        if not isinstance(c, dict) or set(c) != {'source', 'estimate', 'risk'}:
            return errors + ['candidate must have exactly source, estimate, risk']
        chosen = sources.get(c['source'])
        if chosen is None:
            errors.append(f'candidate source {c["source"]} is not listed in sources')
        elif chosen.get('support') == 'unsupported':
            errors.append('candidate source is unsupported for this query')
        elif chosen.get('estimate') != c['estimate']:
            errors.append('candidate estimate differs from its source estimate')
        if not (_number(c['estimate']) and math.isfinite(c['estimate']) and c['estimate'] >= 0):
            errors.append('candidate estimate must be finite and non-negative')
        if not _number(c['risk']):
            errors.append('candidate risk must be a number (inf allowed, NaN not)')
    return errors


def validate_records(records, contract, query_ids):
    """Raise ValueError unless there is exactly one valid record per query id for a single policy."""
    problems = []
    policies = {r.get('policy') for r in records}
    if len(policies) != 1:
        problems.append(f'expected one policy, found {sorted(map(str, policies))}')
    ids = [r.get('query_id') for r in records]
    if sorted(ids) != sorted(query_ids) or len(set(ids)) != len(ids):
        problems.append('records must cover each query id exactly once')
    for r in records:
        problems += [f'{r.get("query_id")}: {e}' for e in record_errors(r, contract)]
    if problems:
        raise ValueError('Invalid policy records:\n' + '\n'.join(problems[:50]))
    return True
