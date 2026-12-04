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

    def test_processing_does_not_publish_unprocessed_camera_frames(self):
        from live_monitor import CameraReader
        from unittest.mock import Mock
        read = threading.Event()
        stop = threading.Event()
        def camera_read():
            read.set()
            stop.set()
            return True, object()
        camera = Mock()
        camera.read.side_effect = camera_read
        callback = Mock()
        reader = CameraReader(camera, None, callback, Mock())
        reader.processing = True
        reader.start()
        self.assertTrue(read.wait(1))
        reader.close()
        callback.assert_not_called()

    def test_blocked_camera_read_does_not_publish_after_stop(self):
        from live_monitor import CameraReader
        from unittest.mock import Mock
        entered, resume = threading.Event(), threading.Event()
        stop = threading.Event()
        def read():
            entered.set()
            resume.wait(1)
            return True, object()
        camera = Mock()
        camera.read.side_effect = read
        callback = Mock()
        reader = CameraReader(camera, stop, callback, Mock())
        reader.start()
        self.assertTrue(entered.wait(1))
        stop.set()
        closer = threading.Thread(target=reader.close)
        closer.start()
        self.assertTrue(closer.is_alive())
        resume.set()
        closer.join(1)
        self.assertFalse(closer.is_alive())
        callback.assert_not_called()
