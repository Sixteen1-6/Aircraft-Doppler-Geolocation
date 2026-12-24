#!/usr/bin/env python3
"""Make the public copy of this repository: the current files, without its history or what isn't ours to publish.

    python scripts/make_public.py DEST        DEST: a new or empty folder, or a git checkout whose files are replaced

Left out: other people's recordings, everything made from the volunteers' test clips (their microphones stood at their
homes), the blind tests and internal notes. In a Markdown page, a line that ends in <!-- private --> is dropped, and so
is everything from a line <!-- private: start --> to a line <!-- private: end -->; a link to a page that is left out
becomes plain text. The copy is then checked: no audio, no Git LFS pointer, no test clip's run, no personal path or
address, no dead link between its pages. Any problem stops with exit 1 and a list. It never commits or pushes.
"""
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = re.compile(r"^<!-- private: start -->\n.*?^<!-- private: end -->\n|^[^\n]*<!-- private -->[ \t]*\n",
                     re.M | re.S)
OUT = (
    r"audio/.*\.(webm|wav)$",                                    # colsto's recording, a private recording
    r"test-suite/",                                              # the volunteers' clips and the blind tests on them
    r"walkthrough/oyster_bay/us/recordings/(TS|blind)",          # fly-overs measured in those clips
    r"docs/history/(handoff/|REPO_MAP_2026-11\.md$)",            # internal notes, and where answers once were
    r"seismic-enf/results/.*\.npz$",                             # kept in Git LFS, which the public copy has not
    r"REPO_MAP\.md$",                                            # how the private repository keeps its answers
    r"scripts/make_public\.py$",
)
TEXT = {".md", ".py", ".sh", ".json", ".toml", ".yml", ".txt", ".html", ".css", ".js", ".csv", ".tsv", ".log",
        ".cfg", ""}
FORBIDDEN = {
    "a personal path": re.compile(r"C:\\+Users\\+(?!<|you|name)|/Users/(?!<|you|name)\w|/home/(?!user/|<|you|name)\w"),
    # but not in a licence's copyright line, which has to stay as its author wrote it
    "an email address": re.compile(r"^(?!Copyright \(C\) ).*?\b[\w.+-]+@(gmail|umich|outlook|yahoo|icloud)\.\w+", re.M),
    "an LFS pointer": re.compile(r"\Aversion https://git-lfs\.github\.com/spec"),
    "an answer key": re.compile(r'"TS\d\d"\s*:\s*\{[^}]*"(lat|site)"'),
}
LINK = re.compile(r"\[([^\]]*)\]\(([^)\s]+)\)")


def files():
    names = subprocess.run(["git", "ls-files", "-z"], cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [n for n in names.split("\0") if n and not any(re.match(p, n) for p in OUT)]


def local(page, target):
    """The file or folder a page's link leads to, or None for an address or a place on the same page."""
    to = target.split("#")[0]
    return None if not to or re.match(r"[a-z]+:", to) else (page.parent / to).resolve()


def public_text(page, text, kept):
    """A Markdown page for the public copy: private lines out, links to pages that stay private as plain text."""
    def link(m):
        to = local(page, m.group(2))
        gone = to is not None and to.exists() and to not in kept and not any(to in k.parents for k in kept)
        return m.group(1) if gone else m.group(0)
    return LINK.sub(link, PRIVATE.sub("", text))


def problems(dest, names):
    kept = {(dest / n).resolve() for n in names}
    for n in names:
        p = dest / n
        if p.suffix.lower() in {".flac", ".wav", ".webm", ".mp3", ".m4a", ".ogg"}:
            yield f"{n}: a recording"
        if p.suffix.lower() not in TEXT:
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        for what, pattern in FORBIDDEN.items():
            if "/tests/" in n:                                   # made-up keys and paths
                continue
            if m := pattern.search(text):
                yield f"{n}: {what}: {m.group(0)[:60]!r}"
        if p.suffix == ".md":
            for _, target in LINK.findall(text):
                t = local(p, target)
                if t is not None and t not in kept and not any(t in k.parents for k in kept):
                    yield f"{n}: dead link to {target}"


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    dest = Path(sys.argv[1]).resolve()
    if dest == REPO or REPO in dest.parents:
        sys.exit("make_public: DEST must be outside this repository")
    dest.mkdir(parents=True, exist_ok=True)
    old = [p for p in dest.iterdir() if p.name != ".git"]
    if old and not (dest / ".git").exists():
        sys.exit(f"make_public: {dest} isn't empty and isn't a git checkout")
    for p in old:
        shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    names = files()
    kept = {(REPO / n).resolve() for n in names}
    for n in names:
        to = dest / n
        to.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO / n, to)
        if to.suffix == ".md":
            to.write_text(public_text(REPO / n, to.read_text(encoding="utf-8"), kept), encoding="utf-8")
    found = list(problems(dest, names))
    print(f"{len(names)} files in {dest}")
    if found:
        sys.exit("\n".join(["make_public: not ready to publish:", *found]))
    print("checks passed: no recordings, no test clips, no personal details, no dead links")


if __name__ == "__main__":
    main()
