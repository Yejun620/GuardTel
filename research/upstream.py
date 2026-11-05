"""Locate GuardTel's pinned upstream without modifying the submodule."""
import sys
from pathlib import Path


def activate_upstream():
    root=Path(__file__).resolve().parents[1]/'external'/'PrvTel'
    if not (root/'prvtel'/'__init__.py').is_file():
        raise RuntimeError('Initialize upstream: git submodule update --init --recursive')
    path=str(root)
    if path not in sys.path:sys.path.insert(0,path)
    return root
