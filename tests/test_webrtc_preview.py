import asyncio
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from aiortc import RTCConfiguration, RTCPeerConnection, RTCSessionDescription

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from webrtc_preview import PreviewPeer


class PreviewTests(unittest.TestCase):
    def test_video_track_delivers_monitor_frame(self):
        async def run():
            monitor = SimpleNamespace(frame=np.full((32, 48, 3), 160, dtype=np.uint8))
            server = PreviewPeer(monitor)
            client = RTCPeerConnection(RTCConfiguration(iceServers=[]))
            received = asyncio.Future()
            @client.on('track')
            def track_received(track):
                received.set_result(track)
            try:
                client.addTransceiver('video', direction='recvonly')
                await client.setLocalDescription(await client.createOffer())
                answer = await asyncio.to_thread(server.answer, client.localDescription.sdp)
                await client.setRemoteDescription(RTCSessionDescription(sdp=answer, type='answer'))
                track = await asyncio.wait_for(received, 5)
                frame = await asyncio.wait_for(track.recv(), 10)
                self.assertEqual((frame.width, frame.height), (48, 32))
                self.assertGreater(frame.to_ndarray(format='bgr24').mean(), 120)
            finally:
                await client.close()
                await asyncio.to_thread(server.close)
        asyncio.run(run())
