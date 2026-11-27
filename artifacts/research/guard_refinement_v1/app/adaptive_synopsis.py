"""Load aggregate bounding boxes; records are never loaded by this module."""
import hashlib
import json
from pathlib import Path
import numpy as np
from guardtel.query import COLUMNS
from app.grid_synopsis import GridSynopsis, MAXIMUM


class AdaptiveSynopsis(GridSynopsis):
    def __init__(self, directory):
        directory = Path(directory)
        self.meta = json.loads((directory/'metadata.json').read_text())
        if self.meta['privacy_guarantee_claimed'] is not False or self.meta['columns']!=list(COLUMNS):
            raise ValueError('Invalid non-private box metadata')
        path = directory/'cells.npz'
        if hashlib.sha256(path.read_bytes()).hexdigest()!=self.meta['cells_sha256']:
            raise ValueError('Adaptive cells changed')
        with np.load(path,allow_pickle=False) as values:
            lower = values['lower_codes'].astype(np.int64)
            upper = values['upper_codes'].astype(np.int64)
            self.counts = values['counts'].astype(np.int64)
            self.sums = values['sums'].astype(np.int64)
        if (lower.shape!=(len(self.counts),len(COLUMNS)) or upper.shape!=lower.shape or
                len(self.sums)!=len(self.counts) or np.any(self.counts<=0) or np.any(self.sums<0) or
                int(self.counts.sum())!=self.meta['archive_rows'] or np.any(lower>upper)):
            raise ValueError('Invalid box inventory')
        self.columns = list(COLUMNS)
        self.lower, self.upper = {}, {}
        for i,column in enumerate(COLUMNS):
            cuts = np.asarray(self.meta['cuts'][column],np.int64)
            if cuts[0]!=0 or np.any(np.diff(cuts)<=0) or np.any(lower[:,i]<0) or np.any(upper[:,i]>=len(cuts)):
                raise ValueError('Invalid box codes')
            ends = np.concatenate([cuts[1:]-1,np.array([MAXIMUM],np.int64)])
            self.lower[column] = cuts[lower[:,i]]
            self.upper[column] = ends[upper[:,i]]

    def ask(self, query, contract):
        result = super().ask(query,contract)
        result['source'] = 'nonprivate_adaptive_box_summary'
        return result
