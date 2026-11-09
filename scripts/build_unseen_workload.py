"""Freeze public-only queries and the already fitted per-query operating rule."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.unseen_workload import prepare

if __name__ == '__main__':
    study, _, queries, _ = prepare()
    print('Prepared', len(queries), 'new development queries across', len(study['families']), 'unused families.')
