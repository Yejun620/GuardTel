"""Run the improved development demo, or inspect the bounded 100k queue."""
import argparse
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    choice=parser.add_mutually_exclusive_group(required=True)
    choice.add_argument('--status',action='store_true')
    choice.add_argument('--demo',action='store_true')
    choice.add_argument('--ask',help='Query DSL, e.g. count where PROTOCOL = 6 and L4_DST_PORT = 22')
    parser.add_argument('--scale100k',action='store_true',help='Use completed 100k development runtime')
    args=parser.parse_args()
    if args.status:
        path=ROOT/'runs/team_scale100k_2026-11-21/queue_state.json'
        state=json.loads(path.read_text()) if path.exists() else dict(state='not_started')
        job=state.get('current_job')
        if job:
            progress=path.parent/('smoke_seed42' if job=='smoke' else job)/'progress.json'
            if progress.exists():
                live=json.loads(progress.read_text())
                state['live_progress']={key:live.get(key) for key in
                    ('state','phase','completed_epochs','current_epoch','total_epochs','batch','batches','elapsed_seconds','updated_at')}
        cpu=ROOT/'runs/team_seed_stability_2026-11-21/state.json'
        if cpu.exists():state['cpu_seed_stability']=json.loads(cpu.read_text())
        parallel=path.parent/'parallel_state.json'
        if parallel.exists():state['parallel_training']=json.loads(parallel.read_text())
        if state.get('state')=='completed':
            state['current_job']=None
            state['current_seed']=None
            state['active_training_jobs']=[]
            if 'parallel_training' in state:
                state['parallel_training']['coordinator_snapshot_state']=state['parallel_training']['state']
                state['parallel_training']['state']='completed'
            state['gpu_measurement_is_historical']=True
        byte=ROOT/'runs/team_byte_head_2026-11-21/state.json'
        if byte.exists():
            state['byte_head_experiment']=json.loads(byte.read_text())
            workers=byte.parent/'workers.json'
            if workers.exists():state['byte_head_experiment']['resource_policy']=json.loads(workers.read_text())
        category=ROOT/'runs/team_category_head_2026-11-21/state.json'
        if category.exists():
            current=json.loads(category.read_text());current['per_seed_progress']={}
            for seed in (42,43,44):
                p=category.parent/f'seed{seed}/progress.json'
                bank=category.parent/f'seed{seed}/bank_progress.json'
                current['per_seed_progress'][str(seed)]={
                    'training':json.loads(p.read_text()) if p.exists() else None,
                    'generation':json.loads(bank.read_text()) if bank.exists() else None}
            state['category_output_experiment']=current
        print(json.dumps(state,indent=2))
        return
    from app.query_dsl import parse
    try:
        if args.scale100k:
            from app.team_scale import ScaleService
            service=ScaleService(ROOT/'runs/team_scale100k_2026-11-21/serving_v2')
        else:
            from app.team_hybrid_v2 import TeamHybridV2
            service=TeamHybridV2()
        queries=([parse(args.ask)] if args.ask else
            json.loads((ROOT/'app/team_demo_queries.json').read_text())['queries'])
        rows=[service.ask(query) for query in queries]
        print(json.dumps(rows[0] if args.ask else rows,indent=2,allow_nan=False))
    except (FileNotFoundError,ValueError) as error:
        parser.exit(2,str(error)+'\n')


if __name__=='__main__':main()
