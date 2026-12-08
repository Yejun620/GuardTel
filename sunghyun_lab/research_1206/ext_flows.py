"""Turn third-party captures into NetFlow-like flow rows with nfstream (IP-layer byte accounting, nDPI app labels).
Westermo (industrial network, Sweden) and nDPI test captures (ntop, per-application). Output: /home/claude/private/ext/*.csv"""
import sys, glob, os
import pandas as pd
from nfstream import NFStreamer

OUT = '/home/claude/private/ext'
os.makedirs(OUT, exist_ok=True)

def flows(path):
    try:
        df = NFStreamer(source=path, accounting_mode=1, n_dissections=20, statistical_analysis=False,
                        idle_timeout=120, active_timeout=1800).to_pandas()
    except Exception as e:
        print('skip', path, e); return None
    if df is None or not len(df):
        return None
    return pd.DataFrame({'file': os.path.basename(path), 'PROTOCOL': df.protocol, 'L4_SRC_PORT': df.src_port,
                         'L4_DST_PORT': df.dst_port, 'IN_BYTES': df.src2dst_bytes, 'OUT_BYTES': df.dst2src_bytes,
                         'IN_PKTS': df.src2dst_packets, 'OUT_PKTS': df.dst2src_packets,
                         'FLOW_DURATION_MILLISECONDS': df.bidirectional_duration_ms,
                         'app': df.application_name, 'category': df.application_category_name})

if __name__ == '__main__':
    which = sys.argv[1]
    files = sorted(glob.glob('/home/claude/ext_data/westermo_pcap/*.pcap')) if which == 'westermo' else \
        sorted(glob.glob('/home/claude/ext_data/ndpi/tests/cfgs/default/pcap/*'))
    parts = [f for f in (flows(p) for p in files) if f is not None]
    d = pd.concat(parts, ignore_index=True)
    d.to_csv(f'{OUT}/{which}_flows.csv', index=False)
    print(which, len(files), 'files', len(d), 'flows')
    print(d.category.value_counts().head(15).to_dict())
