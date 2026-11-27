"""Dependency/failure controls; synthetic data only, no GPU or real queries."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np

from scripts import run_team_experiment_sequence as queue
from scripts.team_sequence_worker import adjusted_startup_source


class SequenceControls(unittest.TestCase):
    def test_headroom_change_preserves_actual_measurement_and_training(self):
        import ast
        original = '''def main():
    free, total = torch.cuda.mem_get_info()
    if free < 1536 * 2**20:
        raise RuntimeError('Less than 1.5 GiB GPU memory is free; rerun later.')
    train(epochs=200, batch_size=128)
'''
        source = adjusted_startup_source(original, 1024)
        tree = ast.parse(source)
        self.assertIn('free, total = torch.cuda.mem_get_info()', source)
        self.assertIn('train(epochs=200, batch_size=128)', source)
        self.assertEqual(tree.body[0].body[1].test.comparators[0].left.value, 1024)
        with self.assertRaises(ValueError):
            adjusted_startup_source(original.replace('1536', '2048'), 1024)
        with self.assertRaises(ValueError):
            adjusted_startup_source(original, 512)

    def test_new_archive_is_reproducible_and_disjoint(self):
        excluded = np.arange(20)
        a = queue.choose_disjoint(100, excluded, 30, 310)
        b = queue.choose_disjoint(100, excluded, 30, 310)
        np.testing.assert_array_equal(a, b)
        self.assertEqual(len(np.unique(a)), 30)
        self.assertEqual(np.intersect1d(a, excluded).size, 0)

    def test_invalid_or_exhausted_archive_is_rejected(self):
        for excluded, count in [([0, 0], 1), ([-1], 1), ([100], 1), (list(range(90)), 11)]:
            with self.subTest(excluded=excluded[:3], count=count), self.assertRaises(ValueError):
                queue.choose_disjoint(100, excluded, count, 310)

    def test_intervention_changes_only_declared_transform_and_identity(self):
        base = json.loads(queue.BASE_CONFIG.read_text())
        changed = queue.config_for(queue.STAGES[2], 42, base['input'], base['input_sha256'])
        for key in ('model', 'training', 'generation', 'embedding_columns', 'embedding_size'):
            self.assertEqual(base[key], changed[key])
        self.assertEqual([v['method'] for v in changed['transforms']['custom']], ['log', 'standard'])
        self.assertEqual(changed['transforms']['custom'][0]['columns'], changed['transforms']['custom'][1]['columns'])

    def _run_fake(self, fail=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        out = Path(temporary.name)
        manifest = dict(order=list(queue.STAGES), files={}, protected_files={})
        queue.write(out / 'execution_manifest.json', manifest)
        queue.write(out / 'execution_manifest.sha256.json', dict(sha256=queue.digest(out / 'execution_manifest.json')))
        queue.write(out / 'state.json', dict(state='prepared', stages={s: 'queued' for s in queue.STAGES}))
        events = []

        def train(stage, *_):
            events.append(('train', stage.name))

        def cpu(stage, *_):
            events.append(('cpu', stage.name))
            if fail:
                raise RuntimeError('synthetic technical failure')

        with patch.object(queue, 'OUT', out), patch.object(queue, 'stage_manifest', return_value={'files': {}}), \
                patch.object(queue, 'run_training', side_effect=train), patch.object(queue, 'run_cpu', side_effect=cpu):
            if fail:
                with self.assertRaisesRegex(RuntimeError, 'synthetic technical failure'):
                    queue.run()
            else:
                queue.run()
        return events, json.loads((out / 'state.json').read_text())

    def test_every_stage_waits_for_previous_cpu_completion(self):
        events, state = self._run_fake()
        self.assertEqual(events, [(kind, stage) for stage in queue.STAGES for kind in ('train', 'cpu')])
        self.assertEqual(state['state'], 'completed')
        self.assertTrue(all(s == 'completed' for s in state['stages'].values()))

    def test_failure_preserves_queue_and_prevents_later_training(self):
        events, state = self._run_fake(fail=True)
        self.assertEqual(events, [('train', queue.STAGES[0]), ('cpu', queue.STAGES[0])])
        self.assertEqual(state['state'], 'failed')
        self.assertEqual(state['stages'][queue.STAGES[1]], 'queued')
        self.assertEqual(state['stages'][queue.STAGES[2]], 'queued')


if __name__ == '__main__':
    unittest.main()
