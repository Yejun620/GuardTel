"""Use the repository DataSynthesizer modules with pinned external lib support."""
import sys
from pathlib import Path
from importlib.metadata import version


def load_backend():
    if version('DataSynthesizer') != '0.1.13':
        raise RuntimeError('This adapter requires DataSynthesizer==0.1.13')
    from research.upstream import activate_upstream
    local = activate_upstream() / 'scripts' / 'privbayes'
    if 'DataSynthesizer' in sys.modules:
        raise RuntimeError('Load this adapter before importing DataSynthesizer')
    sys.path.insert(0, str(local))
    import DataSynthesizer
    from pkgutil import extend_path
    DataSynthesizer.__path__ = extend_path(DataSynthesizer.__path__, DataSynthesizer.__name__)
    from DataSynthesizer.DataDescriber import DataDescriber
    from DataSynthesizer.DataGenerator import DataGenerator
    from DataSynthesizer.datatypes.utils.DataType import DataType
    import DataSynthesizer.lib.PrivBayes as lib
    import inspect
    assert Path(inspect.getfile(DataDescriber)).is_relative_to(local)
    return DataDescriber, DataGenerator, DataType, {'describer': inspect.getfile(DataDescriber), 'library': lib.__file__, 'package_version': version('DataSynthesizer')}
