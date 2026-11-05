"""CPU private-synopsis/VAE pilot; explicitly not full PrvTel reproduction."""
import argparse, hashlib, json, time, zipfile, resource
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE import VAE

PORTS = [0, 22, 53, 80, 443]  # all other ports share a public catch-all category
PROTOS = ['TCP', 'UDP', 'ICMP', 'OTHER']
EDGES = np.array([0, 64, 256, 1024, 4096, 16384, 65536, 262144, 1048577])
CAP = 1048576


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--zip', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--rows', type=int, default=50000)
    p.add_argument('--epochs', type=int, default=20)
    p.add_argument('--seed', type=int, default=7)
    a = p.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=False)
    retained = out / 'retained'; retained.mkdir()
    rng = np.random.default_rng(a.seed); torch.manual_seed(a.seed); torch.set_num_threads(4)
    start = time.perf_counter()
    with zipfile.ZipFile(a.zip) as z:
        member = sorted(n for n in z.namelist() if n.endswith('.csv') and 'external' in n.lower())[0]
        with z.open(member) as f:
            raw = pd.read_csv(f, nrows=a.rows, low_memory=False)
    raw.columns = raw.columns.str.strip()
    proto = raw['Proto'].astype(str).str.strip().map({s:i for i,s in enumerate(PROTOS)}).fillna(3).to_numpy(int)
    port = pd.to_numeric(raw['Dst Pt']).map({v:i for i,v in enumerate(PORTS)}).fillna(len(PORTS)).to_numpy(int)
    def amount(s):
        s = str(s).strip()
        return float(s[:-1]) * 1e6 if s.endswith('M') else float(s)
    vals = raw['Bytes'].map(amount).to_numpy(float).clip(0, CAP)
    if not np.isfinite(vals).all(): raise ValueError('Nonfinite input')
    bins = np.searchsorted(EDGES, vals, side='right') - 1
    shape = (len(PROTOS), len(PORTS)+1, len(EDGES)-1)
    idx = np.ravel_multi_index((proto, port, bins), shape)
    n = len(raw); cells = int(np.prod(shape))
    # Add/remove adjacency. Count vector L1 sensitivity 1; sum vector sensitivity CAP.
    # epsilon=1 for each vector, total epsilon=2. Public domains/clipping.
    counts = np.maximum(0, np.bincount(idx, minlength=cells) + rng.laplace(0, 1, cells))
    sums = np.clip(np.bincount(idx, weights=vals, minlength=cells) + rng.laplace(0, CAP, cells), 0, counts * CAP)
    # Fixed-size private sample; no release of original N. Use noisy count total.
    archive_n = float(counts.sum())
    mids = (EDGES[:-1] + EDGES[1:] - 1) / 2
    def sample_table(size):
        picked = rng.choice(cells, size=size, p=counts/counts.sum())
        pr, po, bi = np.unravel_index(picked, shape)
        return np.column_stack([pr, po, mids[bi]])
    intermediate = sample_table(a.rows)
    config = dict(input_dim=11, num_conts=1, num_cats_per_col=[4,6], latent_dim=4, hidden_dim=32, device='cpu')
    model = VAE(**config)
    x = torch.tensor(np.column_stack([np.eye(4)[intermediate[:,0].astype(int)], np.eye(6)[intermediate[:,1].astype(int)], np.log1p(intermediate[:,2])/np.log1p(CAP)]), dtype=torch.float32)
    losses = []
    for epoch in range(a.epochs):
        total = 0
        for batch in x[torch.randperm(len(x))].split(512):
            model.optimizer.zero_grad()
            pred, mu, logsd = model(batch)
            loss = model.loss(batch, pred, mu, logsd, .01)[0] / len(batch)
            if not torch.isfinite(loss): raise ValueError('Nonfinite loss')
            loss.backward(); model.optimizer.step(); total += loss.item()*len(batch)
        losses.append(total/len(x))
    model.eval()
    def generate(size):
        with torch.no_grad():
            y = torch.cat([model.generate(min(4096,size-i)) for i in range(0,size,4096)]).numpy()
        return np.column_stack([y[:,:4].argmax(1), y[:,4:10].argmax(1), np.expm1(np.clip(y[:,10],0,1)*np.log1p(CAP))])
    large = generate(100000)
    small = [generate(5000) for _ in range(5)]
    # Workload fixed by public categories, before scoring. All queries are diagnostic/dev.
    queries = [(pr,po) for pr in range(4) for po in range(6)]
    truth = np.column_stack([proto,port,vals])
    def answer(table, pr, po, scale):
        m = (table[:,0]==pr)&(table[:,1]==po)
        return [float(m.sum()*scale), float(table[m,2].sum()*scale)]
    results=[]
    for pr,po in queries:
        q = dict(protocol=PROTOS[pr], port_category=PORTS[po] if po<5 else 'OTHER', split='development')
        q['oracle']=answer(truth,pr,po,1)
        q['private_histogram']=[float(counts.reshape(shape)[pr,po].sum()),float(sums.reshape(shape)[pr,po].sum())]
        q['private_table']=answer(intermediate,pr,po,archive_n/len(intermediate))
        q['generator_large']=answer(large,pr,po,archive_n/len(large))
        q['serving_draws']=[answer(t,pr,po,archive_n/len(t)) for t in small]
        results.append(q)
    torch.save(model.state_dict(), retained/'model.pt')
    metadata = dict(model=config, protocols=PROTOS, ports=PORTS, byte_edges=EDGES.tolist(), byte_cap=CAP, archive_rows=archive_n, transform='log1p(bytes)/log1p(cap)', epsilon=2, adjacency='add/remove one flow', delta=0)
    (retained/'metadata.json').write_text(json.dumps(metadata,indent=2))
    np.savez_compressed(retained/'histogram.npz', counts=counts, sums=sums)
    np.savez_compressed(retained/'private_table.npz', table=intermediate)
    sizes={f.name:f.stat().st_size for f in retained.iterdir()}
    manifest=dict(files=sizes, generator_bytes=sizes['model.pt']+sizes['metadata.json'], histogram_bytes=sizes['histogram.npz']+sizes['metadata.json'], table_bytes=sizes['private_table.npz']+sizes['metadata.json'])
    report=dict(status='baseline variant, not full PrvTel reproduction', seed=a.seed, input_member=member, input_rows=n, input_sha256=hashlib.sha256(raw.to_csv(index=False).encode()).hexdigest(), epochs=a.epochs, losses=losses, wall_seconds=time.perf_counter()-start, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, artifacts=manifest, queries=results)
    (out/'results.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('queries','losses')},indent=2))

if __name__ == '__main__': main()
