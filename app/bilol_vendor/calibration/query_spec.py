"""Strict numeric QuerySpec semantics, shared by serving and the offline oracle."""
import json
import math
import operator

FIELDS = ('L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES',
          'IN_PKTS', 'OUT_PKTS', 'FLOW_DURATION_MILLISECONDS')
OPS = dict(eq=operator.eq, ne=operator.ne, lt=operator.lt, le=operator.le,
           gt=operator.gt, ge=operator.ge)


def validate_query(query):
    if not isinstance(query, dict) or set(query) != {'id', 'aggregate', 'predicates'}:
        raise ValueError('Query requires exactly id, aggregate and predicates')
    if not isinstance(query['id'], str) or not query['id'].strip():
        raise ValueError('Query id must be nonempty')
    agg = query['aggregate']
    if not isinstance(agg, dict) or set(agg) != {'function', 'column'}:
        raise ValueError('Malformed aggregate')
    function, column = agg['function'], agg['column']
    if function not in ('count', 'sum', 'mean') or (column is not None if function=='count' else column not in FIELDS):
        raise ValueError('Unsupported aggregate or column')
    predicates = query['predicates']
    if not isinstance(predicates, list) or len(predicates)>3:
        raise ValueError('At most three predicates are supported')
    columns = []
    for p in predicates:
        if not isinstance(p, dict) or set(p) != {'column', 'operator', 'value'}:
            raise ValueError('Malformed predicate')
        if p['column'] not in FIELDS or p['operator'] not in OPS:
            raise ValueError('Unsupported predicate field/operator')
        if type(p['value']) not in (int, float) or abs(p['value'])>2**63-1 or not math.isfinite(p['value']):
            raise ValueError('Predicate value must be finite numeric, not boolean')
        columns.append(p['column'])
    if len(set(columns)) != len(columns):
        raise ValueError('Predicates must use distinct fields')
    return query


def canonical(query):
    validate_query(query)
    predicates = [dict(p, value=int(p['value']) if float(p['value']).is_integer() else p['value'])
                  for p in query['predicates']]
    return json.dumps(dict(aggregate=query['aggregate'], predicates=sorted(
        predicates, key=lambda p:(p['column'],p['operator'],p['value']))), sort_keys=True, separators=(',',':'), allow_nan=False)


def validate_rows(rows):
    if not rows:
        raise ValueError('Rows must be nonempty')
    for row in rows:
        if set(row) != set(FIELDS) or any(type(v) is not int or not 0<=v<=2**63-1 for v in row.values()):
            raise ValueError('Rows require exactly eight nonnegative integer fields')
        if row['PROTOCOL']>255 or any(row[c]>65535 for c in FIELDS[:2]):
            raise ValueError('Protocol/port outside public field range')


def answer(rows, query, reference_rows):
    """COUNT/SUM scale to public reference N; MEAN pools qualifying sample rows."""
    validate_query(query)
    if not rows or type(reference_rows) is not int or reference_rows<=0:
        raise ValueError('Nonempty sample and positive public archive count required')
    selected = [row for row in rows if all(OPS[p['operator']](row[p['column']],p['value']) for p in query['predicates'])]
    agg = query['aggregate'];fn=agg['function']
    total=sum(row[agg['column']] for row in selected) if fn!='count' else len(selected)
    value=((total if reference_rows==len(rows) else total*reference_rows/len(rows))
           if fn in ('count','sum') else total/len(selected) if selected else None)
    return dict(query_id=query['id'],estimate=value,defined=value is not None,
                synthetic_support=len(selected),sample_rows=len(rows),archive_rows=reference_rows)
