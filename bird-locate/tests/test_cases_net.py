"""The case manifest and the download code.

The downloads are exercised against a small HTTP server on this machine that serves a real committed file (the
CONUS outline); nothing leaves the machine. The `network` test at the end makes one HEAD request.
"""
from __future__ import annotations

import hashlib
import http.server
import json
import threading
import zipfile
import zlib

import pytest

from birdloc import cases, net, paths
from birdloc.config import DEFAULT

OUTLINE = paths.DATA_DIR / DEFAULT.outline_file


class _Handler(http.server.BaseHTTPRequestHandler):
    """Serves the files of `root`; honours Range unless the path starts with /norange/."""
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
        if rng and not self.path.startswith("/norange/"):
            start, end = (int(x) for x in rng.removeprefix("bytes=").split("-"))
            end = min(end, len(data) - 1)
            body = data[start:end + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{len(data)}")
        else:
            body = data
            self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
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
