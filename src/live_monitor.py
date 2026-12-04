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


class CameraReader:
    def __init__(self, camera, stop_event, frame_callback, draw_detections):
        self.camera = camera
        self.stop_event = stop_event
        self.frame_callback = frame_callback
        self.draw_detections = draw_detections
        self.ready = threading.Condition()
        self.stopped = threading.Event()
        self.frame = None
        self.detections = None
        self.error = None
        self.thread = threading.Thread(target=self.run, daemon=True)

    def start(self):
        self.thread.start()

    def run(self):
        try:
            deadline = time.monotonic() + 3
            received = False
            while not self.stopped.is_set() and (self.stop_event is None or not self.stop_event.is_set()):
                success, frame = self.camera.read()
                if self.stopped.is_set() or (self.stop_event is not None and self.stop_event.is_set()):
                    break
                if not success:
                    if not received and time.monotonic() < deadline:
                        self.stopped.wait(0.1)
                        continue
                    if self.stop_event is None or not self.stop_event.is_set():
                        self.error = 'Could not read a frame from the camera.'
                    break
                received = True
                if self.frame_callback is not None:
                    preview = frame.copy()
                    detections = self.detections
                    if detections is not None and time.monotonic() - detections[2] < 1:
                        self.draw_detections(preview, *detections[:2])
                    self.frame_callback(preview)
                with self.ready:
                    self.frame = frame
                    self.ready.notify()
        except Exception as error:
            self.error = f'Camera preview failed: {error}'
        finally:
            self.stopped.set()
            with self.ready:
                self.ready.notify()

    def next_frame(self):
        with self.ready:
            self.ready.wait_for(lambda: self.frame is not None or self.stopped.is_set(), timeout=0.2)
            if self.frame is None and self.error:
                raise RuntimeError(self.error)
            frame, self.frame = self.frame, None
            return frame

    def update_detections(self, objects, hands):
        self.detections = (objects, hands, time.monotonic())

    def close(self):
        self.stopped.set()
        if self.thread.ident is not None:
            self.thread.join()
