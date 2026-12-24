"""Tests of the visitors' side: python -m pytest visitors/tests (needs node for the page's half of the locks)."""
import array
import base64
import http.client
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import wave
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import example  # noqa: E402
import gate  # noqa: E402
import job  # noqa: E402
import new_key  # noqa: E402
import places  # noqa: E402
import publish  # noqa: E402
import serve  # noqa: E402

REPLY = base64.urlsafe_b64encode(bytes(range(32))).decode().rstrip("=")
REQUEST = dict(date="2026-09-08", start="2026-09-08T19:17:30Z", tol=15, reply=REPLY)
LONG = 2000 * job.SHORTEST // job.BLOCK * job.BLOCK      # samples: about the shortest recording there is


@pytest.fixture(scope="module")
def pem():
    return new_key.make()


def node(what, **q):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    r = subprocess.run(["node", HERE / "lock.mjs", what], input=json.dumps(q), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def locked(pem, samples=LONG, **change):
    made = node("lock", request={**REQUEST, **change}, samples=samples, key=new_key.public_half(pem))
    return base64.b64decode(made["zip"])


# ---------------------------------------------------------------- the locks

def test_what_the_page_locks_the_job_unlocks(pem, tmp_path):
    made = node("lock", request=REQUEST, samples=LONG, key=new_key.public_half(pem))
    for form in ("locked", "zip"):
        request, sound = job.unlock(base64.b64decode(made[form]), pem)
        assert request == REQUEST and len(sound) == 2 * LONG
    assert zipfile.ZipFile(io.BytesIO(base64.b64decode(made["zip"]))).testzip() is None
    assert job.open_blob(base64.b64decode(made["zip"]), tmp_path / "r", pem) == made["name"] == job.name_of(REPLY)
    with wave.open(str(tmp_path / "r" / "recording.wav")) as w:
        assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (2000, 1, LONG)
        got = array.array("h", w.readframes(1000))
    assert max(abs(x - ((i * 7919) % 65536 - 32768)) for i, x in enumerate(got)) <= 16


def test_quiet_sound_comes_through_unchanged(pem):
    made = node("lock", request=REQUEST, samples=LONG + 100, wide=4000, key=new_key.public_half(pem))
    sound = array.array("h", job.unlock(base64.b64decode(made["locked"]), pem)[1])
    assert len(sound) == LONG + job.BLOCK and not any(sound[LONG + 100:])           # a whole number of blocks
    assert list(sound[:LONG + 100]) == [(i * 7919) % 4000 - 2000 for i in range(LONG + 100)]


def test_the_longest_recording_fits_githubs_limit():
    assert job.LONGEST * job.RATE / job.BLOCK * (1 + job.BLOCK * 1.5) + 2000 < job.BIGGEST
    for block in (b"\5" + bytes(384), bytes(384)):
        with pytest.raises(job.Refused):
            job.unsqueeze(block)


def test_what_the_job_locks_the_page_opens():
    answer = dict(outcome="located", reason="caf\u00e9 \u2212 1", place=dict(lat=1.5, lon=-2.5), report="<p>" * 1000)
    box = job.lock_answer(answer, REPLY)
    assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY) == answer
    assert b"caf" not in box and b"lat" not in box


@pytest.mark.parametrize("change", [
    dict(date="2026-9-8"), dict(date=None), dict(date="2026-02-30"), dict(start="2026-09-10T00:00:00Z"),
    dict(start="now"), dict(start="2026-09-08T19:17:30Z --engine v3.3"), dict(tol=0), dict(tol="15"),
    dict(tol=90000), dict(tol=True), dict(reply="short"), dict(reply="../" * 14 + "a"), dict(reply=None)])
def test_a_request_that_the_page_would_not_make_is_refused(pem, change):
    with pytest.raises(job.Refused):
        job._checked({**REQUEST, **change}, LONG)


