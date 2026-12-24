"""The case manifest and the download code.

The downloads are exercised against a small HTTP server on this machine that serves a real committed file (the
CONUS outline); nothing leaves the machine. The `network` test at the end makes one HEAD request.
"""
from __future__ import annotations

import hashlib
import http.server
import json
import subprocess
import threading
import zipfile
import zlib
from pathlib import Path

import pytest

from birdloc import cases, net, paths, report
from birdloc.config import DEFAULT

OUTLINE = paths.DATA_DIR / DEFAULT.outline_file


class _Handler(http.server.BaseHTTPRequestHandler):
    """Serves the files of `root`; honours Range unless the path starts with /norange/.

    Broken answers, by path prefix: /cut/ announces the whole body and sends half of it, /cutonce/ does that the
    first time only, /stall/ sends half and then waits past the client's timeout, /short206/ answers a range
    request with an honest Content-Range for half the bytes asked for.
    """
    root = None
    requests_seen = None

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.requests_seen.append((self.path, self.headers.get("Range"), self.headers.get("User-Agent")))
        name = self.path.rsplit("/", 1)[-1]
        target = self.root / name
        if not target.is_file():
            self.send_error(404)
            return
        if self.path.startswith("/flaky/") and sum(s[0] == self.path for s in self.requests_seen) == 1:
            self.send_error(500)                                          # the first request for it fails
            return
        data = target.read_bytes()
        rng = self.headers.get("Range")
        first_time = sum(s[0] == self.path for s in self.requests_seen) == 1
        if rng and not self.path.startswith("/norange/"):
            start, end = (int(x) for x in rng.removeprefix("bytes=").split("-"))
            end = min(end, len(data) - 1)
            if self.path.startswith("/short206/"):
                end = start + (end - start) // 2
            body = data[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        else:
            body = data
            self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.path.startswith(("/cut/", "/stall/")) or (self.path.startswith("/cutonce/") and first_time):
            self.wfile.write(body[: len(body) // 2])
            self.wfile.flush()
            if self.path.startswith("/stall/"):
                threading.Event().wait(1.0)                   # longer than the client's timeout in the test
            return                                            # HTTP/1.0: the connection closes here
        self.wfile.write(body)


@pytest.fixture
def server(tmp_path, monkeypatch):
    root = tmp_path / "served"
    root.mkdir()
    (root / "outline.geojson").write_bytes(OUTLINE.read_bytes())
    with zipfile.ZipFile(root / "archive.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(OUTLINE, "some folder/Outline: of the US?.geojson")      # a name that is not a safe file name
        zf.write(paths.DATA_DIR / "README.md", "README.md")
    handler = type("Handler", (_Handler,), {"root": root, "requests_seen": []})
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setattr(net, "MIN_GAP_S", 0.0)                           # no pause needed for this machine
    yield f"http://127.0.0.1:{httpd.server_address[1]}", handler.requests_seen
    httpd.shutdown()
    httpd.server_close()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def test_download_checks_size_and_sha256(server, tmp_path):
    base, seen = server
    data = OUTLINE.read_bytes()
    dst = tmp_path / "BL01.geojson"
    assert net.download(f"{base}/outline.geojson", dst, len(data), _sha(data)) == "downloaded"
    assert dst.read_bytes() == data and not dst.with_name("BL01.geojson.part").exists()
    assert seen[-1][2] == net.USER_AGENT and "birdloc" in net.USER_AGENT
    n = len(seen)
    assert net.download(f"{base}/outline.geojson", dst, len(data), _sha(data)) == "reused"   # re-hashed, no request
    assert len(seen) == n


def test_a_wrong_checksum_is_not_obtained_and_kept_as_rejected(server, tmp_path):
    base, _ = server
    data = OUTLINE.read_bytes()
    dst = tmp_path / "BL02.geojson"
    with pytest.raises(net.NotObtained, match="does not match") as exc:
        net.download(f"{base}/outline.geojson", dst, len(data), "0" * 64)
    assert _sha(data) in str(exc.value) and "Kept as BL02.geojson.rejected" in str(exc.value)
    assert not dst.exists() and (tmp_path / "BL02.geojson.rejected").read_bytes() == data
    with pytest.raises(net.NotObtained, match="HTTP 404"):
        net.download(f"{base}/missing.mp3", tmp_path / "BL03.mp3", None, "0" * 64)
    with pytest.raises(net.NotObtained, match="not an http"):
        net.download("file:///etc/hosts", tmp_path / "BL04.mp3", None, "0" * 64)


def test_a_reused_file_is_hashed_not_trusted_by_its_size(server, tmp_path):
    base, seen = server
    data = OUTLINE.read_bytes()
    dst = tmp_path / "BL10.geojson"
    dst.write_bytes(data[:100] + bytes([data[100] ^ 1]) + data[101:])        # right length, one bit wrong
    assert net.download(f"{base}/outline.geojson", dst, len(data), _sha(data)) == "downloaded"
    assert dst.read_bytes() == data and len(seen) == 1


def test_a_body_that_breaks_is_asked_for_again_then_not_obtained(server, tmp_path, monkeypatch):
    base, seen = server
    waits = []
    monkeypatch.setattr(net.time, "sleep", waits.append)
    data = OUTLINE.read_bytes()
    # cut off once: asked for again, and the second answer is whole
    how = net.download(f"{base}/cutonce/outline.geojson", tmp_path / "BL11.geojson", len(data), _sha(data))
    assert how == "downloaded" and (tmp_path / "BL11.geojson").read_bytes() == data
    assert len(seen) == 2 and waits == [2.0]
    # cut off every time: not obtained after MAX_TRIES, with the reason, and no half file left behind
    with pytest.raises(net.NotObtained, match=r"still to come|IncompleteRead") as exc:
        net.download(f"{base}/cut/outline.geojson", tmp_path / "BL12.geojson", len(data), _sha(data))
    assert f"({net.MAX_TRIES} tries)" in str(exc.value)
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("BL12")] == []
    # the same for one member of a remote zip read by range requests
    member = "some folder/Outline: of the US?.geojson"
    with pytest.raises(net.NotObtained, match=r"still to come|IncompleteRead"):
        net.download_zip_member(f"{base}/cut/archive.zip", member, tmp_path / "BL13.geojson", zlib.crc32(data),
                                len(data), _sha(data))
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("BL13")] == []
    how = net.download_zip_member(f"{base}/cutonce/archive.zip", member, tmp_path / "BL14.geojson",
                                  zlib.crc32(data), len(data), _sha(data))
    assert how == "downloaded" and (tmp_path / "BL14.geojson").read_bytes() == data


def test_a_stalled_body_times_out_and_is_not_obtained(server, tmp_path, monkeypatch):
    base, _ = server
    monkeypatch.setattr(net, "TIMEOUT_S", 0.3)
    monkeypatch.setattr(net, "MAX_TRIES", 2)
    monkeypatch.setattr(net.time, "sleep", lambda s: None)
    data = OUTLINE.read_bytes()
    with pytest.raises(net.NotObtained, match=r"(?i)timed out|timeout"):
        net.download(f"{base}/stall/outline.geojson", tmp_path / "BL15.geojson", len(data), _sha(data))
    assert list(tmp_path.glob("BL15*")) == []


def test_a_shorter_range_answer_than_asked_is_refused(server, tmp_path):
    base, _ = server
    with pytest.raises(net.NotObtained, match="answered bytes 0-"):
        net.download_zip_member(f"{base}/short206/archive.zip", "README.md", tmp_path / "BL16.md", None, None, "0" * 64)
    assert list(tmp_path.glob("BL16*")) == []


def test_a_server_error_is_retried(server, tmp_path, monkeypatch):
    base, seen = server
    waits = []
    monkeypatch.setattr(net.time, "sleep", waits.append)
    data = OUTLINE.read_bytes()
    how = net.download(f"{base}/flaky/outline.geojson", tmp_path / "BL09.geojson", len(data), _sha(data))
    assert how == "downloaded"
    assert [s[0] for s in seen] == ["/flaky/outline.geojson"] * 2 and waits == [2.0]


def test_one_member_of_a_remote_zip_by_range_requests(server, tmp_path):
    base, seen = server
    data = OUTLINE.read_bytes()
    member = "some folder/Outline: of the US?.geojson"
    dst = tmp_path / "BL05.geojson"
    how = net.download_zip_member(f"{base}/archive.zip", member, dst, zlib.crc32(data), len(data), _sha(data))
    assert how == "downloaded" and dst.read_bytes() == data
    assert all(rng is not None for _, rng, _ in seen)                     # every request asked for a byte range
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith("BL05")] == ["BL05.geojson"]
    # the manifest's CRC-32 is compared with the archive's directory before the member is read
    with pytest.raises(net.NotObtained, match="do not match the manifest"):
        net.download_zip_member(f"{base}/archive.zip", member, tmp_path / "BL06.geojson", 12345, len(data), _sha(data))
    with pytest.raises(net.NotObtained, match="no member"):
        net.download_zip_member(f"{base}/archive.zip", "nothing.wav", tmp_path / "BL07.wav", None, None, "0" * 64)
    assert not (tmp_path / "BL06.geojson").exists() and not (tmp_path / "BL07.wav").exists()


def test_a_server_that_ignores_range_is_refused(server, tmp_path):
    base, seen = server
    with pytest.raises(net.NotObtained, match="refusing to download the whole archive"):
        net.download_zip_member(f"{base}/norange/archive.zip", "README.md", tmp_path / "BL08.md", None, None, "0" * 64)
    assert len(seen) == 1 and not list(tmp_path.glob("BL08*"))


def test_committed_manifests_load():
    listed = cases.load_cases()
    assert isinstance(listed, list)
    assert len({c["id"] for c in listed}) == len(listed)
    truth = json.loads(paths.TRUTH_FILE.read_text(encoding="utf-8"))
    assert truth["schema"] == "birdloc.truth/1" and isinstance(truth["truth"], dict)
    text = paths.CASES_FILE.read_text(encoding="utf-8")
    assert '"lat"' not in text and '"lon"' not in text and '"truth"' not in text


def _manifest(tmp_path, **changes):
    case = {"id": "BL01", "source": {"kind": "url", "url": "https://example.org/a.mp3"}, "page_url": "", "bytes": 1,
            "sha256": "0" * 64, "ext": ".mp3", "date": "2026-05-01", "duration_s": 60.0, "credit": "", "licence": "",
            "licence_url": "", "notes": ""}
    case.update(changes)
    path = tmp_path / "cases.json"
    path.write_text(json.dumps({"schema": "birdloc.cases/1", "cases": [case]}), encoding="utf-8")
    return path


def _manifest_of(tmp_path, *changes):
    """A manifest of several cases (BL01, BL02, ...), each the default case with its own changes."""
    path = _manifest(tmp_path)
    base = json.loads(path.read_text(encoding="utf-8"))["cases"][0]
    listed = [{**base, "id": f"BL{k + 1:02d}", **c} for k, c in enumerate(changes)]
    path.write_text(json.dumps({"schema": "birdloc.cases/1", "cases": listed}), encoding="utf-8")
    return path


def test_fetch_all_goes_on_after_a_broken_download(server, tmp_path, monkeypatch, capsys):
    base, seen = server
    monkeypatch.setattr(net, "MAX_TRIES", 2)
    monkeypatch.setattr(net.time, "sleep", lambda s: None)
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "data"))
    data = OUTLINE.read_bytes()
    good = {"bytes": len(data), "sha256": _sha(data), "ext": ".json"}
    manifest = _manifest_of(tmp_path, {**good, "source": {"kind": "url", "url": f"{base}/cut/outline.geojson"}},
                            {**good, "source": {"kind": "url", "url": f"{base}/outline.geojson"}})
    monkeypatch.setattr(paths, "CASES_FILE", manifest)
    assert cases.fetch_cases(["all"]) == 1
    out = capsys.readouterr().out.splitlines()
    assert out[0].startswith("BL01: not obtained:") and ("still to come" in out[0] or "IncompleteRead" in out[0])
    # the second case was still fetched and checked; the outline is no audio, so ffmpeg (or its absence) stops it
    assert "/outline.geojson" in [s[0] for s in seen] and out[1].startswith("BL02: not obtained: ffmpeg")
    assert (tmp_path / "data" / "audio" / "birdloc" / "BL02.json").read_bytes() == data


