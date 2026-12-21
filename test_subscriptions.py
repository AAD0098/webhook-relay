import unittest

from subscriptions import Subscriptions


class SubscriptionTests(unittest.TestCase):
    def test_exact_and_prefix_are_isolated_and_deduplicated(self):
        rules = Subscriptions({
            "https://example.org/a": ["order.created", "order.*"],
            "https://example.org/b": ["order.created"],
            "https://example.org/c": [],
        })
        self.assertEqual(rules.targets("order.created"),
                         ["https://example.org/a", "https://example.org/b"])
        self.assertEqual(rules.targets("order.item.updated"), ["https://example.org/a"])
        for name in ("orders.created", "order", "Order.created", "other"):
            self.assertEqual(rules.targets(name), [])

    def test_invalid_patterns(self):
        for patterns in ("order.*", ["*"], ["order*"], ["order.*.new"], ["order..*"], [""]):
            with self.subTest(patterns=patterns), self.assertRaises(ValueError):
                Subscriptions({"https://example.org": patterns})

    def test_invalid_event_types(self):
        rules = Subscriptions({"https://example.org": ["order.*"]})
        for event in (None, "", "order.", "order..new", "order.*", "order. new"):
            with self.subTest(event=event), self.assertRaises(ValueError):
                rules.targets(event)
