"""Offline aggregate profile of a NetFlow v3 file (time span, per-hour counts, attack mix, T-rule compliance).
Writes only aggregates to /home/claude/private/time/profile_<name>.json."""
import json, sys, subprocess
from pathlib import Path
import pandas as pd

COLS = ['FLOW_START_MILLISECONDS', 'FLOW_END_MILLISECONDS', 'FLOW_DURATION_MILLISECONDS', 'Label', 'Attack']

def chunks(src, member=None):
    if member:
        p = subprocess.Popen(['unzip', '-p', src, member], stdout=subprocess.PIPE)
        return pd.read_csv(p.stdout, usecols=COLS, chunksize=2_000_000)
    return pd.read_csv(src, usecols=COLS, chunksize=2_000_000)

def run(name, src, member=None):
    hours, attacks, rules, n = [], [], dict(order=0, dur=0, split=0, split125=0), 0
    for c in chunks(src, member):
        n += len(c)
        h = pd.to_datetime(c.FLOW_START_MILLISECONDS, unit='ms', utc=True).dt.floor('h')
        hours.append(c.groupby(h).Label.agg(['size', 'sum']))
        attacks.append(c.groupby([h.dt.date, c.Attack]).size())
        span = c.FLOW_END_MILLISECONDS - c.FLOW_START_MILLISECONDS
        rules['order'] += int((span < 0).sum())
        rules['dur'] += int(((span - c.FLOW_DURATION_MILLISECONDS).abs() > 1000).sum())
        rules['split'] += int((c.FLOW_DURATION_MILLISECONDS > 120000).sum())
        rules['split125'] += int((c.FLOW_DURATION_MILLISECONDS > 125000).sum())
    H = pd.concat(hours).groupby(level=0).sum()
    A = pd.concat(attacks).groupby(level=[0, 1]).sum()
    out = dict(name=name, rows=n, start=str(H.index.min()), end=str(H.index.max()),
               active_hours=int(len(H)), active_days=int(len(set(H.index.date))),
               rule_rates={k: v / n for k, v in rules.items()},
               per_hour={str(k): [int(r['size']), int(r['sum'])] for k, r in H.iterrows()},
               attack_by_day={f'{d}|{a}': int(v) for (d, a), v in A.items()})
    Path('/home/claude/private/time').mkdir(parents=True, exist_ok=True)
    Path(f'/home/claude/private/time/profile_{name}.json').write_text(json.dumps(out, indent=1))
    print(json.dumps({k: out[k] for k in ['name', 'rows', 'start', 'end', 'active_hours', 'active_days', 'rule_rates']}, indent=1))
    days = pd.Series({k: v for k, v in out['attack_by_day'].items()})
    t = pd.DataFrame([(k.split('|')[0], k.split('|')[1], v) for k, v in out['attack_by_day'].items()], columns=['day', 'attack', 'n'])
    print(t.pivot_table(index='day', columns='attack', values='n', fill_value=0, aggfunc='sum').to_string())

if __name__ == '__main__':
    run(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
