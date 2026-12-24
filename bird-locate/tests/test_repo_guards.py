"""Rules of the repository and of the blind protocol, checked on the committed files."""
from __future__ import annotations

import ast
import re
import subprocess
from pathlib import Path

import pytest

from birdloc.paths import PACKAGE_DIR, PROJECT_DIR

AUDIO_EXT = {".wav", ".mp3", ".flac", ".m4a", ".ogg", ".opus", ".webm", ".mp4", ".aac"}
SOURCES = sorted(PACKAGE_DIR.glob("*.py"))


def _tracked():
    done = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard", "--", "."],
                          cwd=PROJECT_DIR, capture_output=True, text=True, check=False)
    if done.returncode != 0:
        pytest.skip("not inside a git checkout")
    return [PROJECT_DIR / line for line in done.stdout.splitlines() if (PROJECT_DIR / line).is_file()]


def test_no_machine_paths_audio_or_gradings_in_the_tree():
    files = _tracked()
    assert len(files) > 20
    # any drive path (not only one under Users), and the usual POSIX home folders; "https://" is not a drive
    machine = re.compile(r"Users\\|/Users/|/home/|(?<![A-Za-z0-9])[A-Za-z]:[\\/]")
    for f in files:
        assert f.suffix.lower() not in AUDIO_EXT, f.name
        assert f.suffix.lower() not in (".npz", ".npy", ".onnx", ".tflite"), f.name
        assert f.name not in ("GRADED.md", "answer_key.json"), f.name
        assert not {"work", "dist"} & set(f.relative_to(PROJECT_DIR).parts), f
        if f.suffix.lower() == ".png" or f.name == Path(__file__).name:
            continue
        hit = machine.search(f.read_text(encoding="utf-8"))
        assert hit is None, f"{f.relative_to(PROJECT_DIR)}: machine path {hit.group(0)!r}"


def test_frozen_tables_are_small_text_with_provenance():
    data = PROJECT_DIR / "tests" / "data"
    files = [f for f in data.iterdir() if f.is_file()]
    assert sum(f.stat().st_size for f in files) <= 1_000_000
    for f in files:
        assert f.stat().st_size <= 400_000, f.name
        assert f.suffix in (".csv", ".md", ".py"), f.name
        assert b"\r\n" not in f.read_bytes() or f.suffix != ".csv", f.name
    provenance = "".join(f.read_text(encoding="utf-8") for f in sorted(data.glob("PROVENANCE*.md")))
    for f in files:
        if f.suffix == ".csv":
            assert f.name in provenance, f.name


def _imports(path):
    """(module-level imports, all imports) of a source file, as top-level package names."""
    tree = ast.parse(path.read_text(encoding="utf-8"))

    def names(nodes):
        out = set()
        for node in nodes:
            if isinstance(node, ast.Import):
                out |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                out.add(node.module.split(".")[0])
        return out

    return names(tree.body), names(ast.walk(tree))


def test_only_two_modules_touch_the_models_and_only_lazily():
    heavy = {"birdnet", "onnxruntime"}
    for path in SOURCES:
        top, anywhere = _imports(path)
        assert not heavy & top, f"{path.name} imports a model package at module level"
        assert not {"matplotlib", "soundfile", "pandas", "scipy"} & top, path.name
        assert "pandas" not in anywhere and "scipy" not in anywhere, path.name
        if path.name not in ("identify.py", "rangemodel.py"):
            assert not heavy & anywhere, f"{path.name} must not import the model packages"
    for name in ("grid.py", "score.py", "grade.py", "cases.py", "cli.py", "config.py", "paths.py", "net.py",
                 "gbif.py"):
        _, anywhere = _imports(PACKAGE_DIR / name)
        assert not {"matplotlib", "soundfile"} & anywhere, name


def test_only_the_grader_reads_the_truth():
    """The locator's side of the code never names the truth file or the grading module."""
    locator_side = ["identify.py", "rangemodel.py", "score.py", "pipeline.py", "report.py", "grid.py", "net.py",
                    "gbif.py", "config.py", "__init__.py", "__main__.py"]
    for name in locator_side:
        text = (PACKAGE_DIR / name).read_text(encoding="utf-8")
        for token in ("TRUTH_FILE", "truth.json", "read_truth", "birdloc.grade", "birdloc.cases"):
            assert token not in text, f"{name} mentions {token}"
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.ImportFrom) and node.module == "birdloc":
                assert not {"grade", "cases"} & {a.name for a in node.names}, f"{name} imports the grader"
    readers = [p.name for p in SOURCES if "read_truth(" in p.read_text(encoding="utf-8")]
    assert readers == ["grade.py"]
    cases_text = (PACKAGE_DIR / "cases.py").read_text(encoding="utf-8")
    assert "TRUTH_FILE" not in cases_text and "json.load" in cases_text      # it loads the manifest, not the truth
    # score.py does no file access at all
    score_tree = ast.parse((PACKAGE_DIR / "score.py").read_text(encoding="utf-8"))
    calls = {n.func.id for n in ast.walk(score_tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "open" not in calls and _imports(PACKAGE_DIR / "score.py")[1] == {"__future__", "math", "numpy"}


def test_text_files_are_opened_as_utf8():
    for path in [*SOURCES, *sorted((PROJECT_DIR / "tests").rglob("*.py"))]:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "open":
                mode = node.args[1].value if len(node.args) > 1 and isinstance(node.args[1], ast.Constant) else "r"
                if "b" not in mode:
                    assert any(k.arg == "encoding" for k in node.keywords), f"{path.name}:{node.lineno}"


def test_main_module_keeps_the_spawn_guard():
    text = (PACKAGE_DIR / "__main__.py").read_text(encoding="utf-8")
    assert 'if __name__ == "__main__":' in text


def test_line_endings_are_pinned_for_data_files():
    text = (PROJECT_DIR / ".gitattributes").read_text(encoding="utf-8")
    for pattern in ("*.csv", "*.json", "*.geojson"):
        assert re.search(rf"^{re.escape(pattern)} text eol=lf$", text, flags=re.M), pattern
