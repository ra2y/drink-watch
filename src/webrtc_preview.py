import asyncio
import threading

from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription, VideoStreamTrack
from av import VideoFrame


class PreviewTrack(VideoStreamTrack):
    def __init__(self, monitor):
        super().__init__()
        self.monitor = monitor
        self.last_frame = None

    async def recv(self):
        pts, time_base = await self.next_timestamp()
        while self.monitor.frame is None or self.monitor.frame is self.last_frame:
            await asyncio.sleep(0.03)
        image = self.monitor.frame
        self.last_frame = image
        frame = VideoFrame.from_ndarray(image, format='bgr24')
        frame.pts, frame.time_base = pts, time_base
        return frame


class PreviewPeer:
    def __init__(self, monitor):
        self.monitor = monitor
        self.loop = asyncio.new_event_loop()
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()
        self.peer = None

    async def answer_offer(self, sdp):
        if self.peer is not None:
            await self.peer.close()
        self.peer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        self.peer.addTrack(PreviewTrack(self.monitor))
        await self.peer.setRemoteDescription(RTCSessionDescription(sdp=sdp, type='offer'))
        await self.peer.setLocalDescription(await self.peer.createAnswer())
        return self.peer.localDescription.sdp

    def answer(self, sdp):
        return asyncio.run_coroutine_threadsafe(self.answer_offer(sdp), self.loop).result(timeout=15)

    def close(self):
        if self.loop.is_running():
            if self.peer is not None:
                asyncio.run_coroutine_threadsafe(self.peer.close(), self.loop).result(timeout=5)
            self.loop.call_soon_threadsafe(self.loop.stop)
            self.thread.join(timeout=5)
            self.loop.close()
