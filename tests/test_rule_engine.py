import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from rule_engine import ZoneRules


class ZoneRuleTests(unittest.TestCase):
    def test_run_state_is_isolated_and_zone_change_resets_dwell(self):
        zones = {'till_zone': np.array([[0, 0], [20, 0], [20, 20], [0, 20]], dtype=np.int32)}
        first, second = ZoneRules(), ZoneRules()
        with patch('rule_engine.time.monotonic', side_effect=[0, 4, 5, 9, 10, 14]):
            self.assertIsNone(first.check(7, (5, 5), zones))
            self.assertIsNotNone(first.check(7, (5, 5), zones))
            self.assertIsNone(second.check(7, (5, 5), zones))
            self.assertIsNotNone(second.check(7, (5, 5), zones))
            first.reset()
            self.assertIsNone(first.check(7, (5, 5), zones))
            self.assertIsNotNone(first.check(7, (5, 5), zones))
