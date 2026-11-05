"""Dependency-free offline COUNT/bounded-SUM oracle and sample evaluator."""
import math


def evaluate(rows, predicates, *, archive_rows, byte_cap, bytes_field='bytes'):
    """Predicates are (field, operator, value); ranges use inclusive lo, exclusive hi.

    archive_rows must be public or appropriately privatized. Pass len(original)
    only inside the offline oracle. All stages use identical byte clipping.
    """
    if not rows or archive_rows < 0 or not math.isfinite(archive_rows):
        raise ValueError('Require nonempty samples and finite nonnegative archive size')
    if byte_cap <= 0 or not math.isfinite(byte_cap):
        raise ValueError('Require finite positive byte cap')
    for _, op, value in predicates:
        if op not in ('eq', 'range'):
            raise ValueError('Unsupported predicate')
        if op == 'range' and not value[0] < value[1]:
            raise ValueError('Invalid half-open range')
    count, total = 0, 0.0
    for row in rows:
        amount = float(row[bytes_field])
        if not math.isfinite(amount):
            raise ValueError('Nonfinite byte value')
        if all(row[field] == value if op == 'eq' else value[0] <= row[field] < value[1]
               for field, op, value in predicates):
            count += 1
            total += min(byte_cap, max(0, amount))
    scale = archive_rows / len(rows)
    return {'count': count * scale, 'sum_bytes': total * scale}
