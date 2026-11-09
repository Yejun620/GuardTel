"""Reserve new public MEAN identities before corrected calibration selection."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.mean_workload import prepare
if __name__=='__main__':
    study,queries,_=prepare();print('Reserved',len(queries),'MEAN queries before redesign selection.')
