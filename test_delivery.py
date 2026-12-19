import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from delivery import DeliveryError, DeliveryQueue


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "events.db"
        self.event = ("evt-1", "https://example.org/hook", b"\x00\xff", {"trace": ["a"]})
        self.send = Mock(side_effect=DeliveryError("timeout"))
        self.queue = DeliveryQueue(self.path, self.send, max_attempts=2)

    def test_exhaustion_and_replay_after_restart(self):
        self.assertFalse(self.queue.deliver(*self.event))
        self.assertEqual(self.send.call_count, 2)
        sender = Mock()
        reopened = DeliveryQueue(self.path, sender)
        self.assertEqual(reopened.list_dead_letters(), [{
            "event_id": "evt-1", "target_url": self.event[1], "payload": self.event[2],
            "metadata": self.event[3], "attempts": 2, "last_error": "timeout",
        }])
        self.assertTrue(reopened.replay("evt-1"))
        sender.assert_called_once_with(*self.event)
        self.assertEqual(self.queue.list_dead_letters(), [])
        with self.assertRaises(KeyError):
            self.queue.replay("evt-1")

    def test_failed_replay_keeps_one_record(self):
        self.queue.deliver(*self.event)
        with self.assertRaises(ValueError):
            self.queue.deliver(*self.event)
        self.assertEqual(self.send.call_count, 2)
        self.send.side_effect = DeliveryError("unavailable")
        self.assertFalse(self.queue.replay("evt-1"))
        row, = self.queue.list_dead_letters()
        self.assertEqual((row["attempts"], row["last_error"]), (4, "unavailable"))

    def test_transient_recovery(self):
        self.send.side_effect = [DeliveryError("busy"), None]
        self.assertTrue(self.queue.deliver(*self.event))
        self.assertEqual(self.queue.list_dead_letters(), [])
