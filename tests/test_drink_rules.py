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

    def test_brief_contact_dropout_does_not_repeat_suspicious_event(self):
        from unittest.mock import patch
        rules = DrinkRules()
        with patch('drink_rules.time.monotonic', side_effect=[0, 0, 1, 1.2, 1.4, 4, 5.5]):
            rules.update(1, {1, 2}, {1}, {}, {1, 2})
            rules.update(1, {2}, {1}, {}, {1, 2})
            self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['suspicious_contact'])
            rules.update(1, set(), set(), {}, {3})
            self.assertEqual(rules.update(1, {3}, set(), {}, {3}), [])
            rules.update(1, set(), set(), {}, {3})
            self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['suspicious_contact'])

    def test_brief_drink_dropout_preserves_owner_and_clears_active_alerts(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        self.assertEqual(rules.missing(set()), [])
        rules.update(1, {2}, {1}, {}, {1, 2})
        self.assertEqual(rules.drinks[1]['owner'], 2)
        self.assertEqual(rules.drinks[1]['alerts'], {})

    def test_missing_drink_clears_owner_after_dropout_tolerance(self):
        from unittest.mock import patch
        rules = DrinkRules()
        with patch('drink_rules.time.monotonic', side_effect=[0, 0.1, 0.2, 1.3]):
            rules.update(1, {1, 2}, {1}, {}, {1, 2})
            rules.update(1, {2}, {1}, {}, {1, 2})
            self.assertEqual(rules.missing(set()), [])
            self.assertEqual(rules.missing(set()), [1])
        self.assertIsNone(rules.drinks[1]['owner'])
        self.assertIsNone(rules.drinks[1]['handoff'])
        with patch('drink_rules.time.monotonic', side_effect=[2, 2.1, 2.2, 3.3, 4.4]):
            rules.update(2, {1, 2}, {1}, {}, {1, 2})
            rules.update(2, {2}, {1}, {}, {1, 2})
            rules.update(2, {3}, set(), {}, {3})
            self.assertEqual(rules.missing(set()), [])
            self.assertEqual(rules.missing(set()), [2])
        self.assertIsNone(rules.drinks[2]['owner'])
        self.assertEqual(rules.drinks[2]['alerts'], {})

    def test_disappeared_drink_owner_is_unknown_when_drink_returns(self):
        from unittest.mock import patch
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        rules.update(1, {2}, {1}, {}, {1, 2})
        self.assertEqual(rules.drinks[1]['owner'], 2)

        with patch('drink_rules.time.monotonic', side_effect=[0, 1.1]):
            self.assertEqual(rules.missing(set()), [])
            self.assertEqual(rules.missing(set()), [1])
        self.assertIsNone(rules.drinks[1]['owner'])
        self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['ownership_unknown'])

    def test_handoff_is_unknown_when_bartender_leaves_view(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        self.assertIn('ownership_unknown', rules.update(1, {2}, set(), {}, {2}))
        self.assertIsNone(rules.drinks[1]['owner'])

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
        events = rules.update(1, {4}, set(), {}, {2, 4})
        self.assertEqual(events, ['attention_unknown'])
        self.assertNotIn('suspicious_contact', events)
        self.assertEqual(rules.drinks[1]['alerts'], {4: 'attention_unknown'})
        rules.update(2, {1, 2}, {1}, {}, {1, 2})
        self.assertIn('ownership_unknown', rules.update(2, set(), {1}, {}, {1, 2}))

    def test_ambiguous_pass_clears_owner_and_uncertain_person_does_not_keep_drink(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        rules.update(1, {2}, {1}, {}, {1, 2})
        rules.update(1, {2, 3}, set(), {2: True}, {2, 3})
        events = rules.update(1, {2, 3, 4}, set(), {2: True}, {2, 3, 4})
        self.assertIn('ownership_unknown', events)
        self.assertIsNone(rules.drinks[1]['owner'])
        rules.update(1, {3}, set(), {2: True}, {2, 3})
        self.assertIsNone(rules.drinks[1]['owner'])
        self.assertNotIn('suspicious_contact', rules.drinks[1]['alerts'].values())

        rules.update(5, {1, 8}, {1}, {}, {1, 8})
        rules.update(5, {8}, {1}, {}, {1, 8})
        self.assertEqual(rules.drinks[5]['owner'], 8)
        events = rules.update(5, {8}, set(), {8: True}, {8}, uncertain_people={8})
        self.assertIn('ownership_unknown', events)
        self.assertIsNone(rules.drinks[5]['owner'])
        self.assertNotIn('suspicious_contact', events)

    def test_recipient_letting_go_cancels_the_pass_and_keeps_the_owner(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        rules.update(1, {2}, {1}, {}, {1, 2})
        rules.update(1, {2, 3}, set(), {2: True}, {2, 3})
        events = rules.update(1, {2}, set(), {2: True}, {2, 3})
        self.assertEqual(rules.drinks[1]['owner'], 2)
        self.assertIsNone(rules.drinks[1]['handoff'])
        self.assertNotIn('ownership_unknown', events)

    def test_visible_handoff_requires_giver_release_and_uncertainty_stays_reviewable(self):
        rules = DrinkRules()
        rules.update(1, {1, 2}, {1}, {}, {1, 2})
        self.assertIsNone(rules.drinks[1]['owner'])
        events = rules.update(1, {1, 2}, {1}, {}, {1, 2}, ambiguous=True)
        self.assertEqual(events, ['ownership_unknown'])
        self.assertIsNone(rules.drinks[1]['owner'])
        self.assertNotIn('suspicious_contact', events)

    def test_new_suspicious_contact_episode_emits_again_after_detector_gap(self):
        from unittest.mock import patch
        rules = DrinkRules()
        with patch('drink_rules.time.monotonic', side_effect=[0, 0, 2, 2.1, 3.2]):
            rules.update(1, {1, 2}, {1}, {}, {1, 2})
            rules.update(1, {2}, {1}, {}, {1, 2})
            self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['suspicious_contact'])
            rules.update(1, set(), set(), {}, {3})
            self.assertEqual(rules.update(1, {3}, set(), {}, {3}), ['suspicious_contact'])
