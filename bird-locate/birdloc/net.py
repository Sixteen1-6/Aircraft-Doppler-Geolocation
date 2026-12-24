"""Polite HTTP for the test-case downloads and the GBIF counts: one request at a time, a pause per host,
backoff on 429 and 5xx.

Standard library only. Every request carries a generic client name and nothing about the person running it.
(The module is not called http.py: run from inside the package folder, that name would shadow the standard library.)
"""
from __future__ import annotations

import hashlib
import http.client
import io
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
import zlib
from pathlib import Path

USER_AGENT = "birdloc/0.1 (audio research script)"
MIN_GAP_S = 1.0          # between two requests to one host
MAX_TRIES = 4
RETRY_STATUS = (429, 500, 502, 503, 504)   # busy or briefly failing server: wait and ask again
TIMEOUT_S = 60
BLOCK = 256 * 1024       # range-request block for remote zip members

_last_request = {}


class NotObtained(Exception):
    """A download that did not produce the expected bytes. The message is what gets reported."""


class _BrokenBody(Exception):
    """The connection broke, stalled or ended early while an answer's body was being read."""


def _pause(url):
    host = urllib.parse.urlsplit(url).netloc
    wait = _last_request.get(host, 0.0) + MIN_GAP_S - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    _last_request[host] = time.monotonic()


def open_url(url, headers=None, method="GET", passthrough=()):
    """urlopen with the client name, the per-host pause and backoff. Returns the open response.

    An HTTP error whose status is in `passthrough` is returned instead of raised (it has .status and .read()),
    for a caller that has to read the body of a refusal.
    """
    if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
        raise NotObtained(f"not an http(s) URL: {url}")
    last = None
    for attempt in range(MAX_TRIES):
        _pause(url)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})}, method=method)
        try:
            return urllib.request.urlopen(req, timeout=TIMEOUT_S)   # http(s) only: checked above
        except urllib.error.HTTPError as exc:
            if exc.code in passthrough:
                return exc
            last = f"HTTP {exc.code} {exc.reason}"
            if exc.code not in RETRY_STATUS or attempt == MAX_TRIES - 1:
                raise NotObtained(f"{last} for {url}") from None
            retry = exc.headers.get("Retry-After", "")
            time.sleep(min(120.0, float(retry)) if retry.isdigit() else 2.0 * 2 ** attempt)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            last = f"{type(exc).__name__}: {getattr(exc, 'reason', exc)}"
            if attempt == MAX_TRIES - 1:
                raise NotObtained(f"{last} for {url}") from None
            time.sleep(2.0 * 2 ** attempt)
    raise NotObtained(f"{last} for {url}")


def _read(resp, n=None):
    """resp.read(n), with a network failure while reading turned into _BrokenBody. Only the read from the remote
    is guarded: an error writing a local file is not a download problem and is left alone."""
    try:
        data = resp.read() if n is None else resp.read(n)
    except (OSError, http.client.HTTPException) as exc:      # IncompleteRead, timeouts, resets
        raise _BrokenBody(f"{type(exc).__name__}: {exc}") from None
    left = getattr(resp, "length", None)
    if not data and isinstance(left, int) and left > 0:
        raise _BrokenBody(f"the connection closed with {left} bytes of the answer still to come")
    return data


def _with_body(url, consume, headers=None, passthrough=()):
    """Open url and return consume(resp). A body that breaks while it is read is asked for again, with the same
    backoff as a failed request; after MAX_TRIES it is NotObtained. consume must start from scratch each time."""
    last = None
    for attempt in range(MAX_TRIES):
        with open_url(url, headers=headers, passthrough=passthrough) as resp:
            try:
                return consume(resp)
            except _BrokenBody as exc:
                last = str(exc)
        if attempt < MAX_TRIES - 1:
            time.sleep(2.0 * 2 ** attempt)
    raise NotObtained(f"{last} ({MAX_TRIES} tries) while reading {url}")


def get(url, passthrough=()):
    """(status, body) of one GET. Statuses in `passthrough` come back with their body instead of raising."""
    return _with_body(url, lambda resp: (resp.status, _read(resp)), passthrough=passthrough)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _check(part, dst, expect_bytes, expect_sha256):
    """Raise NotObtained, keeping the bytes as <dst>.rejected, unless size and SHA-256 match."""
    part, dst = Path(part), Path(dst)
    size, got = part.stat().st_size, _sha256(part)
    if (expect_bytes is not None and size != expect_bytes) or got != expect_sha256:
        rejected = dst.with_name(dst.name + ".rejected")
        os.replace(part, rejected)
        raise NotObtained(f"{dst.name}: SHA-256 {got} ({size} bytes) does not match {expect_sha256} "
                          f"({expect_bytes} bytes). The source may have been re-encoded; results will not be "
                          f"comparable. Kept as {rejected.name}.")


def have(dst, expect_bytes, expect_sha256):
    """True when dst already holds the expected bytes (re-hashed, never trusted by name)."""
    dst = Path(dst)
    return (dst.is_file() and (expect_bytes is None or dst.stat().st_size == expect_bytes)
            and _sha256(dst) == expect_sha256)


