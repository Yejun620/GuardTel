"""Create development definitions only; no records, oracle or model access."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.calibration_workload import prepare
if __name__=='__main__':
    queries=prepare();print({role:len(qs) for role,qs in queries.items()})
