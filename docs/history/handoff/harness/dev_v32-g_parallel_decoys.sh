#!/bin/bash
# dev/v32-g: mode K's decoy runs in parallel (KC_DECOY_JOBS) against BASE (ada57a2: dev/v32-g before the change).
#   1. one kt_world (three planes, one fixed salt), run.sh's whole mode K through tests/kt_runsh.py (the K steps for
#      real, mode A's steps and the reports stood in): at this checkout with KC_DECOY_JOBS=1 and =4, and at BASE;
#      every K folder identical file by file (kt_runsh.folder_digest: timing fields and the root path aside), the
#      VERDICT lines too; per step the peak memory and time (KT_RUNSH_LOG);
#   2. BASE's folder cut after decoy 13 (D14 seeded only, no verdict), finished here with KC_DECOY_JOBS=4: identical
#      to BASE's whole run (a folder ada57a2 started, finished by this code), and the other way round;
#   3. the collision audit: every file call of every step of a KC_DECOY_JOBS=4 run (strace -f), the paths written
#      per caller, and any path two callers (a decoy, another decoy, the given run) wrote;
#   4. run.sh at BASE and here with a stand-in interpreter (no work): mode A without INPUTS, plain and FROZEN=1, and
#      mode K with KC_DECOY_JOBS unset and 1: identical calls and stdout (the clock lines blanked).
#   SCRATCH=/scratch REPO=/path/to/checkout BASE=ada57a2 dev_v32-g_parallel_decoys.sh   (about 6 min on 4 cores)
set -eu
S=${SCRATCH:?set SCRATCH to a scratch folder outside the repo}/g_par
R=${REPO:?set REPO to the checkout}; BASE=${BASE:-ada57a2}
rm -rf "$S" && mkdir -p "$S/base"
git -C "$R" archive "$BASE" -- walkthrough/oyster_bay/us ':!walkthrough/oyster_bay/us/recordings' \
    walkthrough/oyster_bay/us/recordings/oyster_bay audio-flyover-geolocation flyover-locate | tar -x -C "$S/base"
HEAD_US=$R/walkthrough/oyster_bay/us; BASE_US=$S/base/walkthrough/oyster_bay/us
cp "$HEAD_US/tests/kt_runsh.py" "$BASE_US/tests/"      # the same stand-in interpreter at BASE (steps unchanged)
(cd "$HEAD_US" && python3 - "$S/w0" <<'PY'
import sys; sys.path[:0] = ["tests", "."]
import conftest  # noqa
import common  # noqa
import kt_world
kt_world.build(sys.argv[1], n_traffic=12, config=True, third=True)
PY
)
mkdir -p "$S/w0/walk" && echo 00112233445566778899aabbccddeeff > "$S/w0/walk/.kc_salt"
for side in head base; do
    US=$HEAD_US; [ $side = base ] && US=$BASE_US
    printf '#!/bin/bash\nexec python3 %s/tests/kt_runsh.py "$@"\n' "$US" > "$S/shim_$side" && chmod +x "$S/shim_$side"
