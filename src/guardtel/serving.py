"""Serving-side context: everything the gate may see (contract §6). Serving-safe.

Loads only the pool cache, reference outputs, model vocabulary and contract.
"""
from .contract import load_contract
from .estimate import pooled_estimate, reference_estimates
from .features import signals
from .pools import load_pools, load_references, load_vocabulary
from .query import validate


class ServingContext:
    def __init__(self, contract=None):
        self.contract = contract or load_contract(require_frozen=True)
        self.archive_rows = self.contract['archive']['rows']
        self.pools, self.pool_manifest = load_pools(self.contract)
        self.references = load_references(self.contract)
        self.vocab = load_vocabulary(self.contract)

    def describe(self, query):
        validate(query)
        est = pooled_estimate(query, self.pools, self.archive_rows)
        refs = reference_estimates(query, self.references, self.archive_rows)
        sig = signals(query, est, refs, self.vocab, self.contract, self.archive_rows)
        sig.update(estimate=est['estimate'], per_pool=est['per_pool'].tolist(),
                   atom_support=est['atom_support'], references=refs)
        return sig
