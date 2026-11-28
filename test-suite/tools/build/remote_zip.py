"""Read members of a large zip on Zenodo through HTTP range requests, without downloading the whole file."""
import io
import os
import struct
import time
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "test-suite-builder/0.1"}


def url_for(rec_id, name):
    return f"https://zenodo.org/records/{rec_id}/files/{name}?download=1"


def get_range(url, a, b, tries=6):
    for k in range(tries):
        try:
            rq = urllib.request.Request(url, headers={**UA, "Range": f"bytes={a}-{b}"})
            with urllib.request.urlopen(rq, timeout=120) as r:
                data = r.read()
            if len(data) == b - a + 1:
                return data
        except Exception:
            pass
        time.sleep(2 + 3 * k)
    raise IOError(f"range {a}-{b} of {url} failed")


class HTTPFile(io.RawIOBase):
    """Seekable read-only file over HTTP, with a small block cache (for central directories)."""

    def __init__(self, url, size, block=1 << 20):
        self.url, self.size, self.pos, self.block, self.cache = url, size, 0, block, {}

    def seekable(self):
        return True

    def readable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def tell(self):
        return self.pos

    def _blk(self, i):
        if i not in self.cache:
            a = i * self.block
            self.cache[i] = get_range(self.url, a, min(a + self.block, self.size) - 1)
        return self.cache[i]

    def read(self, n=-1):
        if n < 0:
            n = self.size - self.pos
        n = max(0, min(n, self.size - self.pos))
        out = bytearray()
        while len(out) < n:
            i, o = divmod(self.pos, self.block)
            chunk = self._blk(i)[o:o + n - len(out)]
            out += chunk
            self.pos += len(chunk)
        return bytes(out)

    def readinto(self, b):
        d = self.read(len(b))
        b[:len(d)] = d
        return len(d)


def index(rec_id, name, size):
    """-> {member name: (ZipInfo, data_offset)} using only the central directory and local headers on demand."""
    f = HTTPFile(url_for(rec_id, name), size)
    z = zipfile.ZipFile(f)
    return z, f


def data_offset(f, info):
    f.seek(info.header_offset)
    h = f.read(30)
    nlen, xlen = struct.unpack("<HH", h[26:30])
    return info.header_offset + 30 + nlen + xlen


def fetch_parallel(url, a, b, out_path, part=16 << 20, workers=8):
    """Download bytes [a, b] to out_path with parallel range requests."""
    spans = [(s, min(s + part, b + 1) - 1) for s in range(a, b + 1, part)]
    with open(out_path, "wb") as fo:
        fo.truncate(b - a + 1)
    def one(sp):
        d = get_range(url, *sp)
        with open(out_path, "r+b") as fo:
            fo.seek(sp[0] - a)
            fo.write(d)
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(one, spans))


def inflate_slice(comp_path, method, skip, length, out):
    """Decompress a member's data stream from comp_path, discard the first `skip` bytes, write `length` bytes."""
    dec = zlib.decompressobj(-15) if method == zipfile.ZIP_DEFLATED else None
    pos, written = 0, 0
    with open(comp_path, "rb") as fi:
        while written < length:
            c = fi.read(1 << 22)
            if not c:
                break
            d = dec.decompress(c) if dec else c
            if pos + len(d) > skip:
                lo = max(0, skip - pos)
                take = d[lo:lo + length - written]
                out.write(take)
                written += len(take)
            pos += len(d)
    return written
