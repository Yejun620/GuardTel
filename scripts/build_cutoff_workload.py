"""Reserve independent cutoff and test query identities with a common public mix."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.cutoff_workload import prepare
if __name__=='__main__':
    _,_,queries,_=prepare();print('Reserved',{r:len(q) for r,q in queries.items()})
