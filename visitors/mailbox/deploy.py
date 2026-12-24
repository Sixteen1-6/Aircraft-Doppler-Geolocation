#!/usr/bin/env python3
"""Puts the mailbox on Cloudflare, and says its address. .github/workflows/mailbox.yml runs this.

It needs CLOUDFLARE_API_TOKEN (may edit Workers) and MAILBOX_TOKEN (may start this repository's workflows). Only the
program named in wrangler.json is made or changed. If the account has another program of that name, this stops and
touches nothing.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "wrangler.json").read_text())


def api(method, path, body=None):
    """One call to Cloudflare. Returns its result, or None if there is nothing at that path."""
    r = urllib.request.Request(f"https://api.cloudflare.com/client/v4/{path}", method=method,
                               data=None if body is None else json.dumps(body).encode(),
                               headers={"Authorization": f"Bearer {os.environ['CLOUDFLARE_API_TOKEN'].strip()}",
                                        "Content-Type": "application/json", "User-Agent": "doppler-mailbox"})
    try:
        with urllib.request.urlopen(r, timeout=60) as r:
            return json.load(r)["result"]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        said = e.read().decode(errors="replace")
        codes = ", ".join(re.findall(r'"message":\s*"([^"]{1,200})"', said)) or f"HTTP {e.code}"
        sys.exit(f"mailbox: Cloudflare refused {method} {re.sub(r'[0-9a-f]{32}', 'ACCOUNT', path)}: {codes}")


def account():
    """The account that the token belongs to. This log is public, so it names none."""
    if known := os.environ.get("CLOUDFLARE_ACCOUNT_ID", "").strip():
        return known
    ids = [a["id"] for a in api("GET", "accounts?per_page=50") or []]
    if len(ids) != 1:
        sys.exit(f"mailbox: the token opens {len(ids)} Cloudflare accounts, and this needs one. Make a token for a "
                 "single account, or save the account's ID as the secret CLOUDFLARE_ACCOUNT_ID")
    return ids[0]


def ours(settings):
    """Is the program that is already there an earlier version of this one?"""
    have = {b["name"]: b for b in settings.get("bindings", [])}
    return (have.get("MAILBOX", {}).get("class_name") == "Mailbox"
            and have.get("REPO", {}).get("text") == CONFIG["vars"]["REPO"])


def subdomain(who):
    """The account's part of the address. An account without any program doesn't have one yet."""
    path = f"accounts/{who}/workers/subdomain"
    if (have := api("GET", path)) and have.get("subdomain"):
        return have["subdomain"]
    return api("PUT", path, dict(subdomain=f"doppler-{who[:8]}"))["subdomain"]


def main():
    who, name = account(), CONFIG["name"]
    there = api("GET", f"accounts/{who}/workers/scripts/{name}/settings")
    if there and not ours(there):
        sys.exit(f"mailbox: this Cloudflare account already has another program named {name}. Nothing was changed")
    address = f"https://{name}.{subdomain(who)}.workers.dev"
    with tempfile.TemporaryDirectory() as t:
        secret = Path(t) / "secrets.json"
        secret.write_text(json.dumps(dict(MAILBOX_TOKEN=os.environ["MAILBOX_TOKEN"].strip())))
        ref = os.environ.get("GITHUB_REF_NAME", CONFIG["vars"]["REF"])
        r = subprocess.run(["npx", "wrangler", "deploy", "--secrets-file", str(secret), "--var", f"REF:{ref}"],
                           cwd=HERE, env=os.environ | dict(CLOUDFLARE_ACCOUNT_ID=who, WRANGLER_SEND_METRICS="false",
                                                 WRANGLER_HIDE_BANNER="true"),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if r.returncode:
        sys.exit(f"mailbox: wrangler couldn't put it there\n{r.stdout.replace(who, 'ACCOUNT')[-3000:]}")
    print(f"The mailbox is at {address}")


if __name__ == "__main__":
    main()
