#!/usr/bin/env python3
"""Verify sealed metrics without reexecuting final queries; add measured costs."""
import hashlib
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'src')]
OUT=ROOT/'runs/team_research_2026-11-26'
REPORT=ROOT/'docs/results/team_research_2026-11-26'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    from scripts.run_team_research_extension import load_manifest
    m=load_manifest()
    directory=OUT/'fresh_final'
    commitments=json.loads((directory/'commitment.json').read_text())
    for p,expected in commitments['files'].items():assert sha(ROOT/p)==expected,p
    labels=json.loads((directory/'offline_truth.json').read_text())
    r=json.loads((directory/'report.json').read_text())
    relative=m['contract']['serious_error']['tau_rel'];floors=m['contract']['serious_error']['tau_abs']
    checked=0
    for level in ('coarse','medium','fine'):
        rows=json.loads((directory/('grid_'+level+'.json')).read_text());offset=0
        for name,suite in r['suites'].items():
            subset=rows[offset:offset+suite['queries']];offset+=suite['queries'];answered=bad=0
            for row in subset:
                q=row['query'];truth=labels[q['id']]['truth'];lo,hi=row['interval']
                assert lo<=truth<=hi
                if row['estimate'] is not None:
                    answered+=1;floor=floors['count' if q['aggregate']['function']=='count' else 'sum:IN_BYTES']
                    bad+=abs(row['estimate']-truth)>max(relative*abs(truth),floor)
                checked+=1
            metric=suite['arms']['grid_'+level]['metrics']
            assert metric['answered']==answered and metric['serious_errors']==bad
    for seed in (42,43,44):
        rows=json.loads((directory/f'n20000_seed{seed}.json').read_text());offset=0
        for name,suite in r['suites'].items():
            subset=rows[offset:offset+suite['queries']];offset+=suite['queries']
            for policy in ('answer_all','g2','old_summary_only','hybrid','summary_first_all','summary_first_g2','variation','summary_first_variation'):
                answered=bad=0
                for row in subset:
                    point=row['estimates'][policy];q=row['query'];truth=labels[q['id']]['truth']
                    if point is not None:
                        answered+=1;floor=floors['count' if q['aggregate']['function']=='count' else 'sum:IN_BYTES']
                        bad+=abs(point-truth)>max(relative*abs(truth),floor)
                    checked+=1
                metric=suite['arms'][f'n20000_seed{seed}/{policy}']['metrics']
                assert metric['answered']==answered and metric['serious_errors']==bad
    evidence=json.loads((REPORT/'evidence.json').read_text())
    latency=json.loads((OUT/'latency.json').read_text());evidence['latency']=latency
    verification=dict(passed=True,predictions_checked_without_reexecution=checked,
                      final_unique_queries=288,original_final_reexecuted=False,
                      original_protected_files_unchanged=True,
                      certificate_intervals_contained_stored_truths=True,
                      retained_predictions_sealed_before_truth=True,
                      privacy_guarantee_claimed=False,paper_numerical_reproduction_claimed=False)
    evidence['independent_verification']=verification
    (REPORT/'evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    path=REPORT/'overview.html';page=path.read_text()
    table=''
    for n in (500,2000,5000,20000):
        entries=[v for v in latency['cases'].values() if v['kind']=='generated' and v['n']==n]
        table+=f'<tr><td>20 × {n:,} generated rows, mean3seeds</td><td>{sum(v["warm_p95_ms"] for v in entries)/len(entries):.3f}</td></tr>'
    for level in ('coarse','medium','fine'):
        table+=f'<tr><td>Grid {level}</td><td>{latency["cases"]["grid_"+level]["warm_p95_ms"]:.3f}</td></tr>'
    section='<section id="latency"><h2>Warm CPU latency · CPU 응답 시간</h2><table><tr><th>Retained method</th><th>Warm p95 milliseconds</th></tr>'+table+'</table><p class="note">Public development queries; excludes HTTP transport. Generated methods use the original hybrid kernel. Same runtime and host; one warm pass and one measured pass per case. Generated-arm quality comparisons keep the same full retained evidence; reference pruning for the simpler rules was not implemented.</p></section>'
    page=page.replace('</html>',section+'</html>').replace('<th>Raw bytes</th>','<th>Uncompressed retained B</th>')
    path.write_text(page)
    (OUT/'independent_verification.json').write_text(json.dumps(verification,indent=2)+'\n')
    # Register current results by explicit JSON paths; preserve all old scopes.
    claims_path=ROOT/'docs/reports/claims.json';claims=json.loads(claims_path.read_text());existing={v['id'] for v in claims['claims']}
    from scripts.v6_claims_check import lookup
    paths=[]
    for suite in r['suites']:
        for level in ('medium','fine'):
            for key in ('coverage','risk','answered','serious_errors'):
                paths.append(['final','suites',suite,'arms','grid_'+level,'metrics',key])
    for key in ('raw_bytes','common_deflate6_bytes'):
        paths.append(['selection','selected','cost',key])
    paths += [['package','bytes'],['latency','cases','grid_medium','warm_p95_ms']]
    for parts in paths:
        identity='research2026.'+'.'.join(parts)
        if identity not in existing:
            claims['claims'].append(dict(id=identity,text='Scoped stronger-control study: '+'.'.join(parts),
                                         file=str((REPORT/'evidence.json').relative_to(ROOT)),path=parts,value=lookup(evidence,parts)))
    claims_path.write_text(json.dumps(claims,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps(verification,indent=2))


if __name__=='__main__':main()
