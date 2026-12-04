import threading
import time


class LiveMonitor:
    def __init__(self):
        self.stop_event = threading.Event()
        self.thread = None
        self.frame = None
        self.error = None
        self.frame_time = None

    def start(self, camera_index):
        if self.thread is not None and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.frame = None
        self.frame_time = None
        self.error = None
        self.thread = threading.Thread(target=self.run, args=(camera_index,), daemon=True)
        self.thread.start()

    def stop(self):
        self.stop_event.set()

    def run(self, camera_index):
        try:
            from main import main as capture
            capture(camera_index, frame_callback=self.set_frame, stop_event=self.stop_event)
        except (Exception, SystemExit) as error:
            self.error = str(error)
        finally:
            self.stop_event.set()

    def set_frame(self, frame):
        self.frame = frame.copy()
        self.frame_time = time.monotonic()
