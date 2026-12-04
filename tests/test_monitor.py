import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from live_monitor import LiveMonitor


class MonitorTests(unittest.TestCase):
    def test_start_is_idempotent_and_stop_allows_restart(self):
        monitor = LiveMonitor()
        started = threading.Event()
        calls = []
        def capture(index, frame_callback, stop_event):
            calls.append(index)
            started.set()
            stop_event.wait(2)
        with patch('main.main', side_effect=capture):
            monitor.start(0)
            self.assertTrue(started.wait(1))
            monitor.start(1)
            self.assertEqual(calls, [0])
            monitor.stop()
            monitor.thread.join(1)
            started.clear()
            monitor.start(1)
            self.assertTrue(started.wait(1))
            monitor.stop()
            monitor.thread.join(1)
            self.assertEqual(calls, [0, 1])
