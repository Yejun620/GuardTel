import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT),str(ROOT/'src')]
from guardtel.query import COLUMNS
from scripts.build_adaptive_synopsis import build_boxes
from app.adaptive_synopsis import AdaptiveSynopsis


class AdaptiveBounds(unittest.TestCase):
    def test_random_conjunctions_are_bounded_and_tampering_is_rejected(self):
        rng = np.random.default_rng(7)
        frame = pd.DataFrame({c:rng.integers(0,1000,128) for c in COLUMNS})
        contract = dict(serious_error=dict(tau_rel=.5,tau_abs={'count':10,'sum:IN_BYTES':100}))
        with tempfile.TemporaryDirectory() as directory:
            paths = build_boxes(frame,Path(directory)/'boxes','toy',minimum=8,checkpoints=(1,4,8))
            service = AdaptiveSynopsis(paths[-1])
            q_rng = random.Random(4)
            for _ in range(200):
                cols = q_rng.sample(list(COLUMNS),q_rng.randint(1,3))
                mask = np.ones(len(frame),bool);atoms = []
                for column in cols:
                    op = q_rng.choice(['eq','ne','lt','le','gt','ge']);value=q_rng.randint(0,1200)
                    atoms.append(dict(column=column,operator=op,value=value))
                    v = frame[column].to_numpy()
                    mask &= {'eq':v==value,'ne':v!=value,'lt':v<value,'le':v<=value,'gt':v>value,'ge':v>=value}[op]
                for fn,col in (('count',None),('sum','IN_BYTES')):
                    query = dict(id='q',aggregate=dict(function=fn,column=col),predicates=atoms)
                    truth = int(mask.sum()) if fn=='count' else int(frame.loc[mask,'IN_BYTES'].sum())
                    lo,hi = service.bounds(query)
                    self.assertLessEqual(lo,truth);self.assertLessEqual(truth,hi)
                    point = service.ask(query,contract)['estimate']
                    if point is not None:
                        self.assertLessEqual(abs(point-truth),max(.5*truth,10 if fn=='count' else 100))
            path = paths[-1]/'cells.npz';path.write_bytes(path.read_bytes()+b'x')
            with self.assertRaises(ValueError):AdaptiveSynopsis(paths[-1])


if __name__=='__main__':unittest.main()
