"""Audio -> per-window detections -> per-species table.

Only `run` touches the identifier (and imports it lazily, after the model folder is set). `summarise` and the CSV
helpers are plain Python, so everything downstream can be tested from a saved detections.csv.
"""
from __future__ import annotations

import csv
import gc
import hashlib
import time
from pathlib import Path

from birdloc import paths

DETECTION_COLUMNS = ["start_s", "end_s", "label", "scientific_name", "common_name", "taxon_group", "confidence"]


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def split_label(label):
    sci, _, common = label.partition("_")
    return sci, common or sci


def _taxon_groups(model_path):
    """scientific name -> taxon group, from the raw label table that ships with the acoustic model."""
    folder = Path(model_path).parent.parent
    files = sorted(folder.glob("labels_raw-*.csv"))
    if len(files) != 1:
        raise FileNotFoundError(f"expected one labels_raw-*.csv beside the acoustic model, found {len(files)}")
    groups = {}
    with open(files[0], encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            groups[row["scientific_name"]] = row["taxon_group"]
    return groups


def audio_facts(audio_path):
    import soundfile  # lazy: only needed when a real audio file is opened

    info = soundfile.info(str(audio_path))
    return {"duration_s": round(info.frames / info.samplerate, 3), "sample_rate_hz": int(info.samplerate),
            "channels": int(info.channels)}


def run(audio_path, out_dir, cfg, allow_download=False, workers=None):
    """Run the identifier on one file and write detections.csv. Returns a dict of facts about the run. workers: how many
    processes share the work, None: as the configuration says. The detections are the same with any number."""
    paths.set_model_env(allow_download)
    import birdnet  # lazy: heavy, and it reads the environment set above

    audio_path = Path(audio_path)
    facts = audio_facts(audio_path)
    t0 = time.time()
    _, version, backend = cfg.acoustic_model.split("/")
    model = birdnet.load("acoustic", version, backend)
    groups = _taxon_groups(model.model_path)
    res = model.predict(
        str(audio_path),
        n_workers=workers or cfg.identify_workers,
        top_k=cfg.top_k,
        default_confidence_threshold=cfg.keep_conf,
        overlap_duration_s=cfg.overlap_s,
        sigmoid_sensitivity=cfg.sensitivity,
        bandpass_fmin=cfg.bandpass_hz[0],
        bandpass_fmax=cfg.bandpass_hz[1],
        segment_size_s=cfg.window_s,
    )
    table = res.to_structured_array()
    rows = []
    for rec in table:
        label = str(rec["species_name"])
        sci, common = split_label(label)
        rows.append({
            "start_s": f"{float(rec['start_time']):.1f}",
            "end_s": f"{float(rec['end_time']):.1f}",
            "label": label,
            "scientific_name": sci,
            "common_name": common,
            "taxon_group": groups.get(sci, "unknown"),
            "confidence": f"{float(rec['confidence']):.4f}",
        })
    rows.sort(key=lambda r: (float(r["start_s"]), r["label"]))
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_detections(out_dir / "detections.csv", rows)
    facts.update({
        "n_rows": len(rows),
        "acoustic_file": Path(model.model_path).name,
        "n_classes": len(model.species_list),
        "seconds": round(time.time() - t0, 2),
    })
    del res, table, model
    gc.collect()  # the acoustic model is released before the range model is loaded
    return facts


def write_detections(path, rows):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=DETECTION_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def read_detections(path):
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    missing = [c for c in DETECTION_COLUMNS if rows and c not in rows[0]]
    if missing:
        raise ValueError(f"{Path(path).name}: missing columns {missing}")
    return rows


def summarise(rows, cfg):
    """Per class: n_keep (windows listed), n_windows (windows at or above count_conf), cmax, and
    E = the sum of the confidences at or above count_conf. Sorted by E, then cmax, then label."""
    table = {}
    for r in rows:
        c = float(r["confidence"])
        if c < cfg.keep_conf:
            continue
        s = table.setdefault(r["label"], {
            "label": r["label"], "scientific_name": r["scientific_name"], "common_name": r["common_name"],
            "taxon_group": r["taxon_group"], "n_keep": 0, "n_windows": 0, "cmax": 0.0, "E": 0.0,
        })
        s["n_keep"] += 1
        s["cmax"] = max(s["cmax"], c)
        if c >= cfg.count_conf:
            s["n_windows"] += 1
            s["E"] += c
    out = sorted(table.values(), key=lambda s: (-s["E"], -s["cmax"], s["label"]))
    for s in out:
        s["E"] = round(s["E"], 4)
    return out
