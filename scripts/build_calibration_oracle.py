"""Write development-only exact labels under ignored runs/. Never scores final."""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guardtel.offline_oracle import build

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    print('Offline labels written:',build(a.reference,a.out))
