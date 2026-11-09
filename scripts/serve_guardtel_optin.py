"""Serve the original consensus policy by default, with an explicit score opt-in."""
import argparse
from pathlib import Path
import sys


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle',type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument('--port',type=int,default=8767)
    parser.add_argument('--policy',choices=('consensus','reliability'),default='consensus')
    args=parser.parse_args()
    if not 0<=args.port<=65535:parser.error('Port must be between0 and65535')
    root=args.bundle.resolve();sys.dont_write_bytecode=True
    sys.path.insert(0,str(root/'base/src'))
    import guardtel
    if Path(guardtel.__file__).resolve()!=root/'base/src/guardtel/__init__.py':
        parser.error('Launch the original runtime from this opt-in bundle')
    guardtel.__path__.append(str(root/'src/guardtel'))
    from guardtel.optin_api import create_engine
    from guardtel.query_api import serve
    for name,path in [('guardtel.optin_api',root/'src/guardtel/optin_api.py'),
                      ('guardtel.optin_artifacts',root/'src/guardtel/optin_artifacts.py'),
                      ('guardtel.reliability_score',root/'src/guardtel/reliability_score.py'),
                      ('guardtel.query_api',root/'base/src/guardtel/query_api.py')]:
        if Path(sys.modules[name].__file__).resolve()!=path:parser.error('Mixed source/runtime modules forbidden')
    serve(create_engine(root,args.policy),args.port)


if __name__=='__main__':main()