done
krun() {   # krun SIDE ROOT JOBS [STRACE_DIR]: run.sh's mode K on the world at ROOT
    local US=$HEAD_US; [ "$1" = base ] && US=$BASE_US
    env -u KC_PASS_TEST -u KC_DECOY -u INPUTS_MODE -u ANSWER_KEY -u RECORDING -u QUIET_WORKERS KC_DECOY_JOBS=$3 \
        KT_ROOT="$2" KT_RUNSH_LOG="$2.calls" ${4:+KT_STRACE_DIR=$4} PYTHON="$S/shim_$1" WALK_DATA="$2/walk" \
        REC_ROOT="$2/recs" INPUTS="$2/inputs.json" bash "$US/run.sh" syn audio.flac 2024-01-01 > "$2.out" 2>&1
}
for x in h1 h4 b1; do cp -a "$S/w0" "$S/$x"; done
t0=$(date +%s); krun head "$S/h1" 1; t1=$(date +%s); krun head "$S/h4" 4; t2=$(date +%s); krun base "$S/b1" 1
echo "run.sh mode K on kt_world: KC_DECOY_JOBS=1 $((t1 - t0)) s, KC_DECOY_JOBS=4 $((t2 - t1)) s (whole run)"
cp -a "$S/b1" "$S/cut"                                 # 2: BASE's folder as if stopped after decoy 13
K=$(ls -d "$S/cut/walk/us/syn"/K-*)
rm -rf "$K/result_k.json" "$K/report" "$K"/D1[5-9] "$K"/D2[0-9]
rm -f "$K/D14/ranked_k.json" "$K/D14/tracks_k.npz" "$K/D14/evidence_k.json" "$K/D14/tracks_evidence.npz" "$S/cut.calls"
krun head "$S/cut" 4
cp -a "$S/h4" "$S/cutb"                                # 2b: the other way: this code's J = 4 folder, cut the same way,
K=$(ls -d "$S/cutb/walk/us/syn"/K-*)                   # finished by BASE (one at a time)
rm -rf "$K/result_k.json" "$K/report" "$K"/D1[5-9] "$K"/D2[0-9]
rm -f "$K/D14/ranked_k.json" "$K/D14/tracks_k.npz" "$K/D14/evidence_k.json" "$K/D14/tracks_evidence.npz" "$S/cutb.calls"
krun base "$S/cutb" 1
if command -v strace > /dev/null; then cp -a "$S/w0" "$S/st"; mkdir "$S/strace"; krun head "$S/st" 4 "$S/strace"; fi
(cd "$HEAD_US" && python3 - "$S" "$HEAD_US" <<'PY'
import collections, json, re, sys
from pathlib import Path
sys.path[:0] = ["tests"]
import kt_runsh
s, us = Path(sys.argv[1]), sys.argv[2]
def dig(x):
    k = next((s / x / "walk/us/syn").glob("K-*"))
    return kt_runsh.folder_digest(k, s / x, s / "b1", s / "h4")   # cut/, cutb/: copies of b1/, h4/
def verdict(x):
    return [ln for ln in (s / f"{x}.out").read_text().splitlines() if ln.startswith(("VERDICT", "  "))]
ref = dig("h1")
print(f"K folder: {len(ref)} files, {len(list((s / 'h1/walk/us/syn').glob('K-*/D*/evidence_k.json')))} decoy runs")
for x, what in (("h4", "KC_DECOY_JOBS=4"), ("b1", f"BASE, one at a time"), ("cut", "BASE's cut folder finished "
                                                                                    "here with KC_DECOY_JOBS=4"),
                ("cutb", "this code's KC_DECOY_JOBS=4 folder, cut, finished by BASE")):
    d = dig(x)
    diff = sorted(set(d) ^ set(ref)) + [p for p in ref if p in d and d[p] != ref[p]]
    print(f"{what}: K folder {'IDENTICAL' if not diff else 'DIFFERENT ' + str(diff[:5])} to KC_DECOY_JOBS=1's; "
          f"VERDICT lines {'identical' if verdict(x) == verdict('h1') else 'DIFFERENT'}")
cut = sorted((c["decoy"], c["script"]) for c in map(json.loads, open(s / "cut.calls")) if c["decoy"])
print(f"cut folder: {len(cut)} decoy steps run (D14 from kscore, D15-D26 whole: {2 + 12 * 3})")
print(verdict("h1")[0])
for x in ("h1", "h4"):
    calls = [json.loads(ln) for ln in open(s / f"{x}.calls")]
    dc = [c for c in calls if c["decoy"]]
    ev = sorted([(c["start"], 1) for c in dc] + [(c["end"], -1) for c in dc])
    run = top = 0
    for _t, d in ev:
        run += d; top = max(top, run)
    print(f"{x}: decoy phase {max(c['end'] for c in dc) - min(c['start'] for c in dc):.1f} s, at most {top} at once; "
          + "; ".join(f"{sc} peak {max(c['maxrss_mb'] for c in dc if c['script'] == sc):.0f} MB, mean "
                      f"{sum(c['end'] - c['start'] for c in dc if c['script'] == sc) / 26:.1f} s"
                      for sc in ("kt_seed.py", "kt_score.py", "kt_evidence.py")))
st = s / "strace"
if st.is_dir():                                  # 3: the paths each caller wrote
    W = collections.defaultdict(set)
    pat = re.compile(r'^\d+\s+(\w+)\((.*)\)\s+=\s+(-?\d+)')
    for f in sorted(st.glob("*.txt")):
        who = f.name.split(".")[0]
        for ln in f.read_text(errors="replace").splitlines():
            m = pat.match(ln)
            if not m or int(m.group(3)) < 0:
                continue
            call, args = m.group(1), m.group(2)
            strs = re.findall(r'"((?:[^"\\]|\\.)*)"', args)
            if call in ("openat", "open"):
                if not re.search(r"O_WRONLY|O_RDWR|O_CREAT", args) or "O_TMPFILE" in args:
                    continue
                paths = strs[:1]
            elif call.startswith("rename"):
                paths = strs[1:2]
            elif call.startswith(("creat", "mkdir", "unlink", "rmdir", "symlink", "link")):
                paths = strs[-1:]
            else:
                continue
            for p in paths:
                W[p if p.startswith("/") else f"{us}/{p}"].add(who)
    def norm(p):
        p = p.replace(str(s / "st"), "ROOT").replace(us, "US")
        return re.sub(r"/dev/shm/sem\..*", "/dev/shm/sem.<random>", re.sub(r"D\d\d", "D<kk>", p))
    g = collections.defaultdict(set)
    for p, who in W.items():
        g[norm(p)] |= {"given" if w == "given" else "decoy" for w in who}
    print("paths written (D<kk>: by decoy k only):")
    for p in sorted(g):
        print(f"  {p}  [{', '.join(sorted(g[p]))}]")
    both = [p for p, who in W.items() if len(who) > 1 and p != "/dev/null"]
    print("paths written by two callers:", both or "none")
PY
)
cd "$S" && printf '#!/bin/bash\necho "$PWD | $* | ${KC_DECOY:-}" >> "$FAKE_LOG"\n[ "$1" = kt_verdict.py ] && echo "DECOYS 3"\n[ "$1" = modes.py ] && [ "$2" = plan ] && echo "RUN K K-abc 1"\nexit 0\n' > fakepy
chmod +x fakepy && echo "{}" > fake_in.json
for side in head base; do                            # 4
  US=$HEAD_US; [ $side = base ] && US=$BASE_US
  for v in A A1 K K1; do
    rm -rf "walk_$side" && mkdir -p "walk_$side"
    case $v in A) e="FROZEN=" ;; A1) e="FROZEN=1" ;; K) e="INPUTS=$S/fake_in.json" ;; K1) e="INPUTS=$S/fake_in.json KC_DECOY_JOBS=1" ;; esac
    env -u INPUTS -u KC_PASS_TEST -u KC_DECOY_JOBS -u ANSWER_KEY -u REC_ROOT -u RECORDING WALK_DATA="$S/walk_$side" \
        PYTHON="$S/fakepy" FAKE_LOG="$S/$side$v.log" $e bash "$US/run.sh" R audio.flac 2024-04-06 > "$S/$side$v.out" 2>&1 || true
    sed -i "s#$US#US#g; s#walk_$side#walk#g; s#$S/base#REPO#g; s#$R#REPO#g" "$S/$side$v.log" "$S/$side$v.out"
    sed -i -E 's/[0-9]{2}:[0-9]{2}:[0-9]{2}/hh:mm:ss/g' "$S/$side$v.out"
  done
done
for v in A A1 K K1; do cmp -s "head$v.log" "base$v.log" && cmp -s "head$v.out" "base$v.out" && echo "run.sh $v: calls and stdout IDENTICAL to BASE" || echo "run.sh $v: DIFFERENT"; done
cmp -s headK.log headK1.log && cmp -s headK.out headK1.out && echo "run.sh K: KC_DECOY_JOBS unset and 1 IDENTICAL"