def test_a_zip_member_case_takes_the_manifests_hex_crc(server, tmp_path, monkeypatch):
    """The committed manifest stores CRC-32 as hex text ('11e9ef58'); fetch_case must read it as a number."""
    base, _ = server
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "data"))
    data = (paths.DATA_DIR / "README.md").read_bytes()
    source = {"kind": "zip_member", "zip_url": f"{base}/archive.zip", "member": "README.md",
              "member_crc32": f"{zlib.crc32(data):08x}", "member_bytes": len(data)}
    case = cases.load_cases(_manifest(tmp_path, source=source, bytes=len(data), sha256=_sha(data), ext=".md"))[0]
    with pytest.raises(net.NotObtained, match="ffmpeg") as exc:      # past the checks: a README is no audio
        cases.fetch_case(case)
    assert "do not match" not in str(exc.value)
    assert cases.source_file(case).read_bytes() == data


def test_run_cases_stops_once_when_the_models_are_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "empty"))
    monkeypatch.setattr(paths, "CASES_FILE", _manifest(tmp_path))
    assert cases.missing_models() == ["$FLYOVER_DATA/birdloc/models/acoustic-models/v3.0",
                                      "$FLYOVER_DATA/birdloc/models/geo-models/v3.0"]
    assert cases.missing_models(range_source="gbif") == ["$FLYOVER_DATA/birdloc/models/acoustic-models/v3.0"]
    assert cases.run_cases(["all"], runs_dir=tmp_path / "runs") == 1
    text = capsys.readouterr().out
    assert "--allow-download" in text and "geo-models" in text and not (tmp_path / "runs").exists()


