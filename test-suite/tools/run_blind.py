#!/usr/bin/env python3
"""Run a batch of test-suite clips blind through ./locate, sized to the machine it runs on.

    python test-suite/tools/run_blind.py                          TS11-TS20, sized automatically
    python test-suite/tools/run_blind.py TS11 TS14-TS16           some clips
    python test-suite/tools/run_blind.py sealed                   every clip of a set in clips.json
    python test-suite/tools/run_blind.py --suite FOLDER           every clip of another suite, with its own clips.json
    python test-suite/tools/run_blind.py --dry-run                print the machine, the plan and the commands only
    python test-suite/tools/run_blind.py --jobs 2 --threads 4     fix the sizing yourself
    python test-suite/tools/run_blind.py --engine v3.3            the search before flyby/

Each clip runs once as `./locate CLIP DATE --no-hum --name CLIP_TAG` (the audio and its UTC date, nothing else), so the
run is exactly what that single ./locate run would do. --no-hum, because the blind tests ask about the date alone, and
because the clips of one date would all work out the pitch of the power grid at once. Only the speed settings differ
between machines: how many clips run at once (jobs) and how many cores each clip uses (threads: ./locate's --cores, or
v3.3's STEP4_WORKERS), which changes no result.

What it does, in order:
  1. refuses to start if the environment holds an answer key, a start time or a frozen setting (the names ./locate
     drops and blind_check.sh fails on);
  2. runs test-suite/tools/blind_check.sh (with --allow-known-history only when asked) and stops if it fails;
  3. checks each clip's SHA-256 against the suite's clips.json (a Git LFS pointer is reported as such);
  4. refuses to start without uv, aria2c (every download of ./locate goes through it) and bash;
  5. takes the clips one date after another. For each date it runs the first clip alone until the day's flights are on
     disk (parallel downloads of one day would collide), then the rest, at most `jobs` at once, each started only when
     the free memory holds another clip (wait_for_memory); if two clips in a row fail before the day is on disk,
     something they share is broken and the batch stops instead of failing every clip;
  6. writes, in DATA/blind_TAG/ (for another suite DATA/blind_TAG_FOLDER/): plan.json, guard.txt, CLIP.locate.log per
     clip, summary.json (exit codes, wall times, peak memory of each clip's whole process tree, verdicts) and
     results.json (one entry per clip in grade.py's format, for the grader).
It never grades. Running it again resumes: clips that already have an answer from this commit are not run again (v3.3
skips its finished steps). To change how many clips run at once during a run, write the number to the file `jobs`
in that folder (running clips are never stopped for it).

SIZING. jobs = min(clips, memory budget / memory per clip, usable cores / min threads); threads = usable cores / jobs.
Usable cores are the logical cores this process may use (CPU affinity and cgroup quotas count) minus reserve_cores.
The memory budget is the available memory (Linux, cgroup limits count) or the total (macOS, Windows), minus
reserve_mem_gb.

SETTINGS. Each one comes from, first to last: the command line; an environment variable; a config file; the
machine (auto). The config file is the first that exists of: --config PATH, $BLIND_CONFIG,
test-suite/blind.local.toml (git-ignored: one machine's settings), ~/.config/flyover/blind.toml
($XDG_CONFIG_HOME respected). TOML or JSON, by extension; see test-suite/tools/blind.example.toml.

    key               flag                    environment               default
    clips             CLIPS ...               BLIND_CLIPS               TS11-TS20 (another suite: all of it)
    suite             --suite FOLDER          BLIND_SUITE               test-suite
    engine            --engine E              BLIND_ENGINE              v4 (or v3.3)
    jobs              --jobs N                BLIND_JOBS                auto
    threads           --threads N             BLIND_THREADS             auto (v3.3: STEP4_WORKERS if set)
    cores             --cores N               BLIND_CORES               auto
    mem_gb            --mem-gb G              BLIND_MEM_GB              auto
    share             --share F               BLIND_SHARE               1 (0.5: plan with half the detected machine)
    mem_per_clip_gb   --mem-per-clip-gb G     BLIND_MEM_PER_CLIP_GB     4 (v3.3: 8)
    reserve_cores     --reserve-cores N       BLIND_RESERVE_CORES       1 (0 with 4 cores or fewer)
    reserve_mem_gb    --reserve-mem-gb G      BLIND_RESERVE_MEM_GB      10 % of memory, at least 2
    min_threads       --min-threads N         BLIND_MIN_THREADS         2
    data              --data DIR              BLIND_DATA                $WALK_DATA, $FLYOVER_DATA, ~/flyover-data
    tag               --tag TAG               BLIND_TAG                 the engine's version without dots (v41, v33)
    allow_known_history --allow-known-history BLIND_ALLOW_KNOWN_HISTORY false
    caffeinate        --no-caffeinate         BLIND_CAFFEINATE          true (macOS: keeps the machine awake)
    warmup            --no-warmup             BLIND_WARMUP              true
    wait_for_memory   --no-memory-wait        BLIND_WAIT_FOR_MEMORY     true
"""
import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
SUITE = TOOLS.parent
REPO = SUITE.parent
OLD = "v3.3"                           # the engine before flyby/
VERSIONS = {"v4": (REPO / "flyby" / "__init__.py", "VERSION"),       # where each engine's version is written
            OLD: (REPO / "walkthrough" / "oyster_bay" / "us" / "settings.py", "KC_VERSION")}
