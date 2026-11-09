"""Python-level separation checks for feature collection; not an OS sandbox."""
import os
from pathlib import Path
import sys


def protect_feature_process(root):
    root=Path(root).resolve()
    denied_roots=[root/'data',root/'research/runs']
    denied_names={'development_truth.json','calibration_truth.json','validation_truth.json',
                  'pilot_selected.csv','pilot_raw.csv','reference_input.csv','training.parquet'}
    def guard(event,args):
        if event!='open' or not args or not isinstance(args[0],(str,bytes,os.PathLike)):return
        path=Path(os.fsdecode(args[0])).resolve()
        if path.name in denied_names or any(path.is_relative_to(p) for p in denied_roots):
            raise PermissionError('Raw/offline truth access is forbidden in feature collection')
    sys.addaudithook(guard)
