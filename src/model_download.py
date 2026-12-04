import os
import shutil
import ssl
import tempfile
import urllib.request

import certifi


def download_model(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    context = ssl.create_default_context(cafile=certifi.where())
    temp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
            temp = file.name
            with urllib.request.urlopen(url, context=context, timeout=60) as response:
                shutil.copyfileobj(response, file)
        os.replace(temp, path)
    finally:
        if temp and os.path.exists(temp):
            os.unlink(temp)
