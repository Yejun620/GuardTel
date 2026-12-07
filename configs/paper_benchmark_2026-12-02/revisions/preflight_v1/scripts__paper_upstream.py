"""Read-only adapters for the pinned upstream PrvTel statistics and CountSketch."""
import ast
import importlib.util
from pathlib import Path
import types

ROOT = Path(__file__).resolve().parents[1]
EVALUATOR = ROOT/'external/PrvTel/scripts/stats/evaluate.py'
SKETCH = ROOT/'external/PrvTel/scripts/sketches/sketch/count_sketch.py'


def evaluator():
    # The checked-in upstream plot module is absent. Remove only its import;
    # all metric function ASTs execute unchanged, and upstream source stays pinned.
    tree = ast.parse(EVALUATOR.read_text())
    removed = [n for n in tree.body if isinstance(n, ast.ImportFrom)
               and (n.module or '').startswith('plot.')]
    if len(removed) != 1: raise ValueError('Unexpected upstream plotting imports')
    tree.body = [n for n in tree.body if n not in removed]
    module = types.ModuleType('paper_pinned_prvtel_metrics')
    module.__file__ = str(EVALUATOR)
    exec(compile(tree, str(EVALUATOR), 'exec'), module.__dict__)
    return module


def count_sketch():
    spec = importlib.util.spec_from_file_location('paper_pinned_count_sketch', SKETCH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.FasterCountSketch
