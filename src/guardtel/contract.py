"""Load the frozen GuardTel evaluation contract (standard library only).

The human-readable contract is docs/reports/10_EVAL_CONTRACT.md; code reads
constants only from configs/evaluation/contract_v1.json. Once frozen, a sidecar
file contract_v1.json.sha256 pins the bytes and the loader refuses changes.
"""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONTRACT_PATH = ROOT / 'configs/evaluation/contract_v1.json'


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(2**20), b''):
            h.update(block)
    return h.hexdigest()


def load_contract(path=CONTRACT_PATH, require_frozen=False):
    path = Path(path)
    pin = path.with_name(path.name + '.sha256')
    if pin.exists():
        expected = pin.read_text().split()[0]
        if sha256_file(path) != expected:
            raise ValueError('Contract file does not match its frozen hash: ' + str(path))
    elif require_frozen:
        raise ValueError('Contract is not frozen (missing ' + pin.name + ').')
    contract = json.loads(path.read_text())
    if contract.get('privacy_guarantee_claimed') is not False:
        raise ValueError('The contract must not claim a privacy guarantee.')
    return contract


def tau_abs(contract, aggregate):
    """Floor for an aggregate dict such as {'function': 'sum', 'column': 'IN_BYTES'}."""
    function, column = aggregate['function'], aggregate.get('column')
    key = 'count' if function == 'count' else f'{function}:{column}'
    return contract['serious_error']['tau_abs'][key]
