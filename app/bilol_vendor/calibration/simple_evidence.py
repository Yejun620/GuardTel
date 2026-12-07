"""Auxiliary-free variance/retained-evidence policies; no learned-model imports."""
from .gate_features import validate_feature
from .query_spec import validate_query
from .retained_evidence import bounds, contradicts

THRESHOLD = .02
SEEDS = (12104729, 12130363, 12155921, 12181081, 12206369)
ARMS = ('answer_all', 'simple_variance', 'simple_summary_veto',
        'simple_summary_fallback', 'summary_only')


def freeze(queries, features, evidence):
    indexed = {f['query_id']: validate_feature(f) for f in features}
    ids = {q['id'] for q in queries}
    if not queries or len(ids) != len(queries) or len(indexed) != len(features) or set(indexed) != ids:
        raise ValueError('Complete unique query/features required')
    sets = {name: [] for name in ARMS}
    estimates = {name: {} for name in ARMS}
    intervals = {}
    for query in queries:
        validate_query(query)
        i = query['id']
        feature = indexed[i]
        interval = bounds(evidence, query)
        intervals[i] = interval
        simple = feature['defined'] and feature['relative_se'] is not None and feature['relative_se'] <= THRESHOLD
        supported = simple and not contradicts(feature['estimate'], interval)
        exact = interval['exact'] and interval['truth_defined'] is True
        accepted = dict(answer_all=feature['defined'], simple_variance=simple,
            simple_summary_veto=supported, simple_summary_fallback=exact or supported,
            summary_only=exact)
        for name, yes in accepted.items():
            value = interval['estimate'] if name == 'summary_only' or (name == 'simple_summary_fallback' and exact) else feature['estimate']
            estimates[name][i] = value
            if yes:
                if value is None:
                    raise ValueError('Cannot accept an undefined estimate')
                sets[name].append(i)
    return dict(sets={k: sorted(v) for k, v in sets.items()}, estimates=estimates,
                intervals=intervals, offline_oracle_accessed=False)
