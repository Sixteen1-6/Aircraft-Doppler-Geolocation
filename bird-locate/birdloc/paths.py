"""Data folders. Nothing big lives in the repository: everything is under $FLYOVER_DATA (default ~/flyover-data),
the same rule as scripts/fetch_data.py. Folders are created when asked for, never on import."""
from __future__ import annotations

import os
import re
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = PACKAGE_DIR.parent                  # bird-locate/
DATA_DIR = PACKAGE_DIR / "data"                   # small committed reference data
CASES_FILE = PROJECT_DIR / "cases" / "cases.json"
TRUTH_FILE = PROJECT_DIR / "cases" / "truth.json"


def data_root():
    root = os.environ.get("FLYOVER_DATA") or os.path.join(os.path.expanduser("~"), "flyover-data")
    os.makedirs(root, exist_ok=True)
    return Path(root)


def _made(path):
    path.mkdir(parents=True, exist_ok=True)
    return path


def models_dir():
    return _made(data_root() / "birdloc" / "models")


def cache_dir():
    return _made(data_root() / "birdloc" / "cache")


def audio_dir():
    return _made(data_root() / "audio" / "birdloc")


def work_dir():
    return _made(data_root() / "work" / "birdloc")


def shown(path):
    """A path as written into results and logs: $FLYOVER_DATA/... instead of the machine's own folder."""
    p = Path(path).resolve()
    try:
        return "$FLYOVER_DATA/" + p.relative_to(data_root().resolve()).as_posix()
    except ValueError:
        return p.name


def scrub(text, folders=()):
    """Error text as it goes into a result.json: the data folder becomes $FLYOVER_DATA, the home folder ~, and
    each of `folders` (for example the folder of the audio file) is dropped, so that a failed run carries no
    machine path. Every spelling a message may use is replaced: either slash, and the doubled backslashes of a
    repr. The full text stays in error.txt and run.log, which are not copied into the repository."""
    bases = [(str(Path(f).resolve()), "") for f in folders]
    bases += [(str(data_root().resolve()), "$FLYOVER_DATA"), (str(Path.home().resolve()), "~")]
    flags = re.IGNORECASE if os.name == "nt" else 0
    for base, name in sorted(bases, key=lambda b: -len(b[0])):          # the longest (most specific) first
        if len(base) < 4:                                                # never a bare drive or "/"
            continue
        for form in {base, base.replace("\\", "/"), base.replace("\\", "\\\\")}:
            sep = "" if name else r"[\\/]{0,2}"                          # a dropped folder takes its separator
            text = re.sub(re.escape(form) + sep, lambda _m, n=name: n, text, flags=flags)
    return text


def set_model_env(allow_download=False):
    """Must run before `birdnet` is imported: it reads these variables at import time."""
    os.environ["BIRDNET_APP_DATA"] = str(models_dir().resolve())
    if allow_download:
        os.environ.pop("BIRDNET_OFFLINE", None)
    else:
        os.environ["BIRDNET_OFFLINE"] = "1"
