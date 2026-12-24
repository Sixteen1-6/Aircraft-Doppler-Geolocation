#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43"]
# ///
"""The upload page on one computer, without GitHub: this computer searches.

    visitors/serve.py                      shows the website at http://localhost:8000/locate/
    visitors/serve.py --port 8080 --per-day 10 --data ~/flyover-data

It shows the same page as the website, but the page sends the locked recording here instead of to GitHub. Recordings
are searched one after the other, and at most --per-day are taken each day. A recording is deleted as soon as its answer
is there. Only this computer can reach the page, unless --host says otherwise: it has no sign-in and no encryption of
its own, so put a tunnel or a web server with https in front of it before others use it.
"""
import argparse
import http.server
import json
import queue
import re
import secrets
import shutil
import sys
import threading
import traceback
from datetime import date
from pathlib import Path

import job
import new_key

SITE = Path(__file__).resolve().parents[1] / "site"


class Office:
    """Takes requests, and works through them one at a time."""

    def __init__(self, data, per_day):
        self.data, self.folder, self.per_day = data, data / "visitors", per_day
        self.answers = self.folder / "answers"
        self.answers.mkdir(parents=True, exist_ok=True)
        self.key = new_key.load_or_make(self.folder / "private.pem")
        self.public = new_key.public_half(self.key)
        self.waiting, self.taken, self.lock = queue.Queue(), {}, threading.Lock()
        threading.Thread(target=self.work, daemon=True).start()

    def take(self, blob):
        """Puts a locked recording in the queue. Raises job.Refused."""
        with self.lock:
            today = date.today()
            if self.taken.get(today, 0) >= self.per_day:
                raise job.Refused(f"today's {self.per_day} recordings have been taken already. Come back tomorrow")
            work = self.folder / f"work-{secrets.token_hex(8)}"
            name = job.open_blob(blob, work, self.key)
            self.taken = {today: self.taken.get(today, 0) + 1}
        self.waiting.put((name, work))
        return name

    def work(self):
        while True:
            name, work = self.waiting.get()
            print(f"searching {name}, {self.waiting.qsize()} more waiting", flush=True)
            try:
                shutil.move(job.run(work, self.data), self.answers / f"{name}.bin")
                print(f"answered {name}", flush=True)
            except Exception:                  # one bad request must not stop the ones after it
                traceback.print_exc()
            finally:
                shutil.rmtree(work, ignore_errors=True)
                shutil.rmtree(self.data / "results" / name, ignore_errors=True)


class Page(http.server.SimpleHTTPRequestHandler):
    office = None                              # set by main()

    def answer(self, code, body=b"", kind="text/plain; charset=utf-8"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/locate/setup.json":
            return self.answer(200, json.dumps(dict(send="here", key=self.office.public)).encode(), "application/json")
        if m := re.fullmatch(r"/locate/api/answers/([0-9a-f]{20})\.bin", path):
            found = self.office.answers / f"{m[1]}.bin"
            if not found.exists():
                return self.answer(404)
            return self.answer(200, found.read_bytes(), "application/octet-stream")
        return super().do_GET()

    def do_POST(self):
        size = self.headers.get("Content-Length", "")
        if self.path != "/locate/api/requests":
            return self.answer(404)
        if not size.isdigit() or int(size) > job.BIGGEST:
            self.close_connection = True
            return self.answer(413, b"it is too large")
        try:
            name = self.office.take(self.rfile.read(int(size)))
        except job.Refused as e:
            return self.answer(400, str(e).encode())
        return self.answer(202, name.encode())

    def log_message(self, *_):                 # what is asked for is nobody's business
        pass


def server(host, port, data, per_day):
    page = type("Page", (Page,), {"office": Office(data, per_day)})
    return http.server.ThreadingHTTPServer((host, port), lambda *a: page(*a, directory=str(SITE)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--per-day", type=int, default=4)
    ap.add_argument("--data", type=Path, default=Path.home() / "flyover-data")
    a = ap.parse_args()
    if not (job.REPO / "flyby").is_dir():
        sys.exit("serve: this copy of the program has no flyby/ folder, the search that this page needs")
    s = server(a.host, a.port, a.data.expanduser().resolve(), a.per_day)
    print(f"The page is at http://{a.host}:{a.port}/locate/  (Ctrl+C stops it)", flush=True)
    try:
        s.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
