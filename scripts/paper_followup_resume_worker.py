"""Compatibility import for the frozen follow-up worker, in the same GPU PID."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def install():
    from scripts.paper_common import native_config
    import scripts.paper_followup_job as original
    original.native_config=native_config
    return original


if __name__=='__main__':install().main()
