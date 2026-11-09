"""Reserve a fixed public-only fresh-query development workload before scoring."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.value_workload import prepare


if __name__ == '__main__':
    study, queries, _ = prepare()
    print('Reserved', len(queries), 'new development identities; role:', study['role'])
