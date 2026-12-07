"""CPU OOV backoff using an existing unconditional head; no retraining.

Known-context byte values are supplied by the preserved matched experiments.
Unknown rows share one independent draw stream in both comparison arms.
"""
import numpy as np

from app.context_byte_correction import ContextByteCorrection

BACKOFF_SEED_OFFSET = 7000000


class ByteBackoff:
    def __init__(self, head_dir, base_bundle):
        self.global_corrector = ContextByteCorrection(head_dir, base_bundle, 'unconditional')

    def unknown_mask(self, arrays):
        correction = self.global_corrector
        return ~(np.isin(arrays['L4_DST_PORT'], correction.dst) &
                 np.isin(arrays['PROTOCOL'], correction.proto))

    def apply(self, arrays, preserved_bytes, seed):
        unknown = self.unknown_mask(arrays)
        result = np.asarray(preserved_bytes, dtype=np.int64).copy()
        if result.shape != np.asarray(arrays['IN_BYTES']).shape:
            raise ValueError('Preserved byte array has the wrong shape')
        if len(result) and np.any(result < 0):
            raise ValueError('Byte values must be nonnegative')
        count = int(unknown.sum())
        if count:
            # The unconditional network ignores embeddings. Valid placeholder IDs
            # avoid the historical known-vocabulary mask; no actual category is changed.
            correction = self.global_corrector
            placeholders = dict(L4_DST_PORT=np.full(count, correction.dst[0], dtype=np.int64),
                                PROTOCOL=np.full(count, correction.proto[0], dtype=np.int64),
                                IN_BYTES=np.asarray(arrays['IN_BYTES'])[unknown])
            result[unknown], _ = correction.apply(placeholders, seed + BACKOFF_SEED_OFFSET)
        assert np.array_equal(result[~unknown], np.asarray(preserved_bytes)[~unknown])
        return result, dict(rows=len(result), known_context_rows=len(result)-count,
                            backoff_rows=count, preserved_known_values=True,
                            backoff_seed_offset=BACKOFF_SEED_OFFSET,
                            non_byte_fields_changed=False)
