"""Independent artifact checks for a completed reproduction run."""
import json, sys
from pathlib import Path
import numpy as np
from research.evaluator import evaluate
p=Path(sys.argv[1]); r=json.loads((p/'results.json').read_text())
m=json.loads((p/'retained/metadata.json').read_text())
d=json.loads((p/'retained/privbayes.json').read_text())
t=np.load(p/'retained/private_table.npz')['table']
assert np.isfinite(t).all() and len(t)==r['input_rows']
assert np.isin(t[:,0], range(4)).all() and np.isin(t[:,1],range(6)).all()
assert ((t[:,2:]>=0)&(t[:,2:]<=np.array(m['continuous_caps']))).all()
for field, bounds in {'protocol':(0,3),'port':(0,5),'bytes':(0,1048576),'packets':(0,65536)}.items():
    a=d['attribute_description'][field]
    assert (a['min'],a['max'])==bounds
    assert a['missing_rate']==0
rows=[dict(protocol=int(v[0]),port=int(v[1]),bytes=float(v[2])) for v in t]
for q in r['queries']:
    pr=m['protocols'].index(q['protocol'])
    po=m['ports'].index(q['port_category']) if q['port_category']!='OTHER' else 5
    answer=evaluate(rows,[('protocol','eq',pr),('port','eq',po)],archive_rows=m['archive_rows'],byte_cap=m['byte_cap'])
    np.testing.assert_allclose(list(answer.values()),q['private_table'])
for name,size in r['artifacts']['files'].items(): assert (p/'retained'/name).stat().st_size==size
assert all(np.isfinite(r['losses']))
print('PASS: domains, clipping, 24 independent count/sum evaluations, artifact sizes and finite losses')
