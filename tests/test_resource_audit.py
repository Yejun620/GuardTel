"""Resource statistics/accounting and development-only schedule on invented files."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from guardtel.resource_audit import directory_footprint,latency_summary,select_probes,summarize_runs


class ResourceAuditTests(unittest.TestCase):
    def test_median_and_nearest_rank_p95(self):
        s=latency_summary(list(range(1,21)))
        self.assertEqual(s['median_seconds'],10.5);self.assertEqual(s['p95_seconds'],19)
        self.assertEqual(latency_summary([.1])['p95_seconds'],.1)
        for bad in ([],[-1],[True],[float('nan')],[float('inf')]):
            with self.assertRaises(ValueError):latency_summary(bad)

    def test_schedule_uses_only_first_calibration_definition_per_category(self):
        path=ROOT/'configs/evaluation/calibration_v1/calibration.json'
        data=json.loads(path.read_text());before=copy.deepcopy(data);qs=select_probes(data)
        self.assertEqual(len(qs),9)
        self.assertEqual({(q['aggregate']['function'],len(q['predicates'])) for q in qs},
                         {(fn,a) for fn in ('count','sum','mean') for a in (1,2,3)})
        for q in qs:self.assertTrue(q['id'].startswith('calibration_'))
        self.assertEqual(data,before)
        with self.assertRaises(ValueError):select_probes(dict(data,role='final'))
        with self.assertRaises(ValueError):select_probes(dict(data,role='validation'))

    def test_storage_deduplicates_hardlinks_and_does_not_follow_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);folder=root/'env';folder.mkdir()
            (folder/'a').write_bytes(b'12345');os.link(folder/'a',folder/'b')
            (root/'outside').write_bytes(b'x'*100)
            (folder/'link').symlink_to(root/'outside')
            (folder/'external_dir').symlink_to(root,target_is_directory=True)
            s=directory_footprint(folder)
            self.assertEqual(s['regular_file_paths'],2)
            self.assertEqual(s['logical_regular_path_bytes'],10)
            self.assertEqual(s['unique_regular_inodes'],1)
            self.assertEqual(s['unique_inode_content_bytes'],5)
            self.assertEqual(s['symlinks_not_followed'],2)

    def test_three_repetitions_aggregate_all_135_requests_without_outlier_dropping(self):
        runs=[]
        for i in range(3):
            requests=[dict(arity=a,aggregate=fn,seconds=(i+1)/10) for _ in range(5)
                      for a in (1,2,3) for fn in ('count','sum','mean')]
            runs.append(dict(warm_requests=requests,startup_seconds=i+1,first_calibration_seconds=i+2,
                             first_validation_seconds=i+3,peak_main_rss_bytes=100+i,peak_tree_rss_bytes=100+i))
        s=summarize_runs(runs)
        self.assertEqual(s['warm_all']['n'],135)
        self.assertEqual(s['warm_all']['median_seconds'],.2)
        self.assertTrue(all(v['n']==15 for v in s['warm_by_aggregate_arity'].values()))
        with self.assertRaises(ValueError):summarize_runs(runs[:2])
        runs[0]['warm_requests'].pop()
        with self.assertRaises(ValueError):summarize_runs(runs)


if __name__=='__main__':unittest.main()
