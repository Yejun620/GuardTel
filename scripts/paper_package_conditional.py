"""Package code, registered protocols, and aggregates without raw rows or labels."""
import hashlib
import json
from pathlib import Path
import zipfile
from scripts.paper_common import ROOT,FLAGS,read,write,sha,now,verify
from scripts.paper_conditional_common import OUT,DEFS


def run():
    if not (OUT/'draft2_completed.json').exists():
        raise RuntimeError('Verified results and compiled paper are required')
    protocol=read(DEFS/'protocol.json')
    verify(protocol['files']);verify(protocol['protected_files'])
    verify(read(OUT/'summary_manifest.json')['files'])
    prior=ROOT/'artifacts/research/paper_cpu_supplement_2026-12-04_v2.zip'
    base=ROOT/'artifacts/research/paper_conditional_support_2026-12-04.zip'
    destination=base;version=1
    while destination.exists():
        version+=1
        destination=base.with_name(base.stem+f'_v{version}'+base.suffix)
    with zipfile.ZipFile(prior) as archive:
        payload={name:archive.read(name) for name in archive.namelist()
                 if name not in ('manifest.json','README_KO.txt')}
    paths=list((ROOT/'scripts').glob('paper_conditional*.py'))
    paths += [ROOT/'scripts'/name for name in ('paper_write_draft2.py','paper_package_conditional.py')]
    paths += [ROOT/'app/conditional_stats.py']+list((ROOT/'tests').glob('test_app_conditional*.py'))
    paths += list(DEFS.glob('*.json'))
    for name in ('completed.json','external_ready.json','external_registration.json','summary_manifest.json',
                 'serving/features_seal.json','serving/decisions_seal.json','calibration/rules.json',
                 'resume_missing_status_import/manifest.json','draft2_completed.json'):
        paths.append(OUT/name)
    for pattern in ('*_metrics.json','*_paired.json','summary.json','report_subgroups.json'):
        paths += list((OUT/'evaluation').glob(pattern))
    paths += [ROOT/'paper'/name for name in ('main.tex','draft2_generation.json','figures/conditional_frontier.pdf')]
    for path in dict.fromkeys(paths):
        if not path.is_file():
            raise FileNotFoundError(path)
        payload[str(path.relative_to(ROOT))]=path.read_bytes()
    # These names would expose rows or per-question truth; fail rather than filter silently.
    for name in payload:
        if any(part in name.split('/') for part in ('offline_labels','data','verification')) or name.endswith('_graded.json'):
            raise ValueError('Nonaggregate research data in support package: '+name)
    manifest={name:hashlib.sha256(value).hexdigest() for name,value in sorted(payload.items())}
    note=(
        'GuardTel conditional-query research support, December 4, 2026.\n'
        'Overlay for repository commit 9ed3184, not a standalone reproduction.\n'
        'Includes source, frozen protocols, aggregate results, and manuscript sources.\n'
        'Excludes original rows, model weights, generated banks, and per-query truth.\n'
        'The protocol identifies separately required data/model artifacts by SHA256.\n'
        'The versioned resume shim fixes only the initial missing status-writer os binding.\n'
        'It does not modify frozen scientific code, queries, policies, or prior results.\n'
        'Use new conditional query IDs only; do not rerun consumed legacy final suites.\n'
        'Two UNSW archives are samples of one dataset; ToN validates synopsis certificates only.\n'
        'No DP guarantee, full PrvTel reproduction, or automatic deployment is claimed.\n'
        'manifest.json records SHA256 for every included payload file.\n')
    with zipfile.ZipFile(destination,'x',compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('README.txt',note)
        archive.writestr('manifest.json',json.dumps(manifest,indent=2))
        for name,value in sorted(payload.items()):archive.writestr(name,value)
    with zipfile.ZipFile(destination) as archive:
        if archive.testzip() is not None:raise ValueError('Corrupt support archive')
        for name,expected in manifest.items():
            if hashlib.sha256(archive.read(name)).hexdigest()!=expected:
                raise ValueError('Support payload changed: '+name)
    record=OUT/('package_completed.json' if version==1 else f'package_v{version}_completed.json')
    write(record,dict(path=str(destination.relative_to(ROOT)),
        bytes=destination.stat().st_size,files=len(manifest),sha256=sha(destination),
        large_inputs_included=False,utc=now(),**FLAGS),exclusive=True)


if __name__=='__main__':run()
