"""Synthetic six-arm lifecycle smoke. Never prepares/freezes a real-data run."""
import argparse
from pathlib import Path
import json
from research import count_runner as runner


def run(out):
    c = runner.read(runner.ROOT / 'research/count_runner_config.json')
    c.update(mode='synthetic', synthetic_n=16, seeds=[7], epsilons=[2.], caps=[16384],
             hidden_widths=[4], hybrid_policies=['discrepancy'], pgm_iterations=40,
             job_timeout_seconds=90, phase_timeout_seconds=600)
    c['generator'].update(latent=2, epochs=1, training_rows=32, batch_size=16, serving_draws=16)
    runner.prepare(c, out)
    runner.freeze(out)
    result = {}
    for role in runner.ROLES:
        if role == 'final':
            result['selection'] = runner.select(out)
        report = runner.run_phase(out, role)
        runner.verify_phase(out, role)
        result[role] = [dict(candidate=r['candidate'], status=r['status'], retained_bytes=r.get('retained_bytes')) for r in report['records']]
        print(role, [r['status'] for r in report['records']], flush=True)
        if not report['complete_grid'] or any(r['status'] != 'ok' for r in report['records']):
            raise RuntimeError('Synthetic smoke has failed/timeout/incomplete jobs; inspect its sealed diagnostics')
    result.update(mode='synthetic', real_records_loaded=False, real_final_evaluations_scored=False,
                  final_attempt_reserved=(out / 'final.attempt.json').exists())
    runner.write_new(out / 'synthetic_smoke_summary.json', result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    run(args.out.resolve())
