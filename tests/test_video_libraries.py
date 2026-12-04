import subprocess
import sys
import unittest


class VideoLibrariesTest(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'darwin', 'macOS library conflict')
    def test_opencv_and_pyav_import_without_duplicate_classes(self):
        result = subprocess.run([sys.executable, '-c', 'import cv2; import av'], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn('AVFFrameReceiver is implemented in both', result.stderr)
        self.assertNotIn('AVFAudioReceiver is implemented in both', result.stderr)
