"""Build the encrypted answer bundle, test-suite/sealed/answers.tar.age, from git objects.

Usage (from anywhere inside a full clone that still has the plaintext in its history):
    python test-suite/tools/seal.py                      # recipients from test-suite/sealed/recipients.txt
    python test-suite/tools/seal.py --recipients FILE    # or another age recipients file
    python test-suite/tools/seal.py --check              # only check that every blob in the manifest is present

Every row of test-suite/sealed/MANIFEST.tsv names a git blob (by its id) and the path it gets inside the bundle.
The blobs are read with `git cat-file`, packed into a tar archive in memory and piped straight into `age`, so no
plaintext answer file is ever written to disk. Only holders of the matching age identity can open the result:
    age -d -i ~/.config/age/flyover-answers.txt test-suite/sealed/answers.tar.age | tar -t
Needs `age` (https://age-encryption.org; `apt install age`, `brew install age`, `winget install FiloSottile.age`).
"""
import argparse
import io
import os
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
SEALED = os.path.join(HERE, "..", "sealed")
MTIME = 1_764_288_000  # fixed (2025-11-28 UTC) so the tar layer does not change between runs


def read_manifest(path):
    rows = []
    with open(path) as f:
        for line in f:
            if not line.strip() or line.startswith("#"):
                continue
            blob, kind, bundle_path, *_ = line.rstrip("\n").split("\t")
            rows.append((blob, kind, bundle_path))
    return rows


def blob_bytes(blob):
    return subprocess.run(["git", "cat-file", "blob", blob], cwd=HERE, capture_output=True, check=True).stdout


def real_recipients(path):
    with open(path) as f:
        keys = [ln.strip() for ln in f if ln.strip().startswith("age1")]
    return [k for k in keys if "PLACEHOLDER" not in k]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--manifest", default=os.path.join(SEALED, "MANIFEST.tsv"))
    ap.add_argument("--recipients", default=os.path.join(SEALED, "recipients.txt"))
    ap.add_argument("--out", default=os.path.join(SEALED, "answers.tar.age"))
    ap.add_argument("--check", action="store_true", help="only check that every manifest blob is in this clone")
    a = ap.parse_args()

    rows = read_manifest(a.manifest)
    missing = [b for b, _, _ in rows
               if subprocess.run(["git", "cat-file", "-e", f"{b}^{{blob}}"], cwd=HERE).returncode != 0]
    if missing:
        sys.exit(f"{len(missing)} of {len(rows)} manifest blobs are not in this clone "
                 "(fetch every branch, or use a clone made before any history rewrite)")
    if a.check:
        print(f"all {len(rows)} manifest blobs present")
        return
    if not real_recipients(a.recipients):
        sys.exit(f"no age public key in {a.recipients}: replace the placeholder line with your age1... key")

    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        for blob, _kind, bundle_path in sorted(rows, key=lambda r: r[2]):
            data = blob_bytes(blob)
            info = tarfile.TarInfo(bundle_path)
            info.size, info.mtime, info.mode = len(data), MTIME, 0o644
            tf.addfile(info, io.BytesIO(data))
    subprocess.run(["age", "-R", a.recipients, "-o", a.out], input=buf.getvalue(), check=True)
    print(f"sealed {len(rows)} files into {os.path.relpath(a.out)}")


if __name__ == "__main__":
    main()
