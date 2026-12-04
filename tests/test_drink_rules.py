import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from drink_rules import DrinkRules


class DrinkRuleTests(unittest.TestCase):
    def test_handoffs_and_absent_owner(self):
        rules = DrinkRules()
        self.assertEqual(rules.update(1, {1, 2}, {1}, {}, {1, 2}), [])
        self.assertEqual(rules.update(1, {2}, {1}, {}, {1, 2}), [])
        self.assertEqual(rules.drinks[1]['owner'], 2)
        self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['suspicious_contact'])
        self.assertEqual(rules.update(1, {2, 3}, set(), {2: True}, {2, 3}), [])
        self.assertEqual(rules.update(1, {3}, set(), {2: True}, {2, 3}), [])
        self.assertEqual(rules.drinks[1]['owner'], 3)

    def test_handoff_completes_when_bartender_leaves_view(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        self.assertEqual(rules.update(1, {2}, set(), {}, {2}), [])
        self.assertEqual(rules.drinks[1]['owner'], 2)

    def test_owner_looks_away_during_contact(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        rules.update(1, {2}, {1}, {}, {1, 2})
        rules.update(1, {3}, set(), {2: True}, {2, 3})
        self.assertIn('suspicious_contact', rules.update(1, {3}, set(), {2: False}, {2, 3}))

    def test_unknown_attention_and_incomplete_handoff(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        rules.update(1, {2}, {1}, {}, {1, 2})
        self.assertEqual(rules.update(1, {4}, set(), {}, {2, 4}), ['attention_unknown'])
        rules.update(2, {1, 2}, {1}, {}, {1, 2})
        self.assertIn('ownership_unknown', rules.update(2, set(), {1}, {}, {1, 2}))
