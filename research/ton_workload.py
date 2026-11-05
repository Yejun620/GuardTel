"""Public count definitions/compiler only: never loads telemetry or scores queries."""
import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path

from research.nf_ton_iot import load_config, serving_encoding

FAMILIES = {
    'development': [[], ['protocol'], ['bytes'], ['protocol', 'port'],
                    ['bytes', 'packets'], ['protocol', 'port', 'bytes']],
    'validation': [['port'], ['protocol', 'bytes'], ['port', 'packets'],
                   ['protocol', 'bytes', 'packets']],
    'final': [['packets'], ['protocol', 'packets'], ['port', 'bytes'],
              ['protocol', 'port', 'packets'], ['port', 'bytes', 'packets'],
              ['protocol', 'port', 'bytes', 'packets']],
}


def blob(value):
    return (json.dumps(value, sort_keys=True, indent=2) + '\n').encode()


def sha(value):
    return hashlib.sha256(value).hexdigest()


def compile_query(query, cfg=None):
    """Compile after-clipping semantic predicates to category membership sets.

    Malformed definitions raise ValueError. Valid predicates that cannot be
    represented exactly return an unsupported status and conditions=None.
    No within-bin interpolation, OTHER broadening or source-data inspection.
    """
    cfg = cfg or load_config()
    if not isinstance(query, dict) or query.get('aggregate') != 'count' or not isinstance(query.get('predicates'), list):
        raise ValueError('Require a count query with a predicate list')
    conditions = {}
    for p in query['predicates']:
        if not isinstance(p, dict) or set(p) != {'field', 'op', 'value'}:
            raise ValueError('Predicate must specify exactly field/op/value')
        field, op, value = p['field'], p['op'], p['value']
        if field not in cfg['fields']:
            raise ValueError('Unknown semantic field')
        if field in ('protocol', 'port'):
            if op not in ('eq', 'in'):
                return dict(status='unsupported_category_operator', conditions=None)
            choices = value if op == 'in' else [value]
            if not isinstance(choices, list):
                raise ValueError('Membership requires a list')
            labels = cfg['protocol_labels'] if field == 'protocol' else cfg['port_labels']
            selected = []
            for choice in choices:
                if field == 'protocol' and not isinstance(choice, str):
                    raise ValueError('Protocol values are public semantic labels')
                if field == 'port' and not (type(choice) is int or choice == 'OTHER'):
                    raise ValueError('Port is a public integer label or OTHER')
                if choice not in labels:
                    return dict(status='unsupported_unrepresented_category', conditions=None)
                selected.append(labels.index(choice))
        else:
            edges = cfg['byte_edges' if field == 'bytes' else 'packet_edges']
            if op == 'range':
                if not isinstance(value, list) or len(value) != 2 or any(type(v) is not int for v in value):
                    raise ValueError('Range requires two integer endpoints')
                lo, hi = value
            elif op in ('lt', 'ge', 'eq'):
                if type(value) is not int:
                    raise ValueError('Numeric threshold requires an integer')
                lo, hi = {'lt': (0, value), 'ge': (value, edges[-1]), 'eq': (value, value + 1)}[op]
                # Thresholds outside the clipped public support are exact empty/full cases.
                if op == 'lt' and value < 0:
                    lo = hi = 0
                if op == 'ge' and value > edges[-1]:
                    lo = hi = edges[-1]
            else:
                return dict(status='unsupported_numeric_operator', conditions=None)
            if lo > hi:
                raise ValueError('Reversed numeric range')
            lo, hi = max(0, min(lo, edges[-1])), max(0, min(hi, edges[-1]))
            if lo == hi:
                selected = []
            elif lo not in edges or hi not in edges:
                return dict(status='unsupported_partial_bin', conditions=None)
            else:
                selected = [i for i, (a, b) in enumerate(zip(edges[:-1], edges[1:])) if a >= lo and b <= hi]
        selected = set(selected)
        conditions[field] = selected if field not in conditions else conditions[field] & selected
    return dict(status='supported', conditions={f: sorted(conditions[f]) for f in cfg['fields'] if f in conditions})