def test_files_that_cannot_be_opened_are_refused(pem):
    good = locked(pem)
    other = new_key.make()
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("a", bytes(job.BIGGEST + 1))
    damaged = bytearray(good)
    damaged[len(good) // 2] ^= 1
    for blob, key in ((b"", pem), (b"hello" * 200, pem), (b"PK\x03\x04junk", pem), (good, other), (good[:-500], pem),
                      (bytes(damaged), pem), (bomb.getvalue(), pem)):
        with pytest.raises(job.Refused):
            job.unlock(blob, key)
    with pytest.raises(job.Refused, match="15 minutes to 2 hours"):
        job.unlock(locked(pem, samples=2000 * 60), pem)


def test_the_page_names_the_same_lengths():
    page = job.REPO / "site" / "locate"
    least, good, most = map(int, re.search(r"SHORTEST = (\d+), GOOD = (\d+), LONGEST = (\d+)",
                                           (page / "when.js").read_text()).groups())
    assert (least * 60, most * 60) == (job.SHORTEST, job.LONGEST)
    words = f"<b>{good} minutes to {most // 60} hours</b> {least} minutes is the least"
    assert words in (page / "index.html").read_text()


# ---------------------------------------------------------------- the search

STAND_IN = '''import json, sys
from pathlib import Path
a = sys.argv
print("locate: secret place 39.5, -84.2")
if "{fail}":
    sys.exit("locate: {fail}")
folder = Path(a[a.index("--data") + 1]) / "results" / a[a.index("--name") + 1]
(folder / "report").mkdir(parents=True)
D = dict(outcome="located", asked=a[2:7], picture="</script>")
text = json.dumps(D).replace("<", "\\\\u003c")
(folder / "report" / "index.html").write_text("<script>\\nconst D = " + text + ";\\n</script>")
(folder / "outcome.json").write_text(json.dumps(dict(outcome="located", reason="5 fly-overs fit", luck=0.01, lead=5.0,
    guess=dict(lat=39.5, lon=-84.2, start_utc="2026-09-08 19:17:31"), seconds=dict(a=1.4, b=2))))
'''


def box(west, south, east, north):
    return [(west, south), (west, north), (east, north), (east, south), (west, south)]


def write_outlines(folder):
    """Two towns, one with a hole in it, and a county, in the Census Bureau's format."""
    folder.mkdir(parents=True)
    towns = [(("NAME", "Lake \u00c9lan"), [box(-84.3, 39.4, -84.1, 39.6)]),
             (("NAME", "Ring"), [box(-84.0, 39.4, -83.6, 39.6), box(-83.9, 39.45, -83.7, 39.55)[::-1]])]
    county = [(("NAMELSAD", "Test County"), [box(-85, 39, -83.8, 40)])]
    for kind, rows in (("place", towns), ("county", county)):
        shp, shx, records = bytearray(100), bytearray(100), b""
        for n, ((_, name), rings) in enumerate(rows):
            points = [p for r in rings for p in r]
            body = struct.pack("<i4d2i", 5, min(x for x, _ in points), min(y for _, y in points),
                               max(x for x, _ in points), max(y for _, y in points), len(rings), len(points))
            body += struct.pack(f"<{len(rings)}i", *(5 * i for i in range(len(rings))))
            body += b"".join(struct.pack("<2d", *p) for p in points)
            shx += struct.pack(">2i", len(shp) // 2, len(body) // 2)
            shp += struct.pack(">2i", n + 1, len(body) // 2) + body
            records += b" " + name.encode().ljust(20) + b"Ohio".ljust(20)
        columns = b"".join(c.encode().ljust(11, b"\0") + b"C" + bytes(4) + bytes([20]) + bytes(15)
                           for c in (rows[0][0][0], "STATE_NAME"))
        dbf = struct.pack("<4BIHH20x", 3, 0, 0, 0, len(rows), 32 + len(columns) + 1, 41) + columns + b"\r" + records
        with zipfile.ZipFile(folder / f"us_{kind}.zip", "w") as z:
            for end, blob in (("shp", shp), ("shx", shx), ("dbf", dbf)):
                z.writestr(f"us_{kind}.{end}", bytes(blob))


def test_the_town_and_county_of_a_place(tmp_path):
    write_outlines(tmp_path / "p")

    def near(lat, lon):
        return places.near(lat, lon, tmp_path / "p")
    assert near(39.5, -84.2) == dict(town="Lake \u00c9lan", km=0.0, county="Test County", state="Ohio")
    in_the_hole = near(39.5, -83.88)
    assert in_the_hole["town"] == "Ring" and in_the_hole["km"] == pytest.approx(.02 * 111.32 * .7716, abs=.06)
    assert near(39.5, -84.06)["town"] == "Lake \u00c9lan"                          # 3.4 km away; Ring is 5.2
    assert near(30.0, -84.2) == dict(town=None, km=None, county=None, state=None)


def test_an_answer_without_a_town_is_still_an_answer(tmp_path, monkeypatch):
    def offline(kind, folder):
        raise OSError("no network")
    monkeypatch.setattr(places, "outlines", offline)
    assert job.named(dict(lat=39.5, lon=-84.2), tmp_path) is None


@pytest.fixture
def program(tmp_path, monkeypatch):
    """A copy of the program whose ./locate answers at once."""
    if not shutil.which("uv"):
        pytest.skip("uv is not installed")
    repo = tmp_path / "program"
    (repo / "flyby").mkdir(parents=True)
    (repo / "flyby" / "verdict.py").write_text("SURE = 0.02\nA, B = 1, 2\n\n\ndef decide(x):\n    return x\n")
    (repo / "flyby" / "match.py").write_text("PLANES = 100_000\nHELD = 0.5\n")
    (repo / "locate").write_text(STAND_IN.replace("{fail}", ""))
    monkeypatch.setattr(job, "REPO", repo)
    write_outlines(tmp_path / "data" / "places")
    return repo


def test_a_run_from_request_to_answer(pem, program, tmp_path, capfd):
    job.open_blob(locked(pem), tmp_path / "r", pem)
    path = job.run(tmp_path / "r", tmp_path / "data")
    assert path.name == job.name_of(REPLY) + ".bin"
    a = node("open", answer=base64.b64encode(path.read_bytes()).decode(), reply=REPLY)
    assert a["outcome"] == "located" and a["place"]["lat"] == 39.5 and a["seconds"] == 3
    assert a["run"]["asked"] == ["2026-09-08", "--start", "2026-09-08T19:17:30Z", "--tol", "15"]
    assert a["rules"] == {"SURE": 0.02, "PLANES": 100_000} and a["lead"] == 5.0
    assert a["near"] == dict(town="Lake \u00c9lan", km=0, county="Test County", state="Ohio")
    assert a["code"]["verdict"]["text"] == "def decide(x):\n    return x" and "picture" not in a["code"]
    assert a["report"].count(job.GAP) == 1 and "located" not in a["report"]      # the page fills the gap
    said = capfd.readouterr()
    assert said.out == said.err == ""          # the public log must not hold a word about it


def test_the_report_gets_all_points(program, tmp_path):
    """The script that is run instead of ./locate: the same packages, the same program, one number set."""
    (program / "flyby" / "report.py").write_text("LISTED = 12\n")
    (program / "locate").write_text("""#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# ///
import sys
from flyby import report
print(report.LISTED, sys.argv[1:], __name__)
""")
    said = subprocess.run(["uv", "run", "--script", job.with_points(tmp_path / "d"), "a b", "--c"], capture_output=True,
                          text=True, check=True).stdout
    assert said == f"{job.LISTED} ['a b', '--c'] __main__\n"


def test_an_example_names_no_plane():
    def plane(icao, name, kind):
        return dict(icao=icao, name=name, type=kind)
    twice = [dict(plane=plane("a1", "N1 C172", "C172")) for _ in range(2)]
    run = dict(fly_overs=[*twice, dict(plane=None)], tracks=[plane("a2", "N2", "")])
    answer = dict(outcome="located", run=run, report="the page")
    box = job.lock_answer(answer, REPLY)
    shown = example.nameless(example.unlock(box, f"https://x.org/#answer={REPLY}"))
    assert [f["plane"] for f in shown["run"]["fly_overs"]] == [plane("plane 1", "C172", "C172")] * 2 + [None]
    assert shown["run"]["tracks"] == [plane("plane 2", "plane 2", "")] and shown["report"] == "the page"


def test_a_search_that_fails_is_answered_too(pem, program, tmp_path):
    job.open_blob(locked(pem), tmp_path / "r", pem)
    for script, why in ((STAND_IN.replace("{fail}", "no flights for 2026-09-08"), "no flights for 2026-09-08"),
                        ("raise ValueError('x')", "the program stopped with an error"),
                        ("import time; time.sleep(60)", "longer")):
        (program / "locate").write_text(script)
        a = job.search(tmp_path / "r", tmp_path / "data", patience=60 if "sleep" not in script else 0.5)
        assert a["outcome"] == "failed" and why in a["reason"]
    shutil.rmtree(program)
    box = job.run(tmp_path / "r", tmp_path / "data").read_bytes()
    assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY)["outcome"] == "failed"


# ---------------------------------------------------------------- at most four a day, and what is said on GitHub

class GitHub:
    """Stands in for the repository: remembers what was asked of it."""

    def __init__(self, monkeypatch, tmp_path, runs=(), number=10):
        self.calls, self.runs = [], list(runs)
        monkeypatch.setattr(gate, "api", self.api)
        monkeypatch.setenv("GITHUB_RUN_NUMBER", str(number))
        monkeypatch.setenv("GITHUB_WORKFLOW_REF", "o/r/.github/workflows/locate.yml@refs/heads/main")

    def api(self, path, **fields):
        self.calls.append((path, fields))
        return dict(workflow_runs=self.runs) if "/runs?" in path else None

    def said(self):
        return " ".join(f.get("body", "") for _, f in self.calls)


ADDRESS = "https://github.com/user-attachments/files/123/recording-ab12cd.zip"


def event(body):
    return dict(issue=dict(number=5, body=body))


def started(n, attempt=1, title="locate #1"):
    return dict(run_number=n, run_attempt=attempt, display_title=title)


def test_four_a_day(monkeypatch, tmp_path):
    body = f"### The locked file\n\n[recording-ab12cd.zip]({ADDRESS})\n"
    for runs, goes in (([], True), ([started(n) for n in (7, 8, 9)], True), ([started(n) for n in (6, 7, 8, 9)], False),
                       ([started(n) for n in (8, 9, 11, 12)], True),                      # later ones wait for this one
                       ([started(8, attempt=3), started(9)], False),                      # started again counts again
                       ([started(n, title="question #1") for n in range(1, 10)], True)):  # other labels don't count
        hub = GitHub(monkeypatch, tmp_path, runs)
        assert gate.ask(event(body)) == (ADDRESS if goes else None)
        assert ("started" in hub.said()) == goes
        assert ("issues/5/labels/locate", dict(method="DELETE")) in hub.calls or goes


def test_a_batch_that_starts_together_is_cut_at_four(monkeypatch, tmp_path):
    runs = [started(n) for n in range(1, 10)]
    assert sum(gate.before(runs, r["run_number"]) < gate.PER_DAY for r in runs) == gate.PER_DAY


@pytest.mark.parametrize("body", [None, "", "no file", "https://evil.example/files/1/a.zip", f"{ADDRESS} {ADDRESS}",
                                  "https://github.com/user-attachments/files/1/a.exe", "https://github.com/o/r/files/1/a.zip"])
def test_only_one_file_from_github_is_taken(monkeypatch, tmp_path, body):
    hub = GitHub(monkeypatch, tmp_path)
    assert gate.ask(event(body)) is None and "exactly one file" in hub.said()


def test_an_address_holds_nothing_for_the_shell(monkeypatch, tmp_path):
    GitHub(monkeypatch, tmp_path)
    assert gate.ask(event("https://github.com/user-attachments/files/1/$(id)\nfile=x.zip")) is None


# ---------------------------------------------------------------- the branch with the answers

def git(folder, *words):
    return subprocess.run(["git", "-C", str(folder), *words], check=True, capture_output=True, text=True).stdout.strip()


def test_answers_are_published_and_old_ones_go(tmp_path):
    hub, repo = tmp_path / "hub.git", tmp_path / "repo"
    subprocess.run(["git", "init", "-q", "--bare", str(hub)], check=True)
    subprocess.run(["git", "clone", "-q", str(hub), str(repo)], check=True, capture_output=True)
    (repo / "mine.txt").write_text("the checkout stays as it is")
    a, b, c = "a" * 20, "b" * 20, "c" * 20
    publish.publish(repo, a, b"first")
    publish.publish(repo, b, b"second \x00\xff")
    names = set(git(hub, "ls-tree", "--name-only", "answers").split())
    assert names == {f"{a}.bin", f"{b}.bin", "dates.json", "README.md"}
    assert git(hub, "rev-list", "--count", "answers") == "1"
    kept = subprocess.run(["git", "-C", str(hub), "show", f"answers:{b}.bin"], capture_output=True).stdout
    assert kept == b"second \x00\xff"
    assert [p.name for p in repo.iterdir() if p.name != ".git"] == ["mine.txt"]
    folder = tmp_path / "tidy"
    folder.mkdir()
    for n in (a, b, c):
        (folder / f"{n}.bin").write_bytes(b"x")
    today = date(2026, 12, 24)
    dates = {a: str(today - timedelta(31)), b: str(today - timedelta(30)), "gone": "2026-12-01"}
    (folder / "dates.json").write_text(json.dumps(dates))
    publish.tidy(folder, today)
    assert json.loads((folder / "dates.json").read_text()) == {b: "2026-11-24", c: "2026-12-24"}
    assert not (folder / f"{a}.bin").exists() and (folder / f"{b}.bin").exists()


# ---------------------------------------------------------------- one computer without GitHub

def test_serve(program, tmp_path):
    s = serve.server("localhost", 0, tmp_path / "data", per_day=1)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def ask(method, path, body=None):
        c = http.client.HTTPConnection("localhost", s.server_port, timeout=60)
        c.request(method, path, body)
        r = c.getresponse()
        return r.status, r.read()

    try:
        code, text = ask("GET", "/locate/setup.json")
        setup = json.loads(text)
        assert code == 200 and setup["send"] == "here"
        assert ask("GET", "/locate/")[0] == 200
        assert ask("GET", "/locate/api/answers/" + "0" * 20 + ".bin")[0] == 404
        assert ask("POST", "/locate/api/requests", b"nonsense")[0] == 400
        blob = base64.b64decode(node("lock", request=REQUEST, samples=LONG, key=setup["key"])["locked"])
        code, name = ask("POST", "/locate/api/requests", blob)
        assert code == 202
        code, said = ask("POST", "/locate/api/requests", blob)
        assert code == 400 and b"tomorrow" in said                     # nonsense didn't count, the first one did
        for _ in range(200):
            code, box = ask("GET", f"/locate/api/answers/{name.decode()}.bin")
            if code == 200:
                break
            time.sleep(0.1)
        assert node("open", answer=base64.b64encode(box).decode(), reply=REPLY)["outcome"] == "located"
        for _ in range(50):                                            # the recording itself is gone
            if not list((tmp_path / "data" / "visitors").glob("work-*")):
                break
            time.sleep(0.1)
        assert not list((tmp_path / "data" / "visitors").glob("work-*"))
        assert not list((tmp_path / "data" / "results").iterdir())
    finally:
        s.shutdown()
        s.server_close()


# ---------------------------------------------------------------- what this side expects of the search

@pytest.mark.skipif(not (job.REPO / "flyby" / "report.html").exists(), reason="this copy has no flyby/ yet")
def test_the_search_is_as_expected():
    template = (job.REPO / "flyby" / "report.html").read_text(encoding="utf-8")
    data, page = job.taken_apart(template.replace(job.GAP, '{"outcome":"located"}'))
    assert data == {"outcome": "located"} and page == template
    assert set(job.code_shown()) == set(job.SHOWN)
    assert {"SURE", "LEAD", "TAIL", "THEORY", "PLANES"} <= set(job.rules())


@pytest.mark.skipif(not (job.REPO / "flyby" / "report.html").exists(), reason="this copy has no flyby/ yet")
def test_the_report_lists_the_points_that_the_page_promises(tmp_path):
    """with_points() sets a number that the search's report has, and changes nothing else."""
    report = (job.REPO / "flyby" / "report.py").read_text(encoding="utf-8")
    assert re.search(r"^LISTED = \d+", report, re.M) and "min(LISTED, " in report
    script = job.with_points(tmp_path).read_text(encoding="utf-8")
    assert f"report.LISTED = {job.LISTED}\n" in script and script.startswith("# /// script\n")
