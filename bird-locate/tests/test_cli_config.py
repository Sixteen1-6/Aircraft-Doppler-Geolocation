"""The command line and the frozen configuration."""
from __future__ import annotations

import dataclasses
import subprocess
import sys

import pytest

from birdloc import cli
from birdloc.config import DEFAULT, Config
from birdloc.paths import PROJECT_DIR


def _python(code):
    return subprocess.run([sys.executable, "-c", code], cwd=PROJECT_DIR, capture_output=True, text=True, check=False)


def test_config_is_frozen_and_hashed():
    with pytest.raises(dataclasses.FrozenInstanceError):
        DEFAULT.rho = 0.2
    assert len(DEFAULT.sha256()) == 64 and DEFAULT.sha256() == Config().sha256()
    changed = DEFAULT.with_overrides(["rho=0.2", "region_levels=[0.5, 0.8]", "top_k=5"])
    assert (changed.rho, changed.region_levels, changed.top_k) == (0.2, (0.5, 0.8), 5)
    assert changed.sha256() != DEFAULT.sha256() and DEFAULT.rho == 0.1
    with pytest.raises(ValueError):
        DEFAULT.with_overrides(["no_such_key=1"])


def test_the_constants_of_v01():
    c = DEFAULT
    assert (c.window_s, c.overlap_s, c.keep_conf, c.count_conf, c.top_k) == (3.0, 0.0, 0.10, 0.25, None)
    assert (c.q_max, c.e0_floor, c.accept_fraction, c.scored_groups) == (0.95, 1.0, 0.5, ("Aves",))
    assert (c.rbar_min, c.range_gain, c.in_range, c.rho, c.tie_decimals) == (1e-4, 2.0, 0.5, 0.1, 6)
    assert (c.grid_step_deg, c.lattice, c.region_levels) == (0.25, 5, (0.5, 0.9))
    assert (c.max_region_share, c.min_species, c.n_weeks, c.max_week_set) == (0.5, 2, 48, 24)
    assert (c.cluster_km, c.snap_flag_km, c.max_exact_clusters, c.n_permutations) == (200.0, 50.0, 8, 9999)
    assert (c.geo_threads, c.geo_batch, c.identify_workers) == (4, 1000, 1)


def test_usage_errors_exit_2(capsys):
    for argv in ([], ["locate", "x.wav"], ["locate", "x.wav", "--date", "2026-09-08", "--no-date"],
                 ["locate", "x.wav", "--date", "8 Sept"], ["grade", "run"], ["no-such-command"]):
        with pytest.raises(SystemExit) as exc:
            cli.main(argv)
        assert exc.value.code == 2, argv
    capsys.readouterr()


def test_locate_takes_no_place():
    """The locator's arguments: an audio file, a date or --no-date, and output options. Nothing about a place."""
    parser = cli.build_parser()
    sub = next(a for a in parser._actions if a.dest == "cmd").choices["locate"]
    options = {o for a in sub._actions for o in a.option_strings}
    assert options == {"-h", "--help", "--date", "--no-date", "--range", "--detections", "--out", "--no-map",
                       "--allow-download", "--dev-override", "--workers"}
    assert next(a for a in sub._actions if a.dest == "range").choices == ("geomodel", "gbif")   # a source, not a place
    run_cases = next(a for a in parser._actions if a.dest == "cmd").choices["run-cases"]
    assert "--dev-override" not in {o for a in run_cases._actions for o in a.option_strings}


def test_a_missing_audio_file_is_a_failed_result(tmp_path, capsys):
    code = cli.main(["locate", str(tmp_path / "nothing.wav"), "--date", "2026-09-08", "--out", str(tmp_path / "o")])
    assert code == 1
    text = (tmp_path / "o" / "result.json").read_text(encoding="utf-8")
    assert '"status": "failed"' in text and "FileNotFoundError: no such audio file: nothing.wav" in text
    capsys.readouterr()


def test_config_command(capsys):
    assert cli.main(["config"]) == 0
    assert DEFAULT.sha256() in capsys.readouterr().out


def test_importing_the_cli_does_not_load_the_models():
    done = _python("import sys, birdloc.cli, birdloc.cases, birdloc.grade, birdloc.pipeline, birdloc.report;"
                   "print([m for m in ('birdnet', 'onnxruntime', 'matplotlib', 'soundfile') if m in sys.modules])")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == "[]"


def test_help_runs_without_the_models():
    done = subprocess.run([sys.executable, "-m", "birdloc", "--help"], cwd=PROJECT_DIR, capture_output=True,
                          text=True, check=False)
    assert done.returncode == 0 and "locate" in done.stdout and "grade-cases" in done.stdout
