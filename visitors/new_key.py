#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""Makes the pair of keys that visitors' recordings are locked with. Whoever owns the repository runs this once.

    visitors/new_key.py OWNER/REPOSITORY

The private half goes straight into the repository's secret LOCATE_KEY, through GitHub's own `gh`, and is not kept or
shown anywhere. The public half goes into site/locate/setup.json; commit that file. It also makes the label "locate",
which starts a request. Running it again makes a new pair: requests that were locked with the old one can't be opened
any more.
"""
import base64
import json
import re
import subprocess
import sys
from pathlib import Path

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from gate import LABEL

SETUP = Path(__file__).resolve().parents[1] / "site" / "locate" / "setup.json"


def make():
    """A new private key, as PEM."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    return key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                             serialization.NoEncryption())


def public_half(pem):
    """The public key of a private one, as a browser reads it (JWK)."""
    n = serialization.load_pem_private_key(pem, None).public_key().public_numbers()

    def text(x):
        return base64.urlsafe_b64encode(x.to_bytes((x.bit_length() + 7) // 8, "big")).decode().rstrip("=")
    return dict(kty="RSA", n=text(n.n), e=text(n.e), alg="RSA-OAEP-256", ext=True, key_ops=["encrypt"])


def load_or_make(path):
    """The private key in a file, made on first use (serve.py)."""
    if not path.exists():
        path.touch(mode=0o600)
        path.write_bytes(make())
    return path.read_bytes()


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[\w.-]+/[\w.-]+", sys.argv[1]):
        sys.exit(__doc__)
    repo, pem = sys.argv[1], make()
    if subprocess.run(["gh", "secret", "set", "LOCATE_KEY", "--repo", repo], input=pem).returncode:
        sys.exit("new_key: gh could not store the secret, so nothing was changed")
    SETUP.write_text(json.dumps(dict(send="github", repo=repo, key=public_half(pem))) + "\n")
    if subprocess.run(["gh", "label", "create", LABEL, "--repo", repo, "--force", "--color", "2456d6",
                       "--description", "Search for the place of this recording now"]).returncode:
        print(f'gh could not make the label. Make one called "{LABEL}" yourself, under Issues, Labels.')
    print(f"The secret LOCATE_KEY of {repo} is set. Commit {SETUP.name} to open the page.")


if __name__ == "__main__":
    main()
