"""Offline oracle: true answers and true support on the raw archive (contract §1, §5).

OFFLINE ONLY. Serving modules (executor, estimate, features, baselines, gate,
pools) must never import this module; a test enforces it.
"""
from .contract import ROOT, load_contract, sha256_file
from .executor import ColumnarTable


def load_archive(contract=None):
    contract = contract or load_contract()
    path = ROOT / contract['archive']['path']
    if sha256_file(path) != contract['archive']['sha256']:
        raise ValueError('Archive checksum mismatch: ' + str(path))
    table = ColumnarTable.from_csv(path)
    if table.rows != contract['archive']['rows']:
        raise ValueError('Archive row count mismatch.')
    return table


def truths(queries, contract=None, table=None):
    contract = contract or load_contract()
    table = table or load_archive(contract)
    n = contract['archive']['rows']
    out = {}
    for query in queries:
        r = table.execute(query, n)
        out[query['id']] = {'truth': r['estimate'], 'defined': r['defined'], 'true_support': r['synthetic_support']}
    return out


def support_bin(support, contract):
    for low, high in contract['support_bins']:
        if support >= low and (high is None or support <= high):
            return f'{low}-{high}' if high is not None else f'{low}+'
    raise ValueError(support)