def test_run_case_hands_locate_the_audio_and_the_date_only(tmp_path, monkeypatch):
    """The command each case's locate process gets: the date, or --no-date with the date nowhere in it."""
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path))
    case = cases.load_cases(_manifest(tmp_path))[0]
    monkeypatch.setattr(cases, "wav_file", lambda c: OUTLINE)          # an existing file; it is never read here
    calls = []
    real_run = subprocess.run                      # one module object: git calls must still go through

    def recorder(cmd, **kwargs):
        if "birdloc" not in cmd:
            return real_run(cmd, **kwargs)
        calls.append(cmd)
        out = Path(cmd[cmd.index("--out") + 1])
        report.write_json(out / "result.json", report.failed_result(DEFAULT, "recorded, not run", {"date": None}))
        return subprocess.CompletedProcess(cmd, 1, "", "")

    monkeypatch.setattr(cases.subprocess, "run", recorder)
    cases.run_case(case, tmp_path / "k", no_date=False)
    cases.run_case(case, tmp_path / "u", no_date=True)
    cases.run_case(case, tmp_path / "g", no_date=False, range_source="gbif")
    known, unknown, gbif = calls
    assert known[1:5] == ["-m", "birdloc", "locate", str(OUTLINE)] and known[-2:] == ["--date", case["date"]]
    assert "--no-date" in unknown and "--date" not in unknown and not any(case["date"] in a for a in unknown)
    assert gbif[-4:] == ["--date", case["date"], "--range", "gbif"] and "--range" not in known


