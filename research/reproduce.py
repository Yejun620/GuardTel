"""PrivBayes plus upstream correlation VAE CPU reproduction pilot."""
import argparse, hashlib, json, time, zipfile, resource
from pathlib import Path
import numpy as np
import pandas as pd
import torch
from research.upstream import activate_upstream
activate_upstream()
from prvtel.models.VAE_corr import VAE
from research.privbayes_backend import load_backend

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
    torch.manual_seed(a.seed); torch.set_num_threads(4)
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
    packets = pd.to_numeric(raw['Packets']).to_numpy(float).clip(0, 65536)
    if not np.isfinite(packets).all(): raise ValueError('Nonfinite packets')
    n = len(raw)
    if n != a.rows: raise ValueError('Pilot requires the configured public fixed archive size')
    offline = out / 'offline'; offline.mkdir()
    source = pd.DataFrame(dict(protocol=proto, port=port, bytes=vals, packets=packets))
    source.to_csv(offline/'source.csv', index=False)
    domains = {'protocol': list(range(4)), 'port': list(range(6))}
    (offline/'domains.json').write_text(json.dumps(domains))
    Describer, Generator, DataType, backend = load_backend()
    describer = Describer(histogram_bins=100)
    privacy_start = time.perf_counter()
    describer.describe_dataset_in_correlated_attribute_mode(
        str(offline/'source.csv'), k=1, epsilon=2,
        attribute_to_datatype={c: DataType.INTEGER for c in source},
        attribute_to_is_categorical={c:c in domains for c in source},
        attribute_to_is_candidate_key={c:False for c in source},
        categorical_attribute_domain_file=str(offline/'domains.json'),
        numerical_attribute_ranges={'bytes':[0,CAP], 'packets':[0,65536]}, seed=a.seed)
    describer.save_dataset_description_to_file(str(retained/'privbayes.json'))
    generator = Generator()
    generator.generate_dataset_in_correlated_attribute_mode(a.rows, str(retained/'privbayes.json'), seed=a.seed+1)
    intermediate = generator.synthetic_dataset[['protocol','port','bytes','packets']].to_numpy(float)
    if not np.isfinite(intermediate).all(): raise ValueError('Nonfinite PrivBayes sample')
    privacy_seconds = time.perf_counter()-privacy_start
    archive_n = a.rows  # explicit public fixed-size archive assumption
    config = dict(input_dim=12, num_conts=2, num_cats_per_col=[4,6], latent_dim=4, hidden_dim=32, device='cpu')
    model = VAE(**config)
    x = torch.tensor(np.column_stack([np.eye(4)[intermediate[:,0].astype(int)], np.eye(6)[intermediate[:,1].astype(int)], np.log1p(intermediate[:,2:4])/np.log1p([CAP,65536])]), dtype=torch.float32)
    losses = []
    for epoch in range(a.epochs):
        total = 0
        for batch in x[torch.randperm(len(x))].split(512):
            model.optimizer.zero_grad()
            pred, mu, logsd = model(batch)
            loss = model.loss(batch, pred, mu, logsd, .01)[0]
            if not torch.isfinite(loss): raise ValueError('Nonfinite loss')
            loss.backward(); model.optimizer.step(); total += loss.item()*len(batch)
        losses.append(total/len(x))
    train_seconds = time.perf_counter()-privacy_start-privacy_seconds
    model.eval()
    def generate(size):
        with torch.no_grad():
            y = torch.cat([model.generate(min(4096,size-i)) for i in range(0,size,4096)]).numpy()
        return np.column_stack([y[:,:4].argmax(1), y[:,4:10].argmax(1), np.expm1(np.clip(y[:,10:12],0,1)*np.log1p([CAP,65536]))])
    generator.generate_dataset_in_correlated_attribute_mode(100000, str(retained/'privbayes.json'), seed=a.seed+2)
    private_large = generator.synthetic_dataset[['protocol','port','bytes','packets']].to_numpy(float)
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
        q['private_representation_large']=answer(private_large,pr,po,archive_n/len(private_large))
        q['private_table']=answer(intermediate,pr,po,archive_n/len(intermediate))
        q['generator_large']=answer(large,pr,po,archive_n/len(large))
        q['serving_draws']=[answer(t,pr,po,archive_n/len(t)) for t in small]
        results.append(q)
    torch.save(model.state_dict(), retained/'model.pt')
    metadata = dict(model=config, protocols=PROTOS, ports=PORTS, byte_edges=EDGES.tolist(), byte_cap=CAP, archive_rows=archive_n, transform='log1p continuous / log1p caps', continuous_caps=[CAP,65536], model_class='prvtel.models.VAE_corr.VAE', epsilon_argument=2, privacy_status='unverified research reproduction', archive_size_assumption='public fixed size; replace-one adjacency intended')
    (retained/'metadata.json').write_text(json.dumps(metadata,indent=2))
    np.savez_compressed(retained/'private_table.npz', table=intermediate)
    sizes={f.name:f.stat().st_size for f in retained.iterdir()}
    manifest=dict(files=sizes, generator_bytes=sizes['model.pt']+sizes['metadata.json'], privbayes_bytes=sizes['privbayes.json']+sizes['metadata.json'], table_bytes=sizes['private_table.npz']+sizes['metadata.json'])
    report=dict(status='PrivBayes + correlation VAE; reduced CPU reproduction', backend=backend, privacy_seconds=privacy_seconds, train_seconds=train_seconds, seed=a.seed, input_member=member, input_rows=n, input_sha256=hashlib.sha256(raw.to_csv(index=False).encode()).hexdigest(), epochs=a.epochs, losses=losses, wall_seconds=time.perf_counter()-start, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, artifacts=manifest, queries=results)
    (out/'results.json').write_text(json.dumps(report,indent=2))
    print(json.dumps({k:v for k,v in report.items() if k not in ('queries','losses')},indent=2))

if __name__ == '__main__': main()
