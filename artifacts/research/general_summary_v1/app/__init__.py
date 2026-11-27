"""GuardTel demo application (P4). Not pinned by the release; uses frozen modules read-only."""
from pathlib import Path
import sys

_SRC = str(Path(__file__).resolve().parents[1] / 'src')
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
