"""P(species occurs | lat, lon, week) from the range model, batched through onnxruntime.

Only the columns of the species asked for are kept: a batch of 1,000 points gives 1,000 x 14,082 float32
(56 MB), from which the wanted columns are copied before the batch is dropped.
"""
from __future__ import annotations

import importlib.metadata
import re
import time
from pathlib import Path

import numpy as np

from birdloc import paths
from birdloc.identify import split_label


def versions():
    out = {}
    for name in ("birdnet", "onnxruntime"):
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
    return out


def load_labels(cfg, allow_download=False):
    """(labels, model_path): the range model's class labels in output order, and the ONNX file."""
    paths.set_model_env(allow_download)
    import birdnet  # lazy, after the model folder is set

    _, version, backend = cfg.geo_model.split("/")
    geo = birdnet.load("geo", version, backend)
    return [str(x) for x in geo.species_list], Path(geo.model_path)


def join(labels, geo_labels):
    """For each acoustic label: (column, how) with how = exact | scientific_name | none.

    An exact label match is used first; otherwise the scientific name, when exactly one range class has it.
    """
    exact = {lab: i for i, lab in enumerate(geo_labels)}
    by_sci = {}
    for i, lab in enumerate(geo_labels):
        by_sci.setdefault(split_label(lab)[0], []).append(i)
    out = []
    for lab in labels:
        if lab in exact:
            out.append((exact[lab], "exact"))
            continue
        hits = by_sci.get(split_label(lab)[0], [])
        out.append((hits[0], "scientific_name") if len(hits) == 1 else (None, "none"))
    return out


def _session(model_path, n_labels, cfg):
    import onnxruntime as ort  # lazy

    opts = ort.SessionOptions()
    opts.intra_op_num_threads = cfg.geo_threads
    opts.inter_op_num_threads = 1
    opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    sess = ort.InferenceSession(str(model_path), sess_options=opts, providers=["CPUExecutionProvider"])
    inputs, outputs = sess.get_inputs(), sess.get_outputs()
    if [i.name for i in inputs] != ["input"] or [o.name for o in outputs] != ["probabilities"]:
        raise RuntimeError("range model: expected input 'input' and output 'probabilities'")
    width = outputs[0].shape[-1]
    if width != n_labels:
        raise RuntimeError(f"range model: output width {width} does not match {n_labels} labels")
    return sess


def _run(sess, lat, lon, weeks, cols, cfg):
    out = np.empty((len(weeks), lat.size, len(cols)), dtype=np.float32)
    pts = np.empty((lat.size, 3), dtype=np.float32)
    pts[:, 0] = lat
    pts[:, 1] = lon
    for k, week in enumerate(weeks):
        pts[:, 2] = week
        for a in range(0, lat.size, cfg.geo_batch):
            batch = sess.run(None, {"input": pts[a:a + cfg.geo_batch]})[0]
            out[k, a:a + cfg.geo_batch] = batch[:, cols]
            del batch
    return out


def at_points(lat, lon, weeks, cols, cfg, model_path, n_labels):
    """Range scores at arbitrary points: float32 (len(weeks), len(lat), len(cols)). No cache."""
    sess = _session(model_path, n_labels, cfg)
    return _run(sess, np.asarray(lat, dtype=np.float32), np.asarray(lon, dtype=np.float32), list(weeks),
                list(cols), cfg)


def compute(grid, cols, weeks, cfg, model_path, n_labels, use_cache=None):
    """(array, stats): float32 (len(weeks), n_cells, len(cols)) of range scores at the grid's evaluation points.

    Columns are cached on disk, one small .npy per class, only when all 48 weeks are asked for (date unknown).
    The cache folder name carries the model hash, the grid and the dtype, so a change in any of them cannot
    silently reuse old values.
    """
    weeks = list(weeks)
    cols = list(cols)
    out = np.empty((len(weeks), grid.n_cells, len(cols)), dtype=np.float32)
    if not cols:
        return out, {"points": 0, "cached_columns": 0, "seconds": 0.0}
    t0 = time.time()
    all_weeks = weeks == list(range(1, cfg.n_weeks + 1))
    use_cache = all_weeks if use_cache is None else (use_cache and all_weeks)
    folder = None
    todo = list(range(len(cols)))
    if use_cache:
        m = re.search(r"-([0-9a-f]{12})\.onnx$", Path(model_path).name)
        tag = m.group(1) if m else "unknown"
        folder = paths.cache_dir() / (f"geo-{tag}_step{grid.step:g}_lat{grid.lattice}_{grid.outline_sha256[:12]}"
                                      f"_w{cfg.n_weeks}_float32")
        folder.mkdir(parents=True, exist_ok=True)
        todo = []
        for k, col in enumerate(cols):
            f = folder / f"col{col:05d}.npy"
            if f.exists():
                arr = np.load(f)
                if arr.shape == (len(weeks), grid.n_cells) and arr.dtype == np.float32:
                    out[:, :, k] = arr
                    continue
            todo.append(k)
    if todo:
        sess = _session(model_path, n_labels, cfg)
        fresh = _run(sess, grid.lat.astype(np.float32), grid.lon.astype(np.float32), weeks,
                     [cols[k] for k in todo], cfg)
        del sess
        for j, k in enumerate(todo):
            out[:, :, k] = fresh[:, :, j]
            if folder is not None:
                np.save(folder / f"col{cols[k]:05d}.npy", fresh[:, :, j])
    stats = {"points": len(weeks) * grid.n_cells if todo else 0, "cached_columns": len(cols) - len(todo),
             "seconds": round(time.time() - t0, 2)}
    return out, stats
