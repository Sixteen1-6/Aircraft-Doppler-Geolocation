"""A stand-in interpreter for run.sh (its PYTHON) on kt_world's synthetic recording (v3.2 dev/v32-g): mode K's own
steps run for real, each a fresh interpreter (tests/kt_e2e.py: the cache and a flat terrain stood in), and every
other call is a stand-in, so run.sh's mode K and its decoy runs (KC_DECOY_JOBS) can be compared file by file.
    PYTHON=<a shim that runs: python tests/kt_runsh.py "$@"> KT_ROOT=<kt_world root> run.sh syn AUDIO 2024-01-01
  kt_seed.py, kt_score.py, kt_evidence.py      kt_e2e.py KT_ROOT seed / score / evidence (KC_DECOY from run.sh)
  kt_verdict.py [--decoys]                     kt_e2e.py KT_ROOT verdict / decoys
  modes.py ...                                 modes.py itself (plan, passtest)
  -c ...                                       prints "E1" (run.sh's search label line)
  anything else (mode A's steps, kt_measure, the reports)   nothing, exit 0
KT_RUNSH_LOG (optional): one JSON line per call: the script, KC_DECOY, start and end (s since the epoch), the peak
resident memory of the call's process tree as getrusage(RUSAGE_CHILDREN) reports it (the largest single process,
in MB: forked heard-test workers share the parent's pages) and the exit status. KT_STRACE_DIR (optional, Linux):
each real step runs under strace -f, its file calls in KT_STRACE_DIR/<decoy or given>.<script>.txt (the collision
audit of handoff/harness/dev_v32-g_parallel_decoys.sh)."""
import json
import os
import resource
import subprocess
import sys
import time
from pathlib import Path

US = Path(__file__).resolve().parents[1]
E2E = {"kt_seed.py": "seed", "kt_score.py": "score", "kt_evidence.py": "evidence"}


def main(argv):
    args = argv[1:] if argv[:1] == ["-u"] else list(argv)
    script = args[0] if args else ""
    if script == "-c":
        print("E1")
        return 0
    if script == "modes.py":
        cmd = [sys.executable, "modes.py", *args[1:]]
    elif script in E2E or script == "kt_verdict.py":
        step = E2E.get(script) or ("decoys" if "--decoys" in args else "verdict")
        cmd = [sys.executable, str(US / "tests" / "kt_e2e.py"), os.environ["KT_ROOT"], step]
    else:
        return 0
    trace = os.environ.get("KT_STRACE_DIR")
    if trace and script != "modes.py":
        who = f"D{int(os.environ['KC_DECOY']):02d}" if os.environ.get("KC_DECOY") else "given"
        out = Path(trace) / f"{who}.{script}{'.decoys' if '--decoys' in args else ''}.txt"
        cmd = ["strace", "-f", "-qq", "-e", "trace=%file", "-o", str(out), *cmd]
    t0 = time.time()
    rc = subprocess.run(cmd).returncode
    log = os.environ.get("KT_RUNSH_LOG")
    if log:
        rss = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss / (1024 if sys.platform != "darwin" else 2 ** 20)
        with open(log, "a") as f:
            f.write(json.dumps({"script": script, "args": args[1:], "decoy": os.environ.get("KC_DECOY", ""),
                                "start": t0, "end": time.time(), "maxrss_mb": round(rss, 1), "rc": rc}) + "\n")
    return rc


TIMING = ("seconds",)                             # the only fields that differ between two runs of the same steps


def _drop_timing(x):
    if isinstance(x, dict):
        return {k: _drop_timing(v) for k, v in x.items() if k not in TIMING}
    if isinstance(x, list):
        return [_drop_timing(v) for v in x]
    return x


def folder_digest(folder, *roots):
    """{path relative to folder: content} for every .json and .npz under folder (a K folder): JSON parsed, the root
    folders' paths (roots: the world it was made in, and the one it was copied from) written as ROOT and the TIMING
    fields dropped; NPZ as {array name: (dtype, shape, bytes)}; VERSION by its version word.
    Two folders made by the same steps compare equal (==) whatever order and concurrency made them."""
    import numpy as np
    folder, out = Path(folder), {}

    def plain(text):
        for r in roots:
            text = text.replace(str(r), "ROOT")
        return text

    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.suffix == ".json":
            out[rel] = _drop_timing(json.loads(plain(p.read_text())))
        elif p.suffix == ".npz":
            with np.load(p, allow_pickle=False) as z:
                out[rel] = {k: (str(z[k].dtype), z[k].shape, z[k].tobytes()) for k in sorted(z.files)}
        elif p.is_file():                        # VERSION: its version, not the commit hash (common.check_version)
            out[rel] = p.read_text().split()[:1] if p.name == "VERSION" else p.stat().st_size
    return out


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
