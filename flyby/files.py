"""Several files from one phone or recorder, left in one place, as one recording with holes.

Nobody may know when a recording began, and to find that out costs as much as a plane or two are worth. So several
recordings of one place are hardly better than the best one of them, as long as each has a start of its own to be found.
But the time between files from one device is known even if its clock is wrong: their names, or what the device wrote
into them, say when each began. Then only one start is unknown for all of them.
"""
import datetime as dt
import re
import subprocess

import numpy as np

from . import listen

SHORTEST = 30.0                # s: a shorter piece isn't listened to, because a plane takes longer to pass
DAY = 86_400.0                 # s that all files must lie in: the flights of one day are searched, not of several
FOLLOWS = 10.0                 # s: a file that begins so soon after another one ended goes on with it. Recorders lose a
# moment in between, and a plane that passes just then may only be found if both are listened to in one piece
OVERLAP = 5.0                  # s: two that follow each other may seem to overlap by so much, because names have whole
# seconds, and the clock that counts a recorder's samples isn't quite the one that tells the time
TIME = re.compile(r"(?<!\d)(20\d\d)[-_.]?(\d\d)[-_.]?(\d\d)[-_. T]{0,3}"      # a date, and the time of day to
                  r"(\d\d)[-_.:h]?(\d\d)[-_.:m]?(\d\d)(?:\d{3})?"               # the second or the millisecond, but
                  r"(?!\d|\s?[ap]\.?m\b)", re.I)                               # not 03.30.00 PM


def _time(text):
    """The first date with a time in a text, such as 20240406_153000 or 2024-04-06T15:30:00.000000Z, or None."""
    for m in TIME.finditer(text):
        try:
            return dt.datetime(*map(int, m.groups()))
        except ValueError:                             # it only looks like one
            pass


def _said(path):
    """What the device wrote into the file about itself: {name: text}."""
    r = subprocess.run([listen.ffmpeg(), "-v", "error", "-i", str(path), "-map_metadata", "0", "-f", "ffmetadata", "-"],
                       stdin=subprocess.DEVNULL, capture_output=True)
    lines = r.stdout.decode(errors="replace").splitlines()
    return {k.lower(): v for k, _, v in (line.partition("=") for line in lines if not line.startswith((";", "[")))}


def _inside(path, length):
    """When a file began, as its device wrote it into the file, or None. length: of the file, s."""
    said = _said(path)
    written = said.get("creation_time", "")
    when = _time(written) or _time(f"{said.get('date')} {written}")        # field recorders write the date by itself
    # Android writes down when the recording ended, an iPhone when it began
    return when - dt.timedelta(seconds=length) if when and "com.android.version" in said else when


def clocks(paths, lengths):
    """When each file began by the clock of the device, None for those that don't say it, and what says so. Recorders
    and many phones put that into the names, such as 20240406_153000.WAV, others into the files. Both are never mixed: a
    name holds the local time, but a phone writes UTC into the file. lengths: of the files, s."""
    names = [_time(path.stem) for path in paths]
    if all(names):
        return names, "Their names say"
    return [_inside(path, n) for path, n in zip(paths, lengths)], "What the device wrote into them says"


def line_up(paths, sounds, began=None):
    """The files in the order in which they began, [(path, s after the first one, sound), ...], and what says when that
    was: "Their names say", ... or nothing if it was given. began: when each file began by the device's clock,
    datetimes, if the files don't say it themselves. A single file needs no time."""
    if len(paths) == 1:
        return [(paths[0], 0.0, sounds[0])], ""
    length = [len(x) / listen.RATE for x in sounds]
    began, says = (began, "") if began else clocks(paths, length)
    if silent := [path.name for path, when in zip(paths, began) if when is None]:
        raise ValueError("when did each file begin? Not all of their names say it, such as 20240406_153000.wav, and "
                         f"nothing inside {', '.join(silent)} does. Give a time for every file, by the device's clock "
                         "and to the second (--began)")
    order = sorted(range(len(paths)), key=lambda i: began[i])
    after = [(began[i] - began[order[0]]).total_seconds() for i in order]
    if after[-1] + length[order[-1]] > DAY:
        raise ValueError(f"{paths[order[-1]].name} began {after[-1] / DAY:.1f} days after {paths[order[0]].name}. Only "
                         "files from one device in one place, within 24 hours, can be searched together")
    for i, j, a, b in zip(order, order[1:], after, after[1:]):
        if a + length[i] > b + OVERLAP:
            raise ValueError(f"{paths[j].name} began {a + length[i] - b:.0f} s before {paths[i].name} ended, so these "
                             "are not from one device, or one of their times is wrong")
    return [(paths[i], a, sounds[i]) for i, a in zip(order, after)], says


def pieces(files):
    """What is listened to in one piece: [(when it began, sound), ...]. Files that follow each other are joined, with
    silence for the moment in between or without what both seem to hold, so each one stays at its own time. What is too
    short for a plane to pass is left out. files: from line_up()"""
    out = []
    for _, begun, sound in files:
        if out:
            since, before = out[-1]
            gap = round((begun - since) * listen.RATE) - len(before)
            if gap <= FOLLOWS * listen.RATE:
                out[-1] = since, np.concatenate([before, np.zeros(max(0, gap), np.float32), sound[max(0, -gap):]])
                continue
        out.append((begun, sound))
    long = [(begun, sound) for begun, sound in out if len(sound) >= SHORTEST * listen.RATE]
    if not long:
        names, longest = ", ".join(path.name for path, *_ in files), max(len(sound) for _, sound in out) / listen.RATE
        raise ValueError(f"{names}: only {longest:.0f} s long, but a plane takes a minute or more to pass")
    return long
