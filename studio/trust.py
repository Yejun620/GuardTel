"""A simple, honest trust badge (Sunghyun's heuristic, NOT the team's calibrated gate).

Idea borrowed from the team signal study: batch spread measured in units of the
serious-error tolerance max(0.5*|estimate|, floor) separates risky answers far better
than raw support. Floors follow the team contract (10 flows, 49,369 bytes, 10 ms).
Known model weaknesses measured earlier are attached as fixed warnings.
"""
FLOOR = {'count': 10.0, 'share': 10 / 20000, 'sum': 49368.737, 'mean': 10.0}
LEVELS = {'consistent': 'Consistent', 'unstable': 'Unstable', 'thin': 'Too few rows', 'none': 'No data'}


def tolerance(estimate, function):
    return max(0.5 * abs(estimate or 0.0), FLOOR[function])


def assess(result):
    q = result['query']
    f, col = q['aggregate']['function'], q['aggregate'].get('column')
    per = result['per_batch']
    rows_avg = sum(b['matching_rows'] for b in per) / len(per)
    spread = None
    if result['estimate'] is None or all(b['matching_rows'] == 0 for b in per):
        level, why = 'none', 'No generated row matched in any batch; the model has no evidence here.'
    else:
        spread = (result['std'] or 0.0) / tolerance(result['estimate'], f)
        undefined = sum(b['estimate'] is None for b in per)
        if undefined or rows_avg < 5:
            level, why = 'thin', f'Only {rows_avg:.1f} matching rows per batch on average.'
        elif spread > 0.25:
            level, why = 'unstable', f'Batches disagree: spread is {spread:.2f} of the error tolerance.'
        else:
            level, why = 'consistent', f'Batches agree (spread {spread:.2f} of tolerance, {rows_avg:.0f} rows per batch).'
    warnings = []
    cols = {p['column'] for p in q.get('predicates', [])} | {col}
    if 'FLOW_DURATION_MILLISECONDS' in cols:
        warnings.append('Duration is unreliable in this dataset: ~94% of real flows are 0 ms and the rest are '
                        '~4.29M ms (a 32-bit counter artifact).')
    if f == 'sum' and col and 'BYTES' in col:
        warnings.append('Byte totals tend to be UNDER-estimated: the model loses very large flows '
                        '(largest real flow 14.66M bytes vs about 42k generated).')
    if cols & {'L4_SRC_PORT', 'L4_DST_PORT', 'ANY_PORT', 'SRC_SERVICE', 'DST_SERVICE',
               'SRC_CATEGORY', 'DST_CATEGORY'}:
        warnings.append('The model emits far fewer distinct ports than real traffic (14-602 vs 5,764), '
                        'so rare services can be missing or merged.')
    warnings.append('Consistent is not the same as correct: all batches come from one model and can share '
                    'the same bias.')
    return {'level': level, 'label': LEVELS[level], 'reason': why, 'spread': spread,
            'rows_per_batch': rows_avg, 'warnings': warnings}
