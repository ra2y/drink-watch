import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from evaluate_footage import evaluate


class FootageEvaluationTests(unittest.TestCase):
    def test_reports_metrics_separately_for_tuning_and_held_out_sessions(self):
        fixture = ROOT / 'tests/fixtures/footage_evaluation.json'
        result = evaluate(json.loads(fixture.read_text()))

        tuning = result['splits']['tuning']
        self.assertEqual(tuning['drink_recall'], {'correct': 2, 'total': 4, 'value': 0.5})
        continuity = {'count': 1, 'transitions': 2, 'rate': 0.5}
        self.assertEqual(tuning['identity_switches']['drinks'], continuity)
        self.assertEqual(tuning['identity_fragmentations']['drinks'], continuity)
        self.assertEqual(tuning['identity_switches']['people'], continuity)
        self.assertEqual(tuning['identity_fragmentations']['people'], continuity)
        self.assertEqual(tuning['false_relinks'], {'false': 1, 'links': 1, 'value': 1.0})
        self.assertEqual(tuning['attention']['confusion']['attentive']['looking_away'], 1)
        self.assertEqual(tuning['attention']['confusion']['unknown']['unknown'], 1)
        self.assertEqual(tuning['attention']['observations'], 2)
        self.assertEqual(result['splits']['held_out']['attention']['observations'], 0)
        self.assertEqual(sum(sum(row.values()) for row in result['splits']['held_out']['attention']['confusion'].values()), 0)
        self.assertEqual(tuning['contacts']['false_positives'], 1)
        self.assertEqual(tuning['handoffs']['false_negatives'], 1)
        self.assertEqual(tuning['incidents']['false_alarms'], 1)
        self.assertEqual(tuning['incidents']['misses'], 1)
        self.assertEqual(tuning['incidents']['false_alarm_rate']['total'], 1)
        self.assertEqual(tuning['incidents']['miss_rate']['total'], 1)
        self.assertEqual(result['splits']['held_out']['sessions'], 1)
        self.assertEqual(result['splits']['held_out']['drink_recall']['value'], 1.0)

    def test_cli_writes_repeatable_json_report(self):
        fixture = ROOT / 'tests/fixtures/footage_evaluation.json'
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'report.json'
            subprocess.run([sys.executable, str(ROOT / 'src/evaluate_footage.py'), str(fixture), '--output', str(output)], check=True)
            self.assertEqual(json.loads(output.read_text())['splits']['held_out']['sessions'], 1)

    def test_reports_inference_cost_per_split_and_system(self):
        result = evaluate({'sessions': [
            {'session_id': 'clip', 'split': 'held_out', 'system': 'baseline', 'inference_ms': [10, 20]},
            {'session_id': 'clip', 'split': 'held_out', 'system': 'candidate', 'inference_ms': [5]},
            {'session_id': 'tune', 'split': 'tuning', 'system': 'baseline', 'inference_ms': [7]},
        ]})['splits']
        self.assertEqual(result['held_out']['systems']['baseline']['inference_cost_ms'],
                         {'samples': 2, 'total_ms': 30, 'mean_ms': 15})
        self.assertEqual(result['held_out']['systems']['candidate']['inference_cost_ms'],
                         {'samples': 1, 'total_ms': 5, 'mean_ms': 5})
        self.assertEqual(result['tuning']['systems']['baseline']['inference_cost_ms'],
                         {'samples': 1, 'total_ms': 7, 'mean_ms': 7})

    def test_rejects_invalid_inference_cost_samples(self):
        for sample in (-1, float('inf'), float('nan'), True, '12'):
            with self.subTest(sample=sample), self.assertRaisesRegex(ValueError, 'inference_ms'):
                evaluate({'sessions': [
                    {'session_id': 'clip', 'split': 'held_out', 'inference_ms': [sample]},
                ]})

    def test_rejects_a_session_assigned_to_both_splits(self):
        with self.assertRaisesRegex(ValueError, 'more than one split'):
            evaluate({'sessions': [
                {'session_id': 'same', 'split': 'tuning'},
                {'session_id': 'same', 'split': 'held_out'},
            ]})

    def test_reports_paired_systems_and_false_relinks_by_kind(self):
        sessions = []
        for system, drink_track, drink_link_correct in (
                ('baseline', 1, True), ('candidate', None, False)):
            sessions.append({
                'session_id': 'shared-clip', 'split': 'held_out', 'system': system,
                'frames': [{'frame': 1, 'people': [], 'drinks': [
                    {'truth_id': 'cup', 'track_id': drink_track}]}],
                'relinks': [
                    {'kind': 'people', 'correct': False},
                    {'kind': 'drinks', 'correct': drink_link_correct},
                ],
            })
        results = evaluate({'sessions': sessions})['splits']['held_out']['systems']
        self.assertEqual(results['baseline']['drink_recall']['value'], 1)
        self.assertEqual(results['candidate']['drink_recall']['value'], 0)
        self.assertEqual(results['baseline']['false_relinks_by_kind']['people']['false'], 1)
        self.assertEqual(results['baseline']['false_relinks_by_kind']['drinks']['false'], 0)
        self.assertEqual(results['candidate']['false_relinks_by_kind']['drinks']['false'], 1)


if __name__ == '__main__':
    unittest.main()
