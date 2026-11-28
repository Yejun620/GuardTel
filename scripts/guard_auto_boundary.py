"""Serving/generation audit; block evaluation files within the project tree."""
import os
from pathlib import Path
import sys
from scripts.guard_automation_common import ROOT


def generation_boundary():
    from scripts.backend_worker import install_boundary
    attempts=install_boundary()
    closed=ROOT/'runs/guard_refinement_2026-11-27/final'
    def hook(event,args):
        if event=='open' and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path==closed or closed in path.parents or (ROOT in path.parents and
                any(w in path.name.lower() for w in ('labels','targets','report','analysis'))):
                attempts.append(str(path));raise PermissionError('Evaluation input denied')
    sys.addaudithook(hook)
    return attempts
