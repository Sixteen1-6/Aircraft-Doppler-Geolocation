"""Every file the pipeline downloads goes through aria2 (aria2c): resumable, several connections per large file,
retries, and many small files in one batch. aria2c is a required dependency; there is no other downloader.

    download(url, dst)              one file (written whole: a file that exists is complete)
    download_many([(url, dst), ...]) many small files at once (terrain and map tiles)
    read(url)                        a small file's bytes (a release listing, a JSON record)
    exists(url)                      whether url can be downloaded (aria2c --dry-run)
    require()                        the aria2c path, or Aria2Missing (an OSError) with how to install it

Install aria2: Debian/Ubuntu `sudo apt-get install aria2`, macOS `brew install aria2`, Windows
`winget install aria2.aria2` (or `python scripts/bootstrap.py --install-apps`).
"""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

UA = "aircraft-doppler-geolocation (aria2)"
INSTALL = ("aria2c (aria2) is required for every download and was not found on PATH. Install it: "
           "Debian/Ubuntu `sudo apt-get install aria2`, macOS `brew install aria2`, Windows `winget install "
           "aria2.aria2`; or run `python scripts/bootstrap.py --install-apps`.")


class Aria2Missing(OSError):
    """aria2c is not installed. An OSError, so a download that has a fallback (afg's built-in type table, the web
    copy of MathJax) still falls back; everything else stops with the install hint."""


def require():
    """The aria2c executable, or Aria2Missing with how to install it."""
    exe = shutil.which("aria2c")
    if exe is None:
        raise Aria2Missing(INSTALL)
    return exe


def _common(connections):
    args = [require(), "--continue=true", "--allow-overwrite=true", "--auto-file-renaming=false",
            "--max-tries=8", "--retry-wait=5", "--timeout=60", "--connect-timeout=30",
            f"--max-connection-per-server={connections}", f"--split={connections}", "--min-split-size=20M",
            "--file-allocation=none", f"--user-agent={UA}", "--console-log-level=warn", "--download-result=hide"]
    ca = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE")
    if ca and Path(ca).exists():                       # a proxy with its own certificate authority (aria2's GnuTLS
        args.append(f"--ca-certificate={ca}")          # does not read these variables itself)
    return args


def _part(dst, resume):
    """The file aria2c writes into until the download is complete. resume=True: one fixed name, so a later call
    continues a dropped download (large files); else a name of this process and thread, so runs and threads that
    fetch the same small file at once never write into one file."""
    if resume:
        return dst.with_name(dst.name + ".part")
    return dst.with_name(f"{dst.name}.{os.getpid()}.{threading.get_ident()}.part")


def download(url, dst, connections=8, progress=False, headers=(), resume=False):
    """Download url to dst with aria2c and return dst; dst itself appears only when the file is complete. With
    resume=True a dropped download is continued on the next call. Raises OSError when aria2c fails."""
    dst = Path(dst)
    dst.parent.mkdir(parents=True, exist_ok=True)
    part = _part(dst, resume)
    cmd = _common(connections) + [f"--dir={part.parent}", f"--out={part.name}",
                                  f"--summary-interval={30 if progress else 0}"]
    cmd += [f"--header={h}" for h in headers]
    r = subprocess.run(cmd + [url], stdout=None if progress else subprocess.DEVNULL, stderr=subprocess.PIPE,
                       text=True)
    if r.returncode != 0 or not part.exists() or Path(str(part) + ".aria2").exists():
        if not resume:
            for f in (part, Path(str(part) + ".aria2")):
                f.unlink(missing_ok=True)
        raise OSError(f"aria2c could not download {url} (exit {r.returncode}): {r.stderr.strip()[-400:]}")
    os.replace(part, dst)
    return dst


def download_many(items, connections=16):
    """Download [(url, dst), ...] in one aria2c run, up to `connections` at a time; files already present are left
    alone. Returns the destinations. Raises OSError naming the first file that failed."""
    todo = list({Path(d): u for u, d in items if not Path(d).exists()}.items())      # each file once
    if not todo:
        return [Path(d) for _u, d in items]
    with tempfile.NamedTemporaryFile("w", suffix=".aria2-input", delete=False) as f:
        for d, u in todo:
            d.parent.mkdir(parents=True, exist_ok=True)
            f.write(f"{u}\n  dir={d.parent}\n  out={_part(d, False).name}\n")
        listing = f.name
    try:
        cmd = _common(1) + [f"--max-concurrent-downloads={connections}", "--summary-interval=0",
                            f"--input-file={listing}"]
        r = subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    finally:
        os.unlink(listing)
    failed = []
    for d, u in todo:
        part = _part(d, False)
        if part.exists() and not Path(str(part) + ".aria2").exists():
            os.replace(part, d)
        else:
            failed.append(u)
            for f in (part, Path(str(part) + ".aria2")):
                f.unlink(missing_ok=True)
    if failed:
        raise OSError(f"aria2c could not download {len(failed)} of {len(todo)} files (exit {r.returncode}), "
                      f"first {failed[0]}: {r.stderr.strip()[-400:]}")
    return [Path(d) for _u, d in items]


def read(url, headers=()):
    """The bytes of a small file at url, downloaded with aria2c into a temporary folder."""
    with tempfile.TemporaryDirectory() as d:
        return download(url, Path(d) / "file", connections=1, headers=headers).read_bytes()


def exists(url):
    """True when aria2c can reach url and the server has the file (aria2c --dry-run: nothing is written)."""
    r = subprocess.run(_common(1) + ["--dry-run=true", "--max-tries=2", url], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL)
    return r.returncode == 0