def test_manifest_rules(tmp_path):
    assert cases.load_cases(_manifest(tmp_path))[0]["id"] == "BL01"
    for bad in ({"id": "osprey long island"}, {"id": "../BL01"}, {"ext": "mp3"}, {"ext": ".MP3"},
                {"source": {"kind": "ftp", "url": "x"}}, {"truth": {"lat": 1.0, "lon": 2.0}}, {"lat": 40.0},
                {"clip_s": 0}, {"clip_s": "600"}, {"clip_s": True}):
        with pytest.raises(ValueError):
            cases.load_cases(_manifest(tmp_path, **bad))
    listed = cases.load_cases(_manifest(tmp_path))
    assert cases.select(listed, ["all"]) == listed and cases.select(listed, []) == listed
    with pytest.raises(KeyError):
        cases.select(listed, ["BL99"])


def test_case_files_are_named_by_id_only(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path))
    case = cases.load_cases(_manifest(tmp_path))[0]
    assert cases.source_file(case).name == "BL01.mp3" and cases.wav_file(case).name == "BL01_48k_mono.wav"
    assert cases.source_file(case).parent == tmp_path / "audio" / "birdloc"
    assert cases.default_runs_dir(False).relative_to(tmp_path).as_posix() == "work/birdloc/runs/v0.1/date_known"
    assert cases.default_runs_dir(True).name == "date_unknown"


