"""Launch the isolated GuardTel development bundle on localhost."""
import argparse
from pathlib import Path
import sys


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--bundle', type=Path, default=Path(__file__).resolve().parents[1])
    p.add_argument('--port', type=int, default=8767)
    a = p.parse_args()
    if not 0 <= a.port <= 65535: p.error('Port must be between 0 and 65535')
    bundle = a.bundle.resolve()
    if not (bundle / 'manifest.json').is_file(): p.error('Build an isolated serving bundle first')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(bundle / 'src'))
    from guardtel.query_api import QueryEngine, serve
    if Path(sys.modules['guardtel.query_api'].__file__).resolve() != bundle / 'src/guardtel/query_api.py':
        p.error('Serving must use code from its own bundle')
    serve(QueryEngine(bundle), a.port)


if __name__ == '__main__': main()
