"""Pull the test material for the sharpness experiments.

Both sets live inside multi-gigabyte zip files on the Hugging Face Hub. Zip
keeps its index at the end, so HTTP range requests can read the index and then
just the members wanted, without downloading the archive.

    python3 -I fetch_data.py DATA_DIR

BSD (Zhong et al., "Efficient Spatio-Temporal Recurrent Neural Network for
Video Deblurring", ECCV 2020), 2 ms / 16 ms split: blurred frames and their
sharp twins from a beam-splitter rig. Real-Blurred-Videos: ten hand-held
clips, MIT licence. Neither is committed to the repository.
"""
import io
import os
import re
import ssl
import sys
import threading
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

CTX = ssl.create_default_context(cafile=os.environ.get('SSL_CERT_FILE') or None)

SETS = [
    (
        'https://huggingface.co/datasets/RuixuanJiang/Video_Deblurring_Datasets/resolve/main/BSD/BSD_2ms16ms.zip',
        r'test/(015|028|044|069|080|107|120|129)/(Blur|Sharp)/RGB/.*\.png$',
    ),
    (
        'https://huggingface.co/datasets/FrankZhou01/Real-Blurred-Videos/resolve/main/Real-Blurred-Videos.zip',
        r'blur_video_0(0[1-9]|10)/.*\.png$',
    ),
]


class RemoteFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests."""

    def __init__(self, url):
        with urllib.request.urlopen(urllib.request.Request(url, method='HEAD'), context=CTX) as r:
            self.size = int(r.headers['Content-Length'])
            self.url = r.url
        self.pos = 0

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos

    def readinto(self, b):
        if self.pos >= self.size or len(b) == 0:
            return 0
        end = min(self.size, self.pos + len(b)) - 1
        req = urllib.request.Request(self.url, headers={'Range': f'bytes={self.pos}-{end}'})
        with urllib.request.urlopen(req, context=CTX) as r:
            data = r.read()
        b[: len(data)] = data
        self.pos += len(data)
        return len(data)


def fetch(url, pattern, outdir):
    local = threading.local()

    def archive():
        if not hasattr(local, 'z'):
            local.z = zipfile.ZipFile(io.BufferedReader(RemoteFile(url), buffer_size=1 << 20))
        return local.z

    wanted = re.compile(pattern)
    names = [
        i.filename
        for i in archive().infolist()
        if wanted.search(i.filename) and 'MACOSX' not in i.filename and not i.filename.endswith('/')
    ]

    def get(name):
        dest = os.path.join(outdir, name)
        if os.path.exists(dest):
            return
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = archive().read(name)
        with open(dest + '.part', 'wb') as f:
            f.write(data)
        os.replace(dest + '.part', dest)

    with ThreadPoolExecutor(12) as pool:
        list(pool.map(get, names))
    print(f'{len(names)} files from {url.rsplit("/", 1)[-1]}')


if __name__ == '__main__':
    for url, pattern in SETS:
        fetch(url, pattern, sys.argv[1])