def test_a_case_without_audio_is_recorded_as_failed(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path))
    case = cases.load_cases(_manifest(tmp_path))[0]
    result = cases.run_case(case, tmp_path / "runs" / "BL01", no_date=False)
    assert result["status"] == "failed" and "audio not obtained: BL01_48k_mono.wav is missing" in result["error"]
    saved = json.loads((tmp_path / "runs" / "BL01" / "result.json").read_text(encoding="utf-8"))
    assert saved["input"]["case_id"] == "BL01" and saved["input"]["date"] == "2026-05-01"
    undated = cases.run_case(case, tmp_path / "runs2" / "BL01", no_date=True)
    assert undated["input"]["date"] is None and undated["input"]["mode"] == "date_unknown"


@pytest.mark.devdata
def test_fetch_case_makes_a_wav_without_metadata(server, need_devdata, tmp_path, monkeypatch):
    """A real excerpt of the development recording, served from this machine with tags that name a species and
    a place: fetch-case must check it and hand the locator a 48 kHz mono WAV that carries none of them."""
    import subprocess

    import soundfile

    base, _ = server
    tagged = tmp_path / "served" / "tagged.flac"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-ss", "600", "-t", "12",
                    "-i", str(need_devdata), "-ac", "2", "-ar", "44100", "-metadata", "title=Osprey at Oyster Bay",
                    "-metadata", "comment=Long Island, New York", str(tagged)], check=True)
    data = tagged.read_bytes()
    assert b"Osprey at Oyster Bay" in data
    monkeypatch.setenv("FLYOVER_DATA", str(tmp_path / "data"))
    case = cases.load_cases(_manifest(tmp_path, source={"kind": "url", "url": f"{base}/tagged.flac"},
                                      bytes=len(data), sha256=_sha(data), ext=".flac"))[0]
    assert cases.fetch_case(case) == "downloaded"
    wav = cases.wav_file(case)
    info = soundfile.info(str(wav))
    assert (info.samplerate, info.channels, info.subtype) == (48000, 1, "PCM_16")
    assert info.frames == pytest.approx(12 * 48000, abs=4800)
    raw = wav.read_bytes()
    for word in (b"Osprey", b"Oyster", b"Long Island", b"Lavf"):
        assert word not in raw, word
    assert sorted(f.name for f in wav.parent.iterdir()) == ["BL01.flac", "BL01_48k_mono.wav"]
    assert cases.fetch_case(case) == "reused"
    # clip_s: only the first seconds of the source file are handed on; the checksum is still the whole file's
    clipped = cases.load_cases(_manifest(tmp_path, source={"kind": "url", "url": f"{base}/tagged.flac"},
                                         bytes=len(data), sha256=_sha(data), ext=".flac", clip_s=6))[0]
    wav.unlink()
    assert cases.fetch_case(clipped) == "reused"
    assert soundfile.info(str(wav)).frames == pytest.approx(6 * 48000, abs=480)


@pytest.mark.network
def test_outline_source_is_still_where_the_readme_says():
    url = "https://www2.census.gov/geo/tiger/GENZ2023/kml/cb_2023_us_nation_20m.zip"
    with net.open_url(url, method="HEAD") as resp:
        assert resp.status == 200 and int(resp.headers["Content-Length"]) == 67087