DEFAULT_CLIPS, DEFAULT_ENGINE = "TS11-TS20", "v4"
# what a blind run never takes from the environment: ./locate's UNSET list, blind_check.sh's variables and the
# frozen quiet-check names (common.frozen_overrides())
FORBIDDEN = ("INPUTS", "INPUTS_MODE", "START_UTC", "CLOCK_TOL", "ANSWER_KEY", "ANSWER_KEY_FILE", "DEV_TRUTH", "SPEC",
             "SCORE_STEADY", "RECORDING", "EVENT_EXEMPT_S", "STEP4_PRUNE", "KC_PASS_TEST", "WITH_A")
FORBIDDEN_PREFIXES = ("QUIET_", "HEARD_")
WARM_LINE = "cached US positions"      # step1_extract.py's last line: the day's US positions are on disk
GB = 1024 ** 3
MEM_PER_CLIP_GB = {"v4": 4.0, OLD: 8.0}      # a clip's peak, whole process tree, rounded up

# name: (type, flag dest, environment variable)
KEYS = {
    "clips": (str, "clips", "BLIND_CLIPS"),
    "suite": (str, "suite", "BLIND_SUITE"),
    "engine": (str, "engine", "BLIND_ENGINE"),
    "jobs": (int, "jobs", "BLIND_JOBS"),
    "threads": (int, "threads", "BLIND_THREADS"),
    "cores": (int, "cores", "BLIND_CORES"),
    "mem_gb": (float, "mem_gb", "BLIND_MEM_GB"),
    "share": (float, "share", "BLIND_SHARE"),
    "mem_per_clip_gb": (float, "mem_per_clip_gb", "BLIND_MEM_PER_CLIP_GB"),
    "reserve_cores": (int, "reserve_cores", "BLIND_RESERVE_CORES"),
    "reserve_mem_gb": (float, "reserve_mem_gb", "BLIND_RESERVE_MEM_GB"),
    "min_threads": (int, "min_threads", "BLIND_MIN_THREADS"),
    "data": (str, "data", "BLIND_DATA"),
    "tag": (str, "tag", "BLIND_TAG"),
    "allow_known_history": (bool, "allow_known_history", "BLIND_ALLOW_KNOWN_HISTORY"),
    "caffeinate": (bool, "caffeinate", "BLIND_CAFFEINATE"),
    "warmup": (bool, "warmup", "BLIND_WARMUP"),
    "wait_for_memory": (bool, "wait_for_memory", "BLIND_WAIT_FOR_MEMORY"),
}


def fail(msg, code=2):
    print(f"run_blind: {msg}", file=sys.stderr)
    sys.exit(code)


# ---------------------------------------------------------------------------------------------------- settings

def to_type(kind, value, where):
    """A setting's value as its type; booleans accept true/false, 1/0, yes/no, on/off."""
    if kind is bool:
        if isinstance(value, bool):
            return value
        s = str(value).strip().lower()
        if s in ("1", "true", "yes", "on"):
            return True
        if s in ("0", "false", "no", "off", ""):
            return False
        raise ValueError(f"{where}: {value!r} is not true or false")
    if kind is str and isinstance(value, list):        # clips = ["TS11", "TS12"] in a config file
        return ",".join(str(v) for v in value)
    try:
        out = kind(value)
    except (TypeError, ValueError):
        raise ValueError(f"{where}: {value!r} is not {kind.__name__}") from None
    if kind in (int, float) and out < 0:
        raise ValueError(f"{where}: {value!r} is negative")
    return out


def config_path(arg, env=None, home=None):
    """The config file used: --config, $BLIND_CONFIG, the repo's test-suite/blind.local.toml, the user's
    ~/.config/flyover/blind.toml; None when none exists (an explicit path that is missing is an error)."""
    env = os.environ if env is None else env
    for p in (arg, env.get("BLIND_CONFIG")):
        if p:
            p = Path(p).expanduser()
            if not p.is_file():
                raise FileNotFoundError(f"config file {p} does not exist")
            return p
    xdg = Path(env.get("XDG_CONFIG_HOME") or Path(home or Path.home()) / ".config")
    for p in (SUITE / "blind.local.toml", SUITE / "blind.local.json", xdg / "flyover" / "blind.toml",
              xdg / "flyover" / "blind.json"):
        if p.is_file():
            return p
    return None


def read_config(path):
    if path is None:
        return {}
    text = path.read_text()
    if path.suffix == ".json":
        cfg = json.loads(text)
    else:
        try:
            import tomllib
        except ImportError:                                 # Python 3.10
            raise SystemExit(f"run_blind: {path} is TOML, which needs Python 3.11+ (or use a .json file)") from None
        cfg = tomllib.loads(text)
    if not isinstance(cfg, dict):
        raise ValueError(f"{path}: must hold a table of settings")
    cfg = cfg.get("blind", cfg)                             # a [blind] table, or the settings at the top level
    unknown = sorted(set(cfg) - set(KEYS))
    if unknown:
        raise ValueError(f"{path}: unknown setting(s) {', '.join(unknown)}; known: {', '.join(KEYS)}")
    return cfg


