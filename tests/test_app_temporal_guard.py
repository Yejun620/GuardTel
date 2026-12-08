import unittest

from app.chat.router import Router
from app.temporal_guard import TemporalArchive, summary_point, tolerance


START, MIDDLE, END = '2020-01-01T00:00Z', '2020-01-01T00:05Z', '2020-01-01T00:10Z'


def archive(bounds, families=(), counts=(80, 20)):
    witnesses = [dict(id=str(i), family=family, counts=list(counts)) for i, family in enumerate(families)]
    return TemporalArchive(dict(schema='guardtel-temporal-v1', archive='fixture', start=START, bins=2,
                                step_seconds=300, privacy_guarantee_claimed=False,
                                profiles={'tcp': dict(bounds=bounds, witnesses=witnesses)}))


class TemporalGuardTests(unittest.TestCase):
    def test_count_window_is_half_open_and_accepts_an_explicit_zone(self):
        result = archive([[21, 21], [8, 8]]).ask('count', 'tcp', '2020-01-01T09:00+09:00', MIDDLE)
        self.assertEqual((result['decision'], result['value'], result['interval']), ('ANSWER', 21, [21, 21]))
        self.assertEqual(archive([[21, 21], [8, 8]]).ask('count', 'tcp', START, '2020-01-01T00:01Z')['decision'],
                         'ABSTAIN')

    def test_supported_summary_takes_priority_when_the_models_disagree(self):
        service = archive([[100, 100], [100, 100]], ['prvtel', 'tvae', 'ctgan'], (1, 0))
        result = service.ask('count', 'tcp', START, END)
        self.assertEqual((result['decision'], result['value'], result['source']), ('ANSWER', 200, 'summary'))

    def test_count_summary_is_safe_under_the_absolute_and_relative_tolerance(self):
        for lower in range(36):
            for upper in range(lower, 70):
                point = summary_point(lower, upper)
                valid = [v for v in range(lower, upper + 1)
                         if all(abs(v - truth) <= tolerance(truth) for truth in range(lower, upper + 1))]
                if not valid:
                    self.assertIsNone(point)
                else:
                    self.assertIn(point, valid)

    def test_zero_requires_retained_evidence(self):
        mixed = ['prvtel', 'tvae', 'ctgan']
        self.assertEqual(archive([[0, 0], [0, 0]]).ask('count', 'tcp', START, END)['value'], 0)
        no_evidence = archive([[0, 0], None], mixed, (0, 0))
        self.assertEqual(no_evidence.ask('count', 'tcp', START, END)['reason'], 'zero_without_independent_evidence')
        uncertain = archive([[0, 5], [0, 5]])
        self.assertEqual(uncertain.ask('count', 'tcp', START, END)['decision'], 'ABSTAIN')

    def test_model_agreement_keeps_same_family_seeds_together(self):
        same = archive([None, None], ['prvtel-seed11', 'prv_vae', 'PrvTel-MMD'])
        self.assertEqual(same.ask('count', 'tcp', START, END)['reason'], 'one_family')
        mixed = archive([None, None], ['prvtel', 'tvae', 'ctgan'])
        self.assertEqual(mixed.ask('count', 'tcp', START, END)['decision'], 'UNCONFIRMED')
        self.assertEqual(mixed.ask('peak', 'tcp', START, END)['time_bins'], ['2020-01-01T00:00:00Z'])

    def test_peak_must_be_supported_across_all_bins_or_labelled(self):
        definite = archive([[8, 30], [1, 8]])
        self.assertEqual(definite.ask('peak', 'tcp', START, END)['value'], '2020-01-01T00:00:00Z')
        uncertain = archive([[8, 30], [1, 10]])
        self.assertEqual(uncertain.ask('peak', 'tcp', START, END)['decision'], 'ABSTAIN')
        witnesses = [dict(id=family, family=family, counts=[40, 2, 1]) for family in ('prvtel', 'tvae', 'ctgan')]
        conflict = TemporalArchive(dict(schema='guardtel-temporal-v1', archive='fixture', start=START, bins=3,
                                        step_seconds=300, privacy_guarantee_claimed=False,
                                        profiles={'tcp': dict(bounds=[[0, 3], [4, 30], [4, 30]], witnesses=witnesses)}))
        self.assertEqual(conflict.ask('peak', 'tcp', START, '2020-01-01T00:15Z')['reason'],
                         'conflicts_with_retained_peak_bound')

    def test_chat_uses_the_new_worker_route(self):
        service = archive([[100, 100], [20, 20]])

        class LocalWorker:
            def call(self, request):
                self.op = request.pop('op')
                return {'ok': True, 'result': service.ask(**request)}

        worker = LocalWorker()
        reply = Router(worker, None, {}).handle(f'/time count tcp {START} {END}')
        self.assertEqual(worker.op, 'temporal')
        self.assertEqual(reply['temporal']['value'], 120)
        self.assertIn('보존 집계로 확인', reply['text'])

    def test_partially_covered_windows_still_reject_estimates_that_contradict_retained_bins(self):
        mixed = ['prvtel', 'tvae', 'ctgan']
        # The first bin alone retains at least 200 flows; a model total of 20 is impossible.
        count = archive([[200, 200], None], mixed, (10, 10))
        self.assertEqual(count.ask('count', 'tcp', START, END)['reason'], 'conflicts_with_retained_count_bound')
        # The models' peak bin is retained as empty while the other bin is uncovered.
        peak = archive([[0, 0], None], mixed, (80, 20))
        self.assertEqual(peak.ask('peak', 'tcp', START, END)['reason'], 'conflicts_with_retained_peak_bound')
        # Consistent partial evidence keeps the labelled model estimate.
        agree = archive([[70, 90], None], mixed, (80, 20))
        self.assertEqual(agree.ask('count', 'tcp', START, END)['decision'], 'UNCONFIRMED')

    def test_seed_suffixes_do_not_create_new_model_families(self):
        seeds = archive([None, None], ['tvae-seed11', 'tvae_22', 'TVAE33'])
        self.assertEqual(seeds.ask('count', 'tcp', START, END)['reason'], 'one_family')
        two = archive([None, None], ['tvae-seed11', 'tvae-seed22', 'PrvTel-MMD'])
        self.assertEqual(two.ask('count', 'tcp', START, END)['decision'], 'UNCONFIRMED')
