"""Add a missing status-only os binding; retain frozen scientific source."""
import os
from pathlib import Path
import shutil
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))


def install():
    import scripts.paper_conditional_run as runner
    runner.os=os
    return runner


def main():
    runner=install()
    from scripts.paper_conditional_common import OUT,DEFS,read,write,sha,verify,now,FLAGS
    directory=OUT/'resume_missing_status_import'
    path=directory/'manifest.json'
    if not path.exists():
        if (OUT/'serving/features.json').exists():raise RuntimeError('Inspect unexpected partial serving output')
        directory.mkdir(parents=True,exist_ok=True)
        if (OUT/'state.json').exists():shutil.copyfile(OUT/'state.json',directory/'previous_state.json')
        write(path,dict(reason='Missing os import in status writer before any data construction or query execution',
            change='Bind standard-library os into the frozen runner; scientific functions/configuration remain byte-identical',
            protocol_sha256=sha(DEFS/'protocol.json'),files={str(Path(__file__).resolve().relative_to(ROOT)):sha(Path(__file__)),
                'tests/test_app_conditional_pipeline.py':sha(ROOT/'tests/test_app_conditional_pipeline.py')},utc=now(),**FLAGS),exclusive=True)
    verify(read(path)['files']);runner.run()


if __name__=='__main__':main()
