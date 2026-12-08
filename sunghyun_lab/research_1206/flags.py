"""Compute GuardTel-R flags for every available generator.
  python sunghyun_lab/research_1206/flags.py dev     # rounds 6, 7, 9 -> PRIVATE/flags_dev.pkl
  python sunghyun_lab/research_1206/flags.py test    # round 10 (frozen) -> PRIVATE/flags_test.pkl
Reads generated tables only. Incremental: generators already done are skipped.
"""
import json
import pickle
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
import guardtel_r as R  # noqa: E402


def qset(which):
    if which == 'dev':
        return H.questions()
    return [{'set': 'r10', 'id': q['id'], 'family': q['family'], 'ir': q['ir']}
            for q in json.loads((HERE / 'questions_round10.json').read_text())]


def main(which):
    qs = qset(which)
    path = H.PRIVATE / f'flags_{which}.pkl'
    out = pickle.load(open(path, 'rb')) if path.exists() else {'questions': qs, 'gens': {}}
    for name, (fam, main, extra) in H.available().items():
        if name in out['gens']:
            continue
        m = R.FlagModel(name, name, main, extra)
        out['gens'][name] = {'family': fam, 'flags': [m.flags(q['ir']) for q in qs]}
        with open(path, 'wb') as fh:
            pickle.dump(out, fh)
        print(' ', name, flush=True)


if __name__ == '__main__':
    main(sys.argv[1])