def resolve(args, cfg, env=None, cfg_name="config"):
    """Each setting's value and where it came from: the command line, the environment, the config file, or None
    (left to the machine). STEP4_WORKERS counts as v3.3's threads when nothing else sets them."""
    env = os.environ if env is None else env
    out, src = {}, {}
    for key, (kind, dest, var) in KEYS.items():
        flag = getattr(args, dest, None)
        if flag not in (None, [], ""):
            out[key], src[key] = to_type(kind, ",".join(flag) if isinstance(flag, list) else flag, f"--{dest}"), "flag"
        elif env.get(var, "") != "":
            out[key], src[key] = to_type(kind, env[var], var), f"env {var}"
        elif key in cfg:
            out[key], src[key] = to_type(kind, cfg[key], f"{cfg_name}: {key}"), cfg_name
        elif key == "threads" and out["engine"] == OLD and env.get("STEP4_WORKERS", "") != "":
            out[key], src[key] = to_type(int, env["STEP4_WORKERS"], "STEP4_WORKERS"), "env STEP4_WORKERS"
        else:
            out[key], src[key] = None, None
    return out, src


def expand_clips(spec, known):
    """'TS11-TS20', 'TS11,TS14 TS16-TS18' (commas or spaces) or the name of a set, as clip ids in the suite's
    order. known: the suite's clips by id."""
    order = list(known)
    out = []
    for part in re.split(r"[,\s]+", spec.strip()):
        if not part:
            continue
        members = [c for c in order if known[c].get("set") == part.lower()]
        if members:
            out += [c for c in members if c not in out]
            continue
        lo, _, hi = part.upper().partition("-")
        hi = hi or lo
        for c in (lo, hi):
            if c not in known:
                raise ValueError(f"unknown clip {c} (the suite has {order[0]}..{order[-1]})")
        i, j = order.index(lo), order.index(hi)
        if j < i:
            raise ValueError(f"clip range {part} runs backwards")
        out += [c for c in order[i:j + 1] if c not in out]
    if not out:
        raise ValueError("no clips given")
    return out


# ----------------------------------------------------------------------------------------------------- machine