def download(url, dst, expect_bytes, expect_sha256):
    """Stream url to dst through dst.part, then check size and SHA-256. Returns "reused" or "downloaded"."""
    dst = Path(dst)
    if have(dst, expect_bytes, expect_sha256):
        return "reused"
    part = dst.with_name(dst.name + ".part")

    def consume(resp):
        with open(part, "wb") as fh:                        # restarted from the first byte on every try
            for block in iter(lambda: _read(resp, 1 << 16), b""):
                fh.write(block)

    try:
        _with_body(url, consume)
        _check(part, dst, expect_bytes, expect_sha256)
        os.replace(part, dst)
    except BaseException:
        part.unlink(missing_ok=True)                        # never leave a half file behind
        raise
    return "downloaded"


class HttpRangeFile(io.RawIOBase):
    """A read-only, seekable file over HTTP range requests, for zipfile to read one member of a big archive.

    The server must answer 206 with Content-Range. A 200 answer means it ignored the range and would send the
    whole archive: that is refused.
    """

    def __init__(self, url):
        super().__init__()
        self.url = url
        self._pos = 0
        self._blocks = {}
        self.n_requests = 0
        self.size = None
        self._fetch(0, BLOCK - 1)        # learns the size from Content-Range

    def _fetch(self, start, end):
        self.n_requests += 1

        def consume(resp):
            if resp.status != 206:
                raise NotObtained(f"server answered HTTP {resp.status} to a range request; refusing to download "
                                  f"the whole archive: {self.url}")
            m = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", resp.headers.get("Content-Range", "").strip())
            if not m or int(m.group(1)) != start:
                raise NotObtained(f"no usable Content-Range in the answer from {self.url}")
            size, last = int(m.group(3)), int(m.group(2))
            if last != min(end, size - 1):
                raise NotObtained(f"the server answered bytes {start}-{last} to a request for bytes {start}-{end} "
                                  f"of {size}: {self.url}")
            data = _read(resp)
            if len(data) != last - start + 1:
                raise _BrokenBody(f"{len(data)} bytes in a range answer that announced {last - start + 1}")
            return size, data

        self.size, data = _with_body(self.url, consume, headers={"Range": f"bytes={start}-{end}"})
        for off in range(0, len(data), BLOCK):
            self._blocks[(start + off) // BLOCK] = data[off:off + BLOCK]

    def seekable(self):
        return True

    def readable(self):
        return True

    def tell(self):
        return self._pos

    def seek(self, offset, whence=io.SEEK_SET):
        base = {io.SEEK_SET: 0, io.SEEK_CUR: self._pos, io.SEEK_END: self.size}[whence]
        self._pos = max(0, base + offset)
        return self._pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self._pos
        n = max(0, min(n, self.size - self._pos))
        if n == 0:
            return b""
        first, last = self._pos // BLOCK, (self._pos + n - 1) // BLOCK
        missing = [b for b in range(first, last + 1) if b not in self._blocks]
        if missing:
            self._fetch(missing[0] * BLOCK, min(self.size, (missing[-1] + 1) * BLOCK) - 1)
        data = b"".join(self._blocks[b] for b in range(first, last + 1))
        start = self._pos - first * BLOCK
        self._pos += n
        if len(self._blocks) > 64:       # keep the cache small; the central directory is read first, once
            for b in sorted(self._blocks)[:-32]:
                del self._blocks[b]
        return data[start:start + n]

    def readinto(self, buf):
        data = self.read(len(buf))
        buf[: len(data)] = data
        return len(data)


def download_zip_member(zip_url, member, dst, member_crc32, member_bytes, expect_sha256):
    """Extract one member of a remote zip to dst without downloading the archive.

    The central directory's CRC-32 and size are compared with the manifest before the member is read; the
    extracted bytes are then checked against the SHA-256. dst is named by the caller, never by the zip.
    """
    dst = Path(dst)
    if have(dst, member_bytes, expect_sha256):
        return "reused"
    part = dst.with_name(dst.name + ".part")
    try:
        remote = HttpRangeFile(zip_url)
        with zipfile.ZipFile(io.BufferedReader(remote, buffer_size=BLOCK)) as zf:
            try:
                info = zf.getinfo(member)
            except KeyError:
                raise NotObtained(f"no member {member!r} in {zip_url}") from None
            crc_differs = member_crc32 is not None and member_crc32 != info.CRC
            size_differs = member_bytes is not None and info.file_size != member_bytes
            if crc_differs or size_differs:
                want = "none" if member_crc32 is None else f"{member_crc32:08x}"
                raise NotObtained(f"zip member {member!r}: CRC-32 {info.CRC:08x}, {info.file_size} bytes in the "
                                  f"archive do not match the manifest ({want}, {member_bytes} bytes)")
            with zf.open(info) as src, open(part, "wb") as fh:
                for block in iter(lambda: src.read(1 << 16), b""):
                    fh.write(block)
        _check(part, dst, member_bytes, expect_sha256)
        os.replace(part, dst)
    except (zipfile.BadZipFile, zlib.error, EOFError) as exc:
        part.unlink(missing_ok=True)
        raise NotObtained(f"the archive could not be read ({type(exc).__name__}: {exc}): {zip_url}") from None
    except BaseException:
        part.unlink(missing_ok=True)
        raise
    return "downloaded"
