"""One capture -> flow rows (see ext_flows.py); used with a per-file timeout."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ext_flows import flows
d = flows(sys.argv[1])
if d is not None:
    d.to_csv(sys.argv[2], index=False)
