"""Load the v2 evaluation contract (draft until frozen). Standard library only.

The human-readable contract is docs/reports/50_EVAL_CONTRACT_V2_DRAFT.md. Once frozen,
a sidecar <file>.sha256 pins the bytes and the loader refuses changes.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_V2_PATH = ROOT / 'configs/evaluation/v2/contract_v2_draft.json'


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def load_contract_v2(path=CONTRACT_V2_PATH, require_frozen=False):
    path = Path(path)
    pin = path.with_name(path.name + '.sha256')
    if pin.exists():
        if sha256_file(path) != pin.read_text().split()[0]:
            raise ValueError('v2 contract does not match its frozen hash: ' + str(path))
    elif require_frozen:
        raise ValueError('v2 contract is not frozen (missing ' + pin.name + ').')
    contract = json.loads(path.read_text())
    if contract.get('privacy_guarantee_claimed') is not False:
        raise ValueError('The contract must not claim a privacy guarantee.')
    return contract


def aggregate_key(aggregate):
    function, column = aggregate['function'], aggregate.get('column')
    return 'count' if function == 'count' else f'{function}:{column}'


def in_scope(contract, aggregate):
    return any(a['function'] == aggregate['function'] and a.get('column') == aggregate.get('column')
               for a in contract['aggregates'])


def smoothing(contract, aggregate):
    return float(contract['serious_error']['smoothing'][aggregate_key(aggregate)])
