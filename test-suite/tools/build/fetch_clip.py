"""Cut one 40-minute clip out of a Zenodo Eclipse Soundscapes record, fetching only the bytes needed.

Usage: fetch_clip.py RECORD_ID OUT_DIR
Writes OUT_DIR/<record>.wav (mono 16-bit, the recorder's own sample rate, starting exactly at the window start,
gaps filled with zeros) and OUT_DIR/<record>.json (what was fetched, sample rate, any gaps).
"""
import datetime as dt
import json
import os
import struct
import sys
import time
import wave
import zipfile
import zlib

import numpy as np

from remote_zip import fetch_parallel, get_range, url_for, HTTPFile

CLIP_S = 2400


def wav_layout(head):
    """(sample_rate, channels, bits, data_offset) from the first bytes of a WAV file."""
    assert head[:4] == b"RIFF" and head[8:12] == b"WAVE", "not a WAV"
    p, fmt = 12, None
    while p + 8 <= len(head):
        cid, n = head[p:p + 4], struct.unpack("<I", head[p + 4:p + 8])[0]
        if cid == b"fmt ":
            _, ch, sr, _, _, bits = struct.unpack("<HHIIHH", head[p + 8:p + 24])
            fmt = (sr, ch, bits)
        if cid == b"data":
            return (*fmt, p + 8)
        p += 8 + n + (n & 1)
    raise ValueError("no data chunk in the first bytes")


def local_data_offset(url, header_offset):
    h = get_range(url, header_offset, header_offset + 29)
    nlen, xlen = struct.unpack("<HH", h[26:30])
    return header_offset + 30 + nlen + xlen


def member_bytes(rid, m, nbytes, work):
    """First nbytes of a member's uncompressed content (WAV header included)."""
    if m["zip"] is None:
        url = url_for(rid, m["name"])
        return url, None
    url = url_for(rid, m["zip"])
    off = local_data_offset(url, m["header_offset"])
    comp_need = min(m["csize"], int(nbytes * m["csize"] / m["usize"] * 1.08) + (4 << 20))
    path = os.path.join(work, f"{rid}_{os.path.basename(m['name'])}.z")
    t0 = time.time()
    fetch_parallel(url, off, off + comp_need - 1, path)
    print(f"    fetched {comp_need / 1e6:.0f} MB in {time.time() - t0:.0f} s", flush=True)
    return path, off


def read_window(rid, m, s0, work):
    """-> (sample_rate, int16 samples covering [s0, s0+CLIP_S) within this member, offset seconds of first sample)."""
    t0 = dt.datetime.fromisoformat(m["t"]).replace(tzinfo=dt.timezone.utc)
    skip_s = max(0.0, (s0 - t0).total_seconds())
    lead_s = max(0.0, (t0 - s0).total_seconds())
    take_s = min(m["dur"] - skip_s, CLIP_S - lead_s)
    if take_s <= 0:
        return None
    if m["zip"] is None:
        url = url_for(rid, m["name"])
        sr, ch, bits, doff = wav_layout(get_range(url, 0, 4095))
        bps = ch * bits // 8
        a = doff + int(round(skip_s * sr)) * bps
        b = a + int(round(take_s * sr)) * bps - 1
        path = os.path.join(work, f"{rid}_{m['name']}.raw")
        fetch_parallel(url, a, b, path)
        raw = open(path, "rb").read()
        os.remove(path)
    else:
        est = int((skip_s + take_s) * 48000 * 2) + 8192
        path, _ = member_bytes(rid, m, est, work)
        dec = zlib.decompressobj(-15) if m["method"] == zipfile.ZIP_DEFLATED else None
        with open(path, "rb") as fi:
            first = fi.read(1 << 20)
            d0 = dec.decompress(first) if dec else first
            sr, ch, bits, doff = wav_layout(d0[:65536])
            bps = ch * bits // 8
            skip = doff + int(round(skip_s * sr)) * bps
            length = int(round(take_s * sr)) * bps
            buf, pos = bytearray(), 0
            chunk = d0
            while True:
                if pos + len(chunk) > skip:
                    lo = max(0, skip - pos)
                    buf += chunk[lo:lo + length - len(buf)]
                pos += len(chunk)
                if len(buf) >= length:
                    break
                c = fi.read(1 << 22)
                if not c:
                    break
                chunk = dec.decompress(c) if dec else c
            raw = bytes(buf)
        os.remove(path)
        if len(raw) < length:
            print(f"    WARNING: member ended early ({len(raw) / bps / sr:.1f} of {take_s:.1f} s)")
    x = np.frombuffer(raw[: len(raw) // bps * bps], "<i2").reshape(-1, ch)[:, 0]
    return sr, x, lead_s


def main():
    rid, out = int(sys.argv[1]), sys.argv[2]
    os.makedirs(out, exist_ok=True)
    plan = json.load(open("dl_plan.json"))[str(rid)]
    res = {r["id"]: r for r in json.load(open("passes_0406.json"))}
    s0 = dt.datetime.fromisoformat(res[rid]["window"]["start_utc"])
    srs, pieces = set(), []
    for m in sorted(plan["members"], key=lambda m: m["t"]):
        r = read_window(rid, m, s0, out)
        if r:
            srs.add(r[0])
            pieces.append(r)
    assert len(srs) == 1, f"mixed sample rates {srs}"
    sr = srs.pop()
    y = np.zeros(CLIP_S * sr, np.int16)
    filled = np.zeros(len(y), bool)
    for _, x, lead in pieces:
        i = int(round(lead * sr))
        n = min(len(x), len(y) - i)
        y[i:i + n] = x[:n]
        filled[i:i + n] = True
    gaps = []
    edges = np.flatnonzero(np.diff(np.concatenate([[1], filled.astype(int), [1]])))
    for a, b in zip(edges[::2], edges[1::2]):
        gaps.append((round(a / sr, 2), round(b / sr, 2)))
    with wave.open(os.path.join(out, f"{rid}.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(y.tobytes())
    meta = dict(record=rid, start_utc=s0.isoformat(), sample_rate=sr, seconds=CLIP_S,
                gaps_s=gaps, members=[m["name"] for m in plan["members"]])
    json.dump(meta, open(os.path.join(out, f"{rid}.json"), "w"), indent=1)
    print(f"  {rid}: {sr} Hz, gaps {gaps or 'none'}", flush=True)


if __name__ == "__main__":
    main()
