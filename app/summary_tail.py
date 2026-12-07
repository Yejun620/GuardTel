"""Serving-safe retained byte overflow totals. Explicitly NON-PRIVATE.

Keeps historical box noise and count answers unchanged. Exact tail excess is
additional retained state and removes clipping bias, not summary noise.
"""
import json
import math
from pathlib import Path

from studio.guard3 import EDGES, Summary, _box_test, bucket_clip, fits


class TailSummary(Summary):
    def __init__(self, path):
        super().__init__(path)
        document = json.loads(Path(path).read_text())
        if self.meta.get('privacy_guarantee_claimed') is not False:
            raise ValueError('Tail totals are non-private; privacy metadata must say false')
        self.tail = document['tail_excess']
        if any(not math.isfinite(v) or v < 0 for v in self.tail.values()):
            raise ValueError('Invalid retained excess sum')

    def answer(self, query, with_noise=False):
        function = query['aggregate']['function']
        if function != 'sum':
            if function != 'count':
                raise ValueError('Tail summary supports COUNT and SUM only')
            return super().answer(query, with_noise)
        if not fits(query):
            return (None, None) if with_noise else None
        tests = [_box_test(p) for p in query.get('predicates', [])]
        total, variance = 0.0, 0.0
        for box, (_, noisy_sum) in self.cells.items():
            if all(test(box) for test in tests):
                excess = self.tail.get('|'.join(map(str, box)), 0)
                total += noisy_sum + excess
                variance += 2 * (bucket_clip(box[2]) / self.meta['epsilon_sum']) ** 2
        result = max(0.0, total)
        return (result, math.sqrt(variance)) if with_noise else result
