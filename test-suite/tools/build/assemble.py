import datetime as dt, hashlib, json, os, random, shutil, subprocess
SEL = [21808323, 21501075, 23306209, 23306106, 22030700, 21781093, 21859100, 21727245, 21728155, 21785544]
OUT = "suite"
os.makedirs(f"{OUT}/clips", exist_ok=True); os.makedirs(f"{OUT}/answers/figures", exist_ok=True)
rng = random.Random(20240406); order = SEL[:]; rng.shuffle(order)
recs = {r["id"]: r for r in json.load(open("es_records.json"))}
res = {r["id"]: r for r in json.load(open("passes_0406.json"))}
hum = json.load(open("hum.json"))
GRID = {"Texas": "ERCOT (Texas)"}
manifest, key = [], []
for n, rid in enumerate(order, 1):
    cid = f"TS{n:02d}"
    v = json.load(open(f"v2/{rid}.verify.json")); r = res[rid]
    s0 = dt.datetime.fromisoformat(r["window"]["start_utc"])
    off = v["clock_offset_fine_s"]
    true0 = s0 - dt.timedelta(seconds=off)
    flac = f"{OUT}/clips/{cid}.flac"
    if not os.path.exists(flac):
        subprocess.run(["bin/ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", f"clips/{rid}.wav", "-ar", "16000",
                        "-c:a", "flac", "-compression_level", "8", "-map_metadata", "-1", "-fflags", "+bitexact", flac], check=True)
    sha = hashlib.sha256(open(flac, "rb").read()).hexdigest()
    passes = []
    for q in v["passes"]:
        passes.append(dict(icao=q["icao"], registration=q["reg"], type=q["type"], description=q["desc"], cls=q["cls"],
                           heard_clip_s=round(q["t_heard"] - true0.timestamp(), 1), slant_m=q["slant_m"], agl_m=q["agl_m"],
                           ground_speed_kt=q["gs_kt"], track_deg=q["track"], adsb_track_gap_s=q["track_gap_s"],
                           heard_in_audio=q["heard"]))
    heard = sorted([p for p in passes if p["heard_in_audio"] and p["slant_m"] <= 3000], key=lambda p: p["slant_m"])
    cross = None
    if len(heard) >= 2 and heard[0]["track_deg"] is not None and heard[1]["track_deg"] is not None:
        d = abs(heard[0]["track_deg"] - heard[1]["track_deg"]) % 180; cross = min(d, 180 - d)
    jets = [q for q in r["passes"] if q["cls"] == "jet" and q["slant_m"] <= 2000 and 0 <= q["t_heard"] - true0.timestamp() <= 2400]
    notes = []
    if cross is not None and cross < 15: notes.append(f"two closest heard passes fly nearly parallel ({cross:.0f} deg): expect a strip, not a point")
    if len(jets) >= 2: notes.append(f"{len(jets)} jets within 2 km during the clip")
    if len(heard) <= 3: notes.append(f"only {len(heard)} passes within 3 km are clearly heard")
    if v["clock_offset_spread_s"] > 2: notes.append(f"clock offset less certain (+-{v['clock_offset_spread_s']:.1f} s)")
    difficulty = "hard" if any(("parallel" in x or "jets" in x) for x in notes) else "standard"
    h = hum[str(rid)]
    manifest.append(dict(clip=cid, file=f"clips/{cid}.flac", date_utc="2024-04-06", duration_s=2400, sample_rate_hz=16000,
                         channels=1, format="FLAC 16-bit", sha256=sha))
    key.append(dict(clip=cid, difficulty=difficulty, notes=notes,
                    true_start_utc=true0.isoformat().replace("+00:00", "Z"),
                    file_clock_start_utc=s0.isoformat().replace("+00:00", "Z"),
                    recorder_clock_error_s=round(off, 2), clock_error_uncertainty_s=round(v["clock_offset_spread_s"], 2),
                    state=r["state"], grid=GRID.get(r["state"], "Eastern"),
                    ground_elevation_m=r["elev_m"],
                    mains_hum="clear" if h["hum_score"] >= 0.8 else "unclear or none", mains_hum_best_harmonic_hz=h["harmonic_hz"],
                    mains_hum_score=h["hum_score"],
                    zenodo_record=rid, doi=recs[rid]["doi"], source=recs[rid]["title"], esid=r["esid"],
                    source_files=json.load(open(f"clips/{rid}.json"))["members"],
                    passes=passes))
    shutil.copy(f"v2/{rid}.png", f"{OUT}/answers/figures/{cid}.png")
    print(cid, rid, r["state"], difficulty, f"clock {off:+.1f}s", f"heard {len(heard)}", f"cross {cross}", notes)
json.dump(dict(date_utc="2024-04-06", clips=manifest), open(f"{OUT}/clips.json", "w"), indent=1)
json.dump(dict(note="Grading only. A pipeline under test must not read this folder.", clips=key), open(f"{OUT}/answers/answer_key.json", "w"), indent=1)
