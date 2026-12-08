"""Build the ToN-IoT-v3 time pilot (OFFLINE, private): 40,000 flows sampled uniformly at random from all
27,520,260 rows (so day/hour shares follow the archive), 8 NetFlow fields + DAY (UTC date index) + HOUR (0-23)
+ ATTACK (label text). Output: /home/claude/private/time/ton_pilot.csv (never committed)."""
import hashlib, json, subprocess
from pathlib import Path
import numpy as np, pandas as pd

ZIP = '/mnt/user-data/uploads/02934b58528a226b_NFV3DATA-A11964_A11964.zip'
MEMBER = '02934b58528a226b_NFV3DATA-A11964_A11964/data/NF-ToN-IoT-v3.csv'
OUT = Path('/home/claude/private/time')
BASE = ['L4_SRC_PORT', 'L4_DST_PORT', 'PROTOCOL', 'IN_BYTES', 'OUT_BYTES', 'IN_PKTS', 'OUT_PKTS',
        'FLOW_DURATION_MILLISECONDS']
N, TOTAL, SEED = 40000, 27520260, 20261206

def main():
    rng = np.random.default_rng(SEED)
    keep = np.sort(rng.choice(TOTAL, N, replace=False))
    p = subprocess.Popen(['unzip', '-p', ZIP, MEMBER], stdout=subprocess.PIPE)
    parts, off = [], 0
    for c in pd.read_csv(p.stdout, usecols=BASE + ['FLOW_START_MILLISECONDS', 'FLOW_END_MILLISECONDS', 'Attack'],
                         chunksize=2_000_000):
        idx = keep[(keep >= off) & (keep < off + len(c))] - off
        parts.append(c.iloc[idx])
        off += len(c)
    assert off == TOTAL, off
    df = pd.concat(parts, ignore_index=True)
    ts = pd.to_datetime(df.FLOW_START_MILLISECONDS, unit='ms', utc=True)
    days = sorted(ts.dt.date.unique())
    df['DAY'] = ts.dt.date.map({d: i for i, d in enumerate(days)}).astype(int)
    df['HOUR'] = ts.dt.hour.astype(int)
    df['ATTACK'] = df.pop('Attack').str.lower()
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'ton_pilot.csv'
    df.to_csv(path, index=False)
    meta = dict(rows=len(df), days=[str(d) for d in days], seed=SEED,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                per_day=df.DAY.value_counts().sort_index().tolist(),
                attack=df.ATTACK.value_counts().to_dict())
    (OUT / 'ton_pilot_meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta, indent=1))
    print(pd.crosstab(df.DAY, df.ATTACK))

if __name__ == '__main__':
    main()
