import io
import ssl
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from model_download import download_model


class ModelDownloadTests(unittest.TestCase):
    def test_download_verifies_tls_and_writes_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'model.task'
            with patch('model_download.urllib.request.urlopen', return_value=io.BytesIO(b'model')) as request:
                download_model('https://example.com/model', path)
            context = request.call_args.kwargs['context']
            self.assertTrue(context.check_hostname)
            self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
            self.assertTrue(context.get_ca_certs())
            self.assertEqual(path.read_bytes(), b'model')

    def test_failed_download_does_not_leave_partial_model(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'model.task'
            with patch('model_download.urllib.request.urlopen', side_effect=OSError('failed')):
                with self.assertRaises(OSError):
                    download_model('https://example.com/model', path)
            self.assertEqual(list(Path(directory).iterdir()), [])
