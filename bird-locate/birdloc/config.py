"""Every constant of the method, in one frozen place.

The SHA-256 of this configuration is written into every result. `run-cases` always uses the defaults;
`locate --dev-override key=value` changes a value for development and marks the result `config_modified`.
These are uncalibrated defaults (README.md, "Method").
"""
from __future__ import annotations

import dataclasses
import hashlib
import json


@dataclasses.dataclass(frozen=True)
class Config:
    version: str = "0.1"

    # identify
    acoustic_model: str = "acoustic/3.0/onnx"
    window_s: float = 3.0            # window length; windows do not overlap
    overlap_s: float = 0.0
    keep_conf: float = 0.10          # a class is listed in a window from this confidence
    count_conf: float = 0.25         # ... and counts as evidence from this confidence
    top_k: int | None = None         # None = every class above keep_conf
    sensitivity: float = 1.0         # the identifier's default
    bandpass_hz: tuple = (0, 15000)  # the identifier's default, i.e. no band-pass

    # which classes are scored, and trust
    scored_groups: tuple = ("Aves",)
    q_max: float = 0.95              # trust q = q_max * E / (E + E0)
    e0_floor: float = 1.0            # E0 = max(e0_floor, largest E among detected birds not expected anywhere)
    accept_fraction: float = 0.5     # accepted when E >= accept_fraction * E0

    # range
    geo_model: str = "geo/3.0/onnx"
    rbar_min: float = 1e-4           # mean range below this: "not expected anywhere in the search area"
    range_gain: float = 2.0          # soft mask rt = min(1, range_gain * r)
    in_range: float = 0.5            # rt at or above this counts as "in range" (conflict check, q bands)

    # posterior
    rho: float = 0.1                 # alpha = 1 / (1 + rho * (S_q - 1))
    tie_decimals: int = 6            # log density is rounded to this many decimals to form tie groups
    region_levels: tuple = (0.5, 0.9)

    # grid
    grid_step_deg: float = 0.25
    lattice: int = 5                 # lattice x lattice sample points per cell for the land fraction
    outline_file: str = "conus_cb2023_20m.geojson"
    earth_radius_km: float = 6371.0088

    # verdict
    max_region_share: float = 0.5    # 90 % region above this share of CONUS: no usable bird cue
    min_species: int = 2
    conflict_sigmas: float = 2.0

    # date-unknown mode
    n_weeks: int = 48
    max_week_set: int = 24           # 90 % week set above this many weeks: no usable date cue

    # grading
    cluster_km: float = 200.0
    snap_flag_km: float = 50.0
    max_exact_clusters: int = 8
    n_permutations: int = 9999
    permutation_seed: int = 20261128

    # resources
    geo_threads: int = 4
    geo_batch: int = 1000
    identify_workers: int = 1

    def as_dict(self):
        return {k: (list(v) if isinstance(v, tuple) else v) for k, v in dataclasses.asdict(self).items()}

    def sha256(self):
        text = json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()

    def with_overrides(self, pairs):
        """pairs: ["key=value", ...]; values are parsed as JSON. Development only."""
        changes = {}
        fields = {f.name: f for f in dataclasses.fields(self)}
        for pair in pairs or ():
            key, _, text = pair.partition("=")
            if key not in fields:
                raise ValueError(f"unknown config key: {key}")
            value = json.loads(text)
            if isinstance(getattr(self, key), tuple):
                value = tuple(value)
            changes[key] = value
        return dataclasses.replace(self, **changes)


DEFAULT = Config()