def catalogs(cfg):
    def pred(field, op, value):
        return dict(field=field, op=op, value=value)
    return {
        'protocol': [pred('protocol', 'eq', x) for x in cfg['protocol_labels']]
                    + [pred('protocol', 'in', ['TCP', 'UDP'])],
        'port': [pred('port', 'eq', x) for x in cfg['port_labels']]
                + [pred('port', 'in', [22, 53, 80, 443])],
        'bytes': [pred('bytes', 'range', x) for x in [[0, 64], [64, 1024], [1024, 16384], [16384, cfg['byte_cap'] + 1]]],
        'packets': [pred('packets', 'range', x) for x in [[0, 4], [4, 32], [32, 1024], [1024, cfg['packet_cap'] + 1]]],
    }


def build(cfg=None):
    cfg = cfg or load_config()
    catalog = catalogs(cfg)
    queries = []
    seen = set()
    for split, families in FAMILIES.items():
        for fields in families:
            family = '+'.join(fields) or 'ALL'
            if family in seen:
                raise ValueError('A field family crosses splits')
            seen.add(family)
            for predicates in itertools.product(*(catalog[f] for f in fields)):
                definition = dict(aggregate='count', predicates=list(predicates))
                identifier = 'ton-count-v1-' + sha(blob(definition))[:20]
                queries.append(dict(id=identifier, family=family, split=split, **definition))
    if len({q['id'] for q in queries}) != len(queries):
        raise ValueError('Duplicate definitions or ID collision')
    return queries


def artifacts():
    cfg = load_config()
    queries = build(cfg)
    compiled = [dict(id=q['id'], **compile_query(q, cfg)) for q in queries]
    if any(c['status'] != 'supported' for c in compiled):
        raise ValueError('Generated workload contains an unsupported predicate')
    # No equivalent queries under different IDs/families should bias aggregate metrics.
    if len({json.dumps(c['conditions'], sort_keys=True) for c in compiled}) != len(compiled):
        raise ValueError('Duplicate compiled condition sets')
    query_blob, compiled_blob = blob(queries), blob(compiled)
    manifest = dict(version=1, name='ton-count-v1', scope='public definitions only; zero answers evaluated',
                    experiment_status='draft; measurement/selection/final execution not frozen',
                    queries_sha256=sha(query_blob), compiled_sha256=sha(compiled_blob),
                    encoding_sha256=sha(json.dumps(serving_encoding(cfg), sort_keys=True, separators=(',', ':')).encode()),
                    source_config_sha256=sha(Path(__file__).with_name('nf_ton_iot_source_config.json').read_bytes()),
                    compiler_sha256=sha(Path(__file__).read_bytes()),
                    families=FAMILIES, counts=dict(collections.Counter(q['split'] for q in queries)),
                    counts_by_arity={s: dict(collections.Counter(str(len(q['predicates'])) for q in queries if q['split'] == s)) for s in FAMILIES},
                    encoding=serving_encoding(cfg), domain={'protocol': 4, 'port': 6, 'bytes': len(cfg['byte_edges']) - 1, 'packets': len(cfg['packet_edges']) - 1},
                    semantics='COUNT after clipping; half-open numeric intervals; category membership; no partial bins; OTHER is a whole group',
                    split_unit='complete constrained-field family; four-field family final only',
                    evaluation_policy='uniform query weights within split; report arity/support strata; validation selects once; final once after new plan freeze',
                    limitations='not evidence of unseen mathematical predicates relative to earlier research; new definitions/splits on new source; no independent-traffic claim')
    return {'queries.json': query_blob, 'compiled.json': compiled_blob, 'manifest.json': blob(manifest)}


def export(out):
    content = artifacts()
    out.mkdir(parents=True, exist_ok=False)
    for name, value in content.items():
        (out / name).write_bytes(value)
    print(json.dumps(json.loads(content['manifest.json'])['counts'], sort_keys=True))


def verify(folder):
    expected = artifacts()
    if {p.name for p in folder.iterdir()} != set(expected):
        raise ValueError('Unexpected workload files')
    for name, value in expected.items():
        if (folder / name).read_bytes() != value:
            raise ValueError(f'Workload/compiler provenance changed: {name}')
    print('Verified public workload, encoding, compiler and compiled-condition bytes; no data accessed')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--out', type=Path, help='New definition directory; refuses overwrite')
    mode.add_argument('--verify', type=Path)
    args = parser.parse_args()
    verify(args.verify) if args.verify else export(args.out)
