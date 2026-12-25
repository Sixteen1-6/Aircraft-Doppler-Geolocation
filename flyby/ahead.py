"""Gets the flights of a new date ready in a second process, while the first one still listens to the recording.

The flights of a date that was never asked for must be downloaded, read and sorted. That takes about as long as
listening to an hour of sound, so both are done at once. All that the second process leaves behind is the saved day that
flights.load() looks for. If it fails, load() does the work itself and says what is wrong. If the day isn't needed after
all, because no plane can be heard, the second process ends with the first one.
"""
import atexit
import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

from . import flights, ground


def start(data, date, cores):
    """The second process at work, or None if the day is there already."""
    return None if flights._is_made(data / "flyby" / date) else Ahead(data, date, cores)


class Ahead:
    """The second process, with the helpers that it starts: the download, and workers that read an archive. All of them
    end with the first process, however that ends."""

    def __init__(self, data, date, cores):
        from flyloc import adsb, packed

        self.writes_to = {data / "flyby", data / "flyby" / "ground" / "tiles", adsb.day_dir(date),
                          *(p.parent for p in packed._places(date))}
        self.process = subprocess.Popen(
            [sys.executable, "-m", "flyby.ahead", str(data.resolve()), date], cwd=Path(__file__).resolve().parents[1],
            env=os.environ | {"NUMBA_NUM_THREADS": str(cores)}, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            text=True, errors="replace", start_new_session=True)
        atexit.register(self.stop)

    def wait(self):
        """Until the flights are ready. Prints what the process says about them."""
        threading.Thread(target=self._end_helpers, daemon=True).start()
        for line in self.process.stdout:
            print(line, end="", flush=True)
        self.process.wait()
        self.stop()

    def stop(self):
        """Ends what is still at work, and removes the files it hasn't finished. Their names end with its number and one
        of these. A number alone would not do: it can be 10, and then October's archives have it in their names too."""
        atexit.unregister(self.stop)
        if self.process.returncode is None:            # so its number can't be another program's yet
            self._kill()
        with self.process:
            pass
        unfinished = re.compile(rf"\.{self.process.pid}(\.tmp|_pts\.tmp|_tmp\.npz|\.\d+\.part(\.aria2)?)$")
        for folder in self.writes_to:
            for path in folder.glob("*"):
                if unfinished.search(path.name):
                    shutil.rmtree(path, ignore_errors=True) if path.is_dir() else path.unlink(missing_ok=True)

    def _end_helpers(self):
        """Once the process is gone. If the system killed it, because memory ran out, they'd wait for it forever, and
        wait() for them, because they hold its output open."""
        self.process.wait()
        self._kill()

    def _kill(self):
        with contextlib.suppress(AttributeError, OSError):       # Windows has no such groups; or nobody is left
            os.killpg(self.process.pid, signal.SIGKILL)
        self.process.kill()


def _end_with_the_first():
    """Ends this process, and its download, once the one that began it is gone: then nobody holds the other end of the
    input any more."""
    os.read(0, 1)
    if hasattr(os, "killpg"):
        os.killpg(0, signal.SIGTERM)
    os._exit(1)


if __name__ == "__main__":
    threading.Thread(target=_end_with_the_first, daemon=True).start()
    folder = Path(sys.argv[1])
    try:
        flights.load(folder, sys.argv[2], ground.load(folder))
    except (OSError, RuntimeError, ValueError) as e:
        print(f"  the first try failed: {e}", flush=True)
