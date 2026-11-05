"""Coverage-only report using public schema, never records or oracle answers."""
import collections,hashlib,json
from pathlib import Path
import numpy as np
from research.workload import coverage
from research.representations import public_edges


def main():
    directory=Path('research/workloads/v1')
    blob=(directory/'queries.json').read_bytes();m=json.loads((directory/'manifest.json').read_text())
    assert hashlib.sha256(blob).hexdigest()==m['queries_sha256']
    queries=json.loads(blob);report={}
    for method in ('uniform_counts','log_counts','uniform_counts_group_sums','log_counts_group_sums','group_counts_sums'):
        arrays={'counts':np.zeros(24 if method=='group_counts_sums' else 2400)}
        if method!='group_counts_sums':arrays['edges']=public_edges('log' if method.startswith('log') else 'uniform')
        if method.endswith('sums'):arrays['sums']=np.zeros(24)
        report[method]={}
        for split in m['counts']:
            report[method][split]={agg:dict(collections.Counter(coverage(q,arrays) for q in queries if q['split']==split and q['aggregate']==agg)) for agg in ('count','sum_bytes')}
    (directory/'coverage.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
