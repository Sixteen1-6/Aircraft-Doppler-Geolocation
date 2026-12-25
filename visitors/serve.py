#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["cryptography>=43", "imageio-ffmpeg>=0.5"]
# ///
"""The upload page on one computer, without GitHub: this computer searches.

    visitors/serve.py                      shows the website at http://localhost:8000/locate/
    visitors/serve.py --port 8080 --per-day 10 --data ~/flyover-data

It shows the same page as the website, but this computer is the mailbox (visitors/mailbox/) and searches too. Recordings
are searched one after the other, and at most --per-day are taken each day. A recording is deleted as soon as its answer
is there. Only this computer can reach the page, unless --host says otherwise: it has no sign-in and no encryption of
its own, so put a tunnel or a web server with https in front of it before others use it.
"""
import argparse
import base64
import http.server
import json
import queue
import re
import secrets
import shutil
import sys
import threading
import time
import traceback
from datetime import date
from pathlib import Path

import job
import new_key

SITE = Path(__file__).resolve().parents[1] / "site"


class Office:
    """The mailbox and the search in one: takes recordings, and works through them one at a time."""

    def __init__(self, data, per_day):
        self.data, self.folder, self.per_day = data, data / "visitors", per_day
        self.answers = self.folder / "answers"
        self.answers.mkdir(parents=True, exist_ok=True)
        self.key = new_key.load_or_make(self.folder / "private.pem")
        self.public = new_key.public_half(self.key)
        self.sending, self.known, self.lock = {}, {}, threading.Lock()   # pieces, and where each recording is, by name
        self.waiting, self.taken = queue.Queue(), {}
        threading.Thread(target=self.work, daemon=True).start()

    def left(self):
        return max(0, self.per_day - self.taken.get(date.today(), 0))

    def move(self, name, state, progress=b""):
        self.known[name] = dict(state=state, moved=time.monotonic(), progress=progress)

    def take(self, name, n, piece):
        """One piece of a locked recording. Returns what is wrong with it, as mailbox.js would say it, or None."""
        with self.lock:
            if name in self.known:
                return "sent"
            if name not in self.sending:
                if not self.left():
                    return "full"
                while len(self.sending) >= 3:                  # what somebody stopped sending
                    del self.sending[next(iter(self.sending))]
            self.sending.setdefault(name, {})[n] = piece

    def complete(self, name):
        """All pieces are there: puts the recording in line. Raises job.Refused."""
        with self.lock:
            pieces = self.sending.pop(name, None)
            if not pieces:
                return
            work = self.folder / f"work-{secrets.token_hex(8)}"
            if job.open_blob(b"".join(pieces[n] for n in sorted(pieces)), work, self.key) != name:
                shutil.rmtree(work)
                raise job.Refused("this is not a file that the page made")
            self.taken = {date.today(): self.per_day - self.left() + 1}
            self.move(name, "waiting")
        self.waiting.put((name, work))

    def state(self, name):
        if name in self.sending:
            return dict(state="sending")
        if not (at := self.known.get(name)):
            return None
        said = dict(state=at["state"], seconds=round(time.monotonic() - at["moved"]))
        if at["state"] == "waiting":
            said["ahead"] = [n for n, x in self.known.items() if x["state"] in ("waiting", "searching")].index(name)
        return said | (dict(progress=base64.b64encode(at["progress"]).decode()) if at["progress"] else {})

    def work(self):
        while True:
            name, work = self.waiting.get()
            print(f"searching {name}, {self.waiting.qsize()} more waiting", flush=True)
            self.move(name, "searching")
            how = "failed"
            try:
                box = job.run(work, self.data, lambda name, box: self.move(name, "searching", box))
                shutil.move(box, self.answers / f"{name}.bin")
                how = "done"
            except Exception:                  # one bad request must not stop the ones after it
                traceback.print_exc()
            finally:
                shutil.rmtree(work, ignore_errors=True)
                shutil.rmtree(self.data / "results" / name, ignore_errors=True)
                self.move(name, how)
                print(f"{how} {name}", flush=True)


class Page(http.server.SimpleHTTPRequestHandler):
    office = None                              # set by main()

    def answer(self, code, body=b"", kind="application/octet-stream"):
        if isinstance(body, dict):
            body, kind = json.dumps(body).encode(), "application/json"
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def api(self):
        """What comes after api/: (name, piece), or (None, None)."""
        m = re.fullmatch(r"/locate/api/([0-9a-f]{20})(?:/(\d{1,2}))?", self.path)
        return m.groups() if m else (None, None)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/locate/setup.json":
            return self.answer(200, dict(mailbox="api", answers="api/answers", here=True, birds=True,
                                         key=self.office.public))
        if path == "/locate/api/":
            return self.answer(200, dict(perDay=self.office.per_day, left=self.office.left()))
        if m := re.fullmatch(r"/locate/api/answers/([0-9a-f]{20})\.bin", path):
            found = self.office.answers / f"{m[1]}.bin"
            return self.answer(200, found.read_bytes()) if found.exists() else self.answer(404)
        if (name := self.api()[0]):
            said = self.office.state(name)
            return self.answer(200, said) if said else self.answer(404, dict(why="unknown"))
        return super().do_GET()

    def do_PUT(self):
        (name, piece), size = self.api(), self.headers.get("Content-Length", "")
        if not piece or not size.isdigit() or int(size) > 1 << 20 or int(piece) << 20 > job.BIGGEST:
            self.close_connection = True
            return self.answer(413, dict(why="large"))
        wrong = self.office.take(name, int(piece), self.rfile.read(int(size)))
        return self.answer(409, dict(why=wrong)) if wrong else self.answer(200, {})

    def do_POST(self):
        name, piece = self.api()
        if not name or piece:
            return self.answer(404, dict(why="unknown"))
        try:
            self.office.complete(name)
        except job.Refused as e:
            return self.answer(400, dict(why="refused", words=str(e)))
        said = self.office.state(name)
        return self.answer(200, said) if said else self.answer(404, dict(why="unknown"))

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