def _sysctl(name):
    try:
        return subprocess.run(["sysctl", "-n", name], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _read(path):
    try:
        return Path(path).read_text().strip()
    except OSError:
        return None


def detect_cores():
    """Logical cores this process may use (affinity, cgroup v2/v1 quota), and a note (macOS: P/E cores)."""
    n = os.cpu_count() or 1
    if hasattr(os, "sched_getaffinity"):
        n = len(os.sched_getaffinity(0)) or n
    quota = None
    cpu_max = _read("/sys/fs/cgroup/cpu.max")                  # cgroup v2: "max 100000" or "200000 100000"
    if cpu_max and not cpu_max.startswith("max"):
        q, p = cpu_max.split()[:2]
        quota = int(q) / int(p)
    else:
        q, p = _read("/sys/fs/cgroup/cpu/cpu.cfs_quota_us"), _read("/sys/fs/cgroup/cpu/cpu.cfs_period_us")
        if q and p and int(q) > 0:
            quota = int(q) / int(p)
    if quota:
        n = max(1, min(n, int(quota)))
    note = ""
    if sys.platform == "darwin":                               # Apple silicon: core kinds by their own names
        levels = []
        for i in range(4):
            count, name = _sysctl(f"hw.perflevel{i}.physicalcpu"), _sysctl(f"hw.perflevel{i}.name")
            if not count:
                break
            levels.append(f"{count} {name or f'level-{i}'}")
        note = " + ".join(levels) + " cores" if levels else ""
    return n, note


def detect_mem_gb():
    """Memory this batch may use, GB: Linux MemAvailable (and a cgroup limit); macOS and Windows the total."""
    if sys.platform.startswith("linux"):
        avail = None
        info = _read("/proc/meminfo") or ""
        m = re.search(r"^MemAvailable:\s+(\d+) kB", info, re.M) or re.search(r"^MemTotal:\s+(\d+) kB", info, re.M)
        if m:
            avail = int(m.group(1)) * 1024
        for lim_path, use_path in (("/sys/fs/cgroup/memory.max", "/sys/fs/cgroup/memory.current"),
                                   ("/sys/fs/cgroup/memory/memory.limit_in_bytes",
                                    "/sys/fs/cgroup/memory/memory.usage_in_bytes")):
            lim, used = _read(lim_path), _read(use_path)
            if lim and lim.isdigit() and int(lim) < 1 << 60:
                room = int(lim) - int(used or 0)
                avail = room if avail is None else min(avail, room)
                break
        if avail:
            return avail / GB, "available"
    if sys.platform == "darwin":
        total = _sysctl("hw.memsize")
        if total:
            return int(total) / GB, "total"
    if os.name == "nt":
        import ctypes

        class MemStatus(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        st = MemStatus()
        st.dwLength = ctypes.sizeof(MemStatus)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return st.ullAvailPhys / GB, "available"
    return 8.0, "unknown (8 GB assumed)"


def free_mem_gb():
    """Memory free for another clip now, GB: Linux MemAvailable (cgroup room counts), macOS vm_stat's free,
    inactive and speculative pages; None where it cannot be read (then no clip waits for memory)."""
    if sys.platform.startswith("linux"):
        gb, _ = detect_mem_gb()
        return gb
    if sys.platform == "darwin":
        try:
            out = subprocess.run(["vm_stat"], capture_output=True, text=True, check=True).stdout
        except (OSError, subprocess.CalledProcessError):
            return None
        page = re.search(r"page size of (\d+) bytes", out)
        pages = sum(int(m.group(1)) for k in ("free", "inactive", "speculative")
                    if (m := re.search(rf"^Pages {k}:\s+(\d+)", out, re.M)))
        return pages * int(page.group(1)) / GB if page else None
    return None


def group_rss_gb():
    """{process group: resident memory of all its processes, GB} from ps (macOS, Linux); {} where there is no ps.
    Each clip runs in its own process group (session), so this is a clip's whole tree: step 3's workers too."""
    if os.name == "nt":
        return {}
    try:
        out = subprocess.run(["ps", "-A", "-o", "pgid=,rss="], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return {}
    tot = {}
    for line in out.splitlines():
        f = line.split()
        if len(f) == 2 and f[0].isdigit() and f[1].isdigit():
            tot[int(f[0])] = tot.get(int(f[0]), 0) + int(f[1])
    return {g: kb / 1024 ** 2 for g, kb in tot.items()}


def size(n_clips, cores, mem_gb, mem_per_clip_gb=MEM_PER_CLIP_GB[OLD], reserve_cores=None, reserve_mem_gb=None,
         min_threads=2, jobs=None, threads=None):
    """(jobs, threads, notes): how many clips at once and cores per clip. Explicit jobs/threads win; the
    other is derived from them. Notes say what limited the choice and warn when an explicit value over-commits."""
    reserve_cores = (1 if cores > 4 else 0) if reserve_cores is None else reserve_cores
    reserve_mem_gb = max(2.0, 0.1 * mem_gb) if reserve_mem_gb is None else reserve_mem_gb
    usable = max(1, cores - reserve_cores)
    budget = max(0.0, mem_gb - reserve_mem_gb)
    by_mem = max(1, int(budget // mem_per_clip_gb)) if mem_per_clip_gb > 0 else n_clips
    by_cpu = max(1, usable // max(1, min_threads))
    notes = [f"{usable} usable cores ({cores} - {reserve_cores} reserved), {budget:.1f} GB budget "
             f"({mem_gb:.1f} - {reserve_mem_gb:.1f} reserved) at {mem_per_clip_gb:g} GB per clip"]
    if jobs:
        j = jobs
        if j > by_mem:
            notes.append(f"warning: {j} jobs may need {j * mem_per_clip_gb:g} GB, more than the {budget:.1f} GB "
                         "budget (lower --jobs or raise --mem-per-clip-gb only if you measured less)")
    elif threads:
        j = max(1, min(n_clips, by_mem, usable // threads))
    else:
        j = max(1, min(n_clips, by_mem, by_cpu))
        limits = [name for v, name in ((n_clips, "clips"), (by_mem, "memory"), (by_cpu, "cores")) if v == j]
        notes.append(f"{j} jobs, limited by {' and '.join(limits) or 'memory'}")
    j = min(j, n_clips) or 1
    t = threads or max(1, usable // j)
    if j * t > usable:
        notes.append(f"note: {j} jobs x {t} threads = {j * t} threads on {usable} usable cores")
    return j, t, notes


# -------------------------------------------------------------------------------------------------- pipeline

def pipeline_tag(engine):
    """'v33' for the engine whose code says "v3.3", 'v41' for "4.1": read as text (no imports)."""
    path, name = VERSIONS[engine]
    m = re.search(rf'^{name}\s*=\s*"v?([^"]+)"', _read(path) or "", re.M)
    return "v" + re.sub(r"[^A-Za-z0-9_-]", "", m.group(1)) if m else "blind"


def load_suite(folder):
    """The clips of a suite by id, as its clips.json lists them. blind_check.sh looks for answers in this repository
    only, so another folder is searched here."""
    if folder != SUITE and (keys := sorted(folder.rglob("*_key.json"))):
        raise ValueError(f"{keys[0]} is an answer key: a blind run must not be able to reach it")
    return {c["clip"]: c for c in json.loads((folder / "clips.json").read_text())["clips"]}


def check_env(env):
    bad = sorted(k for k in env if k in FORBIDDEN or k.startswith(FORBIDDEN_PREFIXES))
    if bad:
        fail(f"the environment sets {', '.join(bad)}: a blind run takes no start time, answer key or frozen "
             "setting from the environment; unset them")


def check_clip(clip, folder):
    p = folder / clip["file"]
    if not p.is_file():
        return f"{p} is missing (git lfs pull)"
    with open(p, "rb") as f:
        head = f.read(200)
        if head.startswith(b"version https://git-lfs"):
            return f"{p} is a Git LFS pointer, not audio: git lfs install && git lfs pull"
        h = hashlib.sha256(head)
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    if h.hexdigest() != clip["sha256"]:
        return f"{p}: SHA-256 {h.hexdigest()[:12]}... does not match clips.json ({clip['sha256'][:12]}...)"
    return None


def locate_cmd(uv, clip, folder, name, data, engine=DEFAULT_ENGINE, threads=None):
    audio = str(folder / clip["file"])
    base = [uv, "run", "--script", str(REPO / "locate")] if uv else [str(REPO / "locate")]
    how = ["--engine", OLD] if engine == OLD else [*(["--cores", str(threads)] if threads else []), "--no-hum"]
    return base + [audio, clip["date_utc"], "--name", name, "--data", str(data), *how]


def outcome(data, name):
    """What a finished run of flyby/ wrote, or None: no such run, or it was stopped while writing."""
    try:
        return json.loads((data / "results" / name / "outcome.json").read_text())
    except (OSError, ValueError):
        return None


def answer(data, name):
    """(lat, lon, start_utc, verdict, source) of a finished run. The verdict's best place is its answer, also when the
    verdict is that nothing is certain. For v3.3 it is step 5's first finalist; with no finalist, the primary search's
    best candidate; with no holdout.json, step 4's best (as the TS03/TS05 run records did). A v3.3 run that ended
    before step 5 (too few fly-overs, or past the run limit: limit.py's stopped.json) has a verdict and no location:
    what its finished steps left behind is partial work, not an answer."""
    if out := outcome(data, name):
        guess = out["guess"] or {}
        start = guess["start_utc"].replace(" ", "T") + "Z" if guess else None
        return guess.get("lat"), guess.get("lon"), start, f"{out['outcome']}: {out['reason']}", "best place"
    w = data / "us" / name
    if (w / "stopped.json").is_file():
        return None, None, None, json.loads((w / "stopped.json").read_text())["verdict"], None
    verdict = None
    log = data / f"{name}.holdout.log"
    if log.is_file():
        for line in log.read_text(errors="replace").splitlines():
            if line.startswith("VERDICT:"):
                verdict = line.split(":", 1)[1].strip()
    best, source = None, None
    try:
        h = json.loads((w / "holdout.json").read_text())
        verdict = h.get("verdict", verdict)
        cands = h.get("candidates") or []
        if h.get("finalists"):
            best, source = cands[h["finalists"][0]], "step 5 finalist"
        else:
            prim = [c for c in cands if c.get("search", 0) == 0]
            if prim:
                best, source = prim[0], "step 5 best candidate (no finalist)"
    except (OSError, ValueError, IndexError, KeyError):
        pass
    if best is None:
        try:
            ranked = json.loads((w / "ranked.json").read_text())
            if ranked:
                best, source = ranked[0], "step 4 best (no holdout.json)"
        except (OSError, ValueError):
            pass
    if best is None:
        return None, None, None, verdict, None
    t = best.get("rec_start_utc")
    start = (dt.datetime.fromtimestamp(round(t), dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
             if isinstance(t, (int, float)) else None)
    return best.get("lat"), best.get("lon"), start, verdict, source


# ----------------------------------------------------------------------------------------------------- runner

class Job:
    def __init__(self, cid, clip, name, cmd, log):
        self.cid, self.clip, self.name, self.cmd, self.log = cid, clip, name, cmd, log
        self.proc = self.t0 = self.t1 = self.code = self.rss_gb = None
        self.tree_gb = 0.0                                       # peak of the whole process group's memory
        self.stopped = False                                     # ended by Ctrl-C or SIGTERM, not by itself

    def start(self, env):
        self.fh = open(self.log, "ab")                           # noqa: SIM115 - closed in poll()
        self.fh.write(f"\n# run_blind {dt.datetime.now().isoformat(timespec='seconds')}: {' '.join(self.cmd)}\n"
                      .encode())
        self.fh.flush()
        kw = {"start_new_session": True} if os.name != "nt" else {}
        self.proc = subprocess.Popen(self.cmd, env=env, cwd=REPO, stdout=self.fh, stderr=subprocess.STDOUT, **kw)
        self.t0 = time.time()

    def poll(self):
        """True once finished; reaps with wait4 where there is one, for its largest process's peak memory."""
        if self.code is not None:
            return True
        if hasattr(os, "wait4"):
            pid, status, ru = os.wait4(self.proc.pid, os.WNOHANG)
            if pid == 0:
                return False
            self.code = os.waitstatus_to_exitcode(status)
            self.proc.returncode = self.code
            self.rss_gb = ru.ru_maxrss / (GB if sys.platform == "darwin" else 1024 ** 2)   # bytes / kB
        else:
            if self.proc.poll() is None:
                return False
            self.code = self.proc.returncode
        self.t1 = time.time()
        self.fh.close()
        return True

    def stop(self):
        if self.proc and self.code is None:
            with contextlib.suppress(ProcessLookupError, PermissionError):
                if os.name == "nt":
                    self.proc.terminate()
                else:
                    os.killpg(self.proc.pid, signal.SIGTERM)

    def kill(self):
        if self.proc and self.code is None and os.name != "nt":
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.proc.pid, signal.SIGKILL)


def warm(job, data):
    """Are the flights of the job's day on disk? flyby/ makes the day's folder last; v3.3's step 1 logs it."""
    log = data / f"{job.name}.extract.log"
    return ((data / "flyby" / job.clip["date_utc"]).is_dir()
            or (log.is_file() and WARM_LINE in log.read_text(errors="replace")))


def fmt_s(s):
    s = int(round(s or 0))
    return f"{s // 3600}h{s // 60 % 60:02d}m{s % 60:02d}s" if s >= 3600 else f"{s // 60}m{s % 60:02d}s"


def read_jobs_file(path, default):
    """The number of clips at once written in the jobs file, else default."""
    try:
        n = int((path.read_text() if path else "").strip())
    except (OSError, ValueError):
        return default
    return n if n > 0 else default


def run_batch(jobs_list, n_jobs, env, data, warmup=True, poll_s=5.0, on_done=None, jobs_file=None,
              mem_per_clip_gb=None, max_warmup_failures=2):
    """Run every job, at most n_jobs at once (or the number in jobs_file, read on every poll). With warmup, one job
    runs alone until the day's flights are on disk; if it ends first, the next one tries, and after
    max_warmup_failures such ends in a row the batch stops. With mem_per_clip_gb, a job starts only when that much
    memory is free (or nothing runs). Ctrl-C or SIGTERM stops every running job's whole process group.
    Returns (finished or stopped jobs, jobs never started)."""
    pending, running, done = list(jobs_list), [], []
    is_warm = not warmup
    warm_fails, waiting_said, limit_now = 0, False, n_jobs

    def on_term(*_):
        raise KeyboardInterrupt

    def sample():
        rss = group_rss_gb()
        for j in running:
            j.tree_gb = max(j.tree_gb, rss.get(j.proc.pid, 0.0))

    old = signal.signal(signal.SIGTERM, on_term) if os.name != "nt" else None
    try:
        while pending or running:
            if not is_warm and running and warm(running[0], data):
                is_warm = True
                print("run_blind: the day's flights are on disk; starting the rest", flush=True)
            limit = read_jobs_file(jobs_file, n_jobs)
            if limit != limit_now:
                print(f"run_blind: {limit} clip(s) at once from now on ({jobs_file})", flush=True)
                limit_now = limit
            room = limit if is_warm else 1
            while pending and len(running) < room:
                free = free_mem_gb() if mem_per_clip_gb and running else None
                if free is not None and free < mem_per_clip_gb:
                    if not waiting_said:
                        print(f"run_blind: waiting for memory: {free:.1f} GB free, {mem_per_clip_gb:g} GB per clip "
                              f"({len(running)} running)", flush=True)
                        waiting_said = True
                    break
                waiting_said = False
                j = pending.pop(0)
                j.start(env)
                running.append(j)
                print(f"run_blind: {j.cid} started ({j.name}; log {j.log})", flush=True)
            time.sleep(poll_s)
            sample()
            for j in [j for j in running if j.poll()]:
                running.remove(j)
                done.append(j)
                if not is_warm:
                    if warm(j, data):
                        is_warm = True
                    else:                              # exit 0: it needed no flights, because no plane was heard
                        warm_fails = warm_fails + 1 if j.code else 0
                if on_done:
                    on_done(j)
            if not is_warm and not running and warm_fails >= max_warmup_failures and pending:
                print(f"run_blind: {warm_fails} clips in a row ended before the day's flights were on disk: "
                      "something they share is broken (see their logs: tools, network, disk); stopping, "
                      f"{len(pending)} clip(s) not started", flush=True)
                break
    except KeyboardInterrupt:
        for j in running:
            j.stopped = True
            j.stop()
        deadline = time.time() + 15
        while time.time() < deadline and not all(j.poll() for j in running):
            time.sleep(0.5)
        for j in running:
            j.kill()
            j.poll()
        done += running
        print("\nrun_blind: stopped; run the same command again to resume (finished steps are kept)", flush=True)
    finally:
        if old is not None:
            signal.signal(signal.SIGTERM, old)
    return done, pending


def finished(jobs_list, data, batch, commit):
    """The jobs that a batch of this commit finished before it was stopped. The outcomes of all others are deleted: if
    their run fails now, an answer of another commit must not pass for this one's."""
    resumed = json.loads(_read(batch / "plan.json") or "{}").get("commit") == commit
    done = []
    for j in jobs_list:
        out = outcome(data, j.name) if resumed else None
        if out:
            j.code, j.t0, j.t1 = 0, 0, round(sum(out["seconds"].values()))
            done.append(j)
        else:
            (data / "results" / j.name / "outcome.json").unlink(missing_ok=True)
    return done


def by_date(jobs_list):
    """The jobs in one list per date, the dates in the order they first come up."""
    days = {}
    for j in jobs_list:
        days.setdefault(j.clip["date_utc"], []).append(j)
    return list(days.values())


# ------------------------------------------------------------------------------------------------------- main

def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", nargs="*", help=f"clips or ranges (default {DEFAULT_CLIPS}; of another suite, all)")
    ap.add_argument("--suite", help="a folder with its own clips.json and clips (default: test-suite)")
    ap.add_argument("--engine", help=f"{' or '.join(VERSIONS)} (default {DEFAULT_ENGINE})")
    ap.add_argument("--config", help="config file (TOML or JSON); default: see SETTINGS above")
    ap.add_argument("--jobs", type=int, help="clips at once")
    ap.add_argument("--threads", type=int, help="cores per clip")
    ap.add_argument("--cores", type=int, help="cores to plan with, instead of the machine's")
    ap.add_argument("--mem-gb", type=float, help="memory to plan with, GB, instead of the machine's")
    ap.add_argument("--share", type=float, help="fraction of the detected cores and memory to plan with (0-1]")
    ap.add_argument("--mem-per-clip-gb", type=float,
                    help="peak memory of one clip's run, GB (default "
                         + ", ".join(f"{gb:g} with {e}" for e, gb in MEM_PER_CLIP_GB.items()) + ")")
    ap.add_argument("--reserve-cores", type=int, help="cores left free for the rest of the machine")
    ap.add_argument("--reserve-mem-gb", type=float, help="memory left free for the rest of the machine, GB")
    ap.add_argument("--min-threads", type=int, help="fewest cores per clip when sizing jobs (default 2)")
    ap.add_argument("--data", help="data folder (default $WALK_DATA, $FLYOVER_DATA, ~/flyover-data)")
    ap.add_argument("--tag", help="run names are CLIP_TAG (default: the engine's version, e.g. v41)")
    ap.add_argument("--allow-known-history", action="store_const", const=True, default=None,
                    help="pass --allow-known-history to blind_check.sh (record it in each RUN.md)")
    ap.add_argument("--no-caffeinate", dest="caffeinate", action="store_const", const=False, default=None,
                    help="macOS: do not keep the machine awake")
    ap.add_argument("--no-warmup", dest="warmup", action="store_const", const=False, default=None,
                    help="start all jobs at once (only when the day's flights are already on disk)")
    ap.add_argument("--no-memory-wait", dest="wait_for_memory", action="store_const", const=False, default=None,
                    help="start clips without checking that the free memory holds one more")
    ap.add_argument("--dry-run", action="store_true", help="print the machine, the plan and the commands; run nothing")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    try:
        cfg_file = config_path(args.config)
        cfg = read_config(cfg_file)
        s, src = resolve(args, cfg, cfg_name=str(cfg_file) if cfg_file else "config")
        folder = Path(s["suite"]).expanduser().resolve() if s["suite"] else SUITE
        suite = load_suite(folder)
        if s["clips"] is None:
            s["clips"], src["clips"] = DEFAULT_CLIPS if folder == SUITE else ",".join(suite), "default"
        cids = expand_clips(s["clips"], suite)
    except (OSError, ValueError) as e:
        fail(str(e))
    engine = s["engine"] or DEFAULT_ENGINE
    if engine not in VERSIONS:
        fail(f"--engine must be {' or '.join(VERSIONS)}, not {engine!r}")
    check_env(os.environ)

    cores, core_note = detect_cores()
    mem, mem_note = detect_mem_gb()
    share = 1.0 if s["share"] is None else s["share"]
    if not 0 < share <= 1:
        fail(f"share must be above 0 and at most 1, not {share:g}")
    cores_used = s["cores"] or max(1, int(cores * share))       # --cores / --mem-gb are taken as given
    mem_used = s["mem_gb"] if s["mem_gb"] is not None else mem * share
    n_jobs, n_threads, notes = size(len(cids), cores_used, mem_used,
                                    mem_per_clip_gb=s["mem_per_clip_gb"] or MEM_PER_CLIP_GB[engine],
                                    reserve_cores=s["reserve_cores"], reserve_mem_gb=s["reserve_mem_gb"],
                                    min_threads=s["min_threads"] or 2, jobs=s["jobs"], threads=s["threads"])
    data = Path(s["data"] or os.environ.get("WALK_DATA") or os.environ.get("FLYOVER_DATA")
                or Path.home() / "flyover-data").expanduser().resolve()
    tag = s["tag"] or pipeline_tag(engine)
    if not re.fullmatch(r"[A-Za-z0-9_-]+", tag):
        fail(f"--tag may hold only letters, digits, - and _, not {tag!r}")
    batch = data / (f"blind_{tag}" + ("" if folder == SUITE else "_" + re.sub(r"[^A-Za-z0-9_-]+", "-", folder.name)))
    uv = shutil.which("uv")
    allow = bool(s["allow_known_history"])
    caffeinate = s["caffeinate"] is not False and sys.platform == "darwin" and shutil.which("caffeinate")
    warmup = s["warmup"] is not False
    mem_per_clip = s["mem_per_clip_gb"] or MEM_PER_CLIP_GB[engine]
    mem_wait = s["wait_for_memory"] is not False

    machine = {"host": platform.node(), "system": f"{platform.system()} {platform.release()}",
               "machine": platform.machine(), "python": platform.python_version(),
               "cores_detected": cores, "cores_note": core_note, "mem_gb_detected": round(mem, 1),
               "mem_note": mem_note}
    plan = {"suite": str(folder), "clips": cids, "engine": engine, "jobs": n_jobs, "threads_per_clip": n_threads,
            "data": str(data), "tag": tag, "allow_known_history": allow, "warmup": warmup,
            "caffeinate": bool(caffeinate), "wait_for_memory": mem_wait, "mem_per_clip_gb": mem_per_clip,
            "jobs_file": str(batch / "jobs"),
            "settings": {k: v for k, v in s.items() if v is not None}, "sources": {k: v for k, v in src.items() if v},
            "config_file": str(cfg_file) if cfg_file else None, "notes": notes, "machine": machine}
    print(f"run_blind: {machine['host']}: {cores} cores" + (f" ({core_note})" if core_note else "")
          + f", {mem:.1f} GB {mem_note}; Python {machine['python']}")
    print(f"run_blind: config file: {cfg_file or 'none'}")
    for k in KEYS:
        if src.get(k):
            print(f"  {k} = {s[k]!r}  ({src[k]})")
    for n in notes:
        print(f"  {n}")
    print(f"run_blind: {len(cids)} clip(s) {', '.join(cids)}; engine {engine}, {n_jobs} at once, {n_threads} cores "
          f"each; data {data}; names CLIP_{tag}")
    jobs_list = [Job(c, suite[c], f"{c}_{tag}",
                     locate_cmd(uv, suite[c], folder, f"{c}_{tag}", data, engine, n_threads),
                     batch / f"{c}.locate.log") for c in cids]
    if args.dry_run:
        for j in jobs_list:
            print("  " + " ".join(j.cmd))
        return 0

    missing = [hint for tool, hint in (
        ("uv", "uv (https://docs.astral.sh/uv/getting-started/installation/): ./locate runs as a uv script"),
        ("aria2c", "aria2c: every download of ./locate goes through it (brew install aria2, apt install aria2, "
                   "winget install aria2.aria2; without admin rights: micromamba create -p ~/.local/share/aria2 "
                   "-c conda-forge aria2, then put its bin/ on PATH)"),
        ("bash", "bash: blind_check.sh and v3.3 are bash scripts (on Windows: Git Bash)"))
        if not shutil.which(tool)]
    if missing:
        fail("missing on PATH, nothing was run:\n  " + "\n  ".join(missing), 1)
    batch.mkdir(parents=True, exist_ok=True)
    guard = subprocess.run(["bash", str(TOOLS / "blind_check.sh")] + (["--allow-known-history"] if allow else []),
                           cwd=REPO, capture_output=True, text=True)
    (batch / "guard.txt").write_text(guard.stdout + guard.stderr)
    print("run_blind: blind_check.sh" + (" --allow-known-history" if allow else "") + ": "
          + (guard.stdout.strip().splitlines() or ["(no output)"])[-1])
    if guard.returncode != 0:
        print(guard.stdout + guard.stderr, file=sys.stderr)
        fail("the guard failed: nothing was run" + ("" if allow else " (on a clone of main, the legacy TS01-TS10 "
             "history needs --allow-known-history; see test-suite/README.md)"), 1)
    bad = [m for m in (check_clip(suite[c], folder) for c in cids) if m]
    if bad:
        fail("; ".join(bad), 1)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=REPO, capture_output=True, text=True).stdout.strip()
    done = finished(jobs_list, data, batch, head)
    if done:
        print(f"run_blind: {len(done)} clip(s) already have an answer from this commit: "
              f"{', '.join(j.cid for j in done)}")
    plan.update(commit=head, guard=guard.stdout.strip().splitlines()[-1:] or None,
                started=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
    (batch / "plan.json").write_text(json.dumps(plan, indent=1))
    (batch / "jobs").write_text(f"{n_jobs}\n")

    env = dict(os.environ)
    env.update(FROZEN="1", STEP4_WORKERS=str(n_threads), PYTHONUNBUFFERED="1")
    awake = subprocess.Popen(["caffeinate", "-dims", "-w", str(os.getpid())]) if caffeinate else None

    def on_done(j):
        verdict = answer(data, j.name)[3]
        print(f"run_blind: {j.cid} finished in {fmt_s(j.t1 - j.t0)}, exit {j.code}"
              + (f", peak {j.tree_gb:.1f} GB" if j.tree_gb else "") + f": {verdict or 'no verdict'}", flush=True)

    t0 = time.time()
    not_started, stopped = [], False
    for day in by_date([j for j in jobs_list if j not in done]):
        if stopped:
            not_started += day
            continue
        ran, left = run_batch(day, n_jobs, env, data, warmup=warmup, on_done=on_done, jobs_file=batch / "jobs",
                              mem_per_clip_gb=mem_per_clip if mem_wait else None)
        done += ran
        not_started += left
        stopped = bool(left) or any(j.stopped for j in ran)          # by hand, or broken for every clip
    if awake:
        awake.terminate()

    rows, results = [], []
    for j in sorted(done, key=lambda j: cids.index(j.cid)):
        lat, lon, start, verdict, source = answer(data, j.name)
        rows.append({"clip": j.cid, "name": j.name, "exit": j.code, "wall_s": round((j.t1 or time.time()) - j.t0),
                     "peak_tree_gb": round(j.tree_gb, 2) if j.tree_gb else None,
                     "peak_process_gb": round(j.rss_gb, 2) if j.rss_gb else None, "verdict": verdict, "lat": lat,
                     "lon": lon, "start_utc": start, "answer_from": source, "log": str(j.log)})
        results.append({"clip": j.cid, "lat": lat, "lon": lon, "start_utc": start, "verdict": verdict})
    summary = {**plan, "finished": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "wall_s": round(time.time() - t0), "runs": rows, "not_started": [j.cid for j in not_started]}
    (batch / "summary.json").write_text(json.dumps(summary, indent=1))
    (batch / "results.json").write_text(json.dumps(results, indent=1))
    print(f"\n{'clip':<6} {'exit':>4} {'wall':>9} {'peak GB':>7}  verdict")
    for r in rows:
        peak = f"{r['peak_tree_gb']:.1f}" if r["peak_tree_gb"] else "-"
        print(f"{r['clip']:<6} {r['exit']!s:>4} {fmt_s(r['wall_s']):>9} {peak:>7}  {r['verdict'] or '-'}")
    for j in not_started:
        print(f"{j.cid:<6} {'-':>4} {'-':>9} {'-':>7}  not started")
    print(f"\nrun_blind: {len(rows)} clip(s) in {fmt_s(summary['wall_s'])}; {batch / 'summary.json'}, "
          f"{batch / 'results.json'} (for the grader; not graded here)")
    return 0 if all(r["exit"] == 0 for r in rows) and len(rows) == len(cids) else 1


if __name__ == "__main__":
    sys.exit(main())
