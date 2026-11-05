"""Retention research package with stable names for relocated utility modules.

Frozen experiment modules/configs retain their exact original locations. Tools
now live in ``research.tools`` and supplementary analysis in ``research.report``.
Extending the package path keeps earlier imports and ``python -m research.X``
commands working without editing any frozen implementation file.
"""
from pathlib import Path

_package_root = Path(__file__).parent
__path__.extend(str(_package_root / folder) for folder in ('tools', 'report'))
