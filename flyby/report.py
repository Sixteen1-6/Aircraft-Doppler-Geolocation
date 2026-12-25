"""The evidence as one page: the place, how sure it is, and every fly-over with the plane's own curve drawn over it.

This module only collects what the page shows, as data and pictures; report.html draws it. The page needs nothing from
the internet and can be kept or sent as a single file.
"""
import base64
import io
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import VERSION, match, solve
from .ground import ear_height
from .lines import LONG, SHIFTS, SIDE
from .listen import FREQUENCY, HOP
from .units import SOUND, cos_lat, to_degrees

AROUND = 10_000.0              # m: the map shows the planes this close to the place
CLOSE = 2.0                    # rows, 1 %: how much of a line lies this close to the plane's curve
WIDEST = 1600                  # columns of the recording's picture
FAINT, STRONG = 0.8, 7.0       # standard deviations drawn as nothing and as full ink
LISTED = 12                    # places in the table


@dataclass
class Evidence:
    """What the search found, for the report."""
    search: object             # run.Search
    pictures: list             # of what was listened to in one piece, search.sound says when
    files: list                # [(name, s after the first one), ...]
    places: solve.Places
    heard: int                 # fly-overs, also those beyond the ones that were compared
    wrong: np.ndarray          # the points of the places that luck was judged by
    more: str                  # what else was searched to find those, in words


def _png(ink):
    """Black ink of strength 0..1 on a transparent page, [row, column], as a data address."""
    from PIL import Image

    alpha = np.round(255 * np.clip(ink, 0, 1)).astype(np.uint8)
    out = io.BytesIO()
    Image.merge("LA", (Image.new("L", alpha.shape[::-1]), Image.fromarray(alpha))).save(out, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def _recording(pictures, begun):
    """The whole recording, low pitches at the bottom: each cell the mean of a few columns, in standard deviations.
    Where nothing was recorded it stays empty. begun: when each picture begins, s"""
    first, half = [round(s / HOP) for s in begun], pictures[0].shape[1] // 2
    columns = first[-1] + len(pictures[-1])
    n = math.ceil(columns / WIDEST)
    page = np.zeros((math.ceil(columns / n), half), np.float32)
    for k, p in zip(first, pictures):
        np.add.at(page, (k + np.arange(len(p))) // n, p[:, :2 * half].reshape(-1, half, 2).sum(2) / math.sqrt(2 * n))
    return _png((page.T[::-1] - 1.0) / 6)


def _name(day, flight):
    p = day.plane[flight]
    return dict(name=day.name(flight), type=str(day.type[p]), icao=str(day.icao[p]))


def _fly_over(search, place, j, i):
    """One line, and the curve of the plane of sample i as it would sound at the place."""
    line = search.lines[j]
    s = np.flatnonzero(line.strength)
    out = dict(t=line.t, middle=line.middle, first=int(s[0]), last=int(s[-1]), spacing=line.spacing,
               ink=_png((line.stack.T[::-1] - FAINT) / (STRONG - FAINT)), plane=None)
    if i < 0:
        return out
    sky, y, x = search.sky, float(place.y[0]), float(place.x[0])
    begin = float(place.start[0]) + line.middle - SIDE
    pitch, when = np.empty(solve.POINTS), np.empty(solve.POINTS)
    m, near, _, height, speed, *_ = match.curve(sky, i, y, x, ear_height(y, x, sky.ground), begin, begin + LONG, pitch,
                                                when)
    at, level = when[:m] - begin, pitch[:m] + place.note[0, j]
    off = np.abs(np.interp(np.arange(LONG), at, level) - line.level)
    shown = (at >= 0) & (at < LONG) & (np.abs(level - SHIFTS) <= SHIFTS)
    out["curve"] = [[round(float(a), 2), round(float(b), 2)] for a, b in zip(at[shown], level[shown])]
    out["plane"] = dict(_name(search.day, sky.flight[i]), distance=near, height=height, speed=speed,
                        close=float(line.strength[off <= CLOSE].sum() / line.strength.sum()),
                        worth=float(place.worth[0, j]))
    return out


def _track(search, place, i, **about):
    """The path of the plane of sample i near the place, metres east and north of it, and where it passes closest."""
    sky, y, x = search.sky, float(place.y[0]), float(place.x[0])
    f = sky.flight[i]
    k = np.arange(search.day.first[f], search.day.end[f])
    path = np.round(np.column_stack([(sky.x[k] - x) * cos_lat(y), sky.y[k] - y])).astype(int)
    near = (np.abs(sky.t[k] - sky.t[i]) < 400) & (np.hypot(*path.T) < AROUND * 1.5)
    at, height = path[i - k[0]], float(sky.h[i] - ear_height(y, x, sky.ground))
    d = math.hypot(*at, height)
    return dict(_name(search.day, f), path=path[near][::2].tolist(), at=at.tolist(), height=round(height),
                distance=round(d), t=round(float(sky.t[i] + d / SOUND - place.start[0])), **about)


def _data(out, evidence, steps):
    """Everything the page shows."""
    known = ("audio", "date", "starts", "area", "state", "likely", "outcome", "reason", "guess", "outside", "luck",
             "notes")
    data = dict(version=VERSION, **{k: out[k] for k in known}, steps=[s[1:] for s in steps], heard=0, fly_overs=[],
                tracks=[], places=[], values=[], more="")
    if evidence is None:
        return data
    search, places = evidence.search, evidence.places
    points = [*places.value[:1], *np.sort(evidence.wrong)[::-1]] if evidence.more else places.value
    sound = match.stretches(search.length)
    data.update(length=float(sound[-1, 1]), picture=_recording(evidence.pictures, sound[:, 0]), heard=evidence.heard,
                files=evidence.files if len(evidence.files) > 1 or evidence.files[0][1] else [],
                low=float(FREQUENCY[0]), high=float(FREQUENCY[-1]), more=evidence.more,
                values=[round(float(x), 2) for x in points[:100]])
    if not len(places):
        data["fly_overs"] = [_fly_over(search, None, j, -1) for j in range(len(search.lines))]
        return data
    best = places.take(slice(0, 1))
    data["fly_overs"] = [_fly_over(search, best, j, int(i)) for j, i in enumerate(best.sample[0])]
    data["tracks"] = [_track(search, best, int(i), line=j + 1) for j, i in enumerate(best.sample[0]) if i >= 0]
    who, chance, *_ = solve.unheard(search.sky, float(best.y[0]), float(best.x[0]), float(best.start[0]), search.length,
                                    best.sample[0], search.kept)
    data["tracks"] += [_track(search, best, int(i), line=None, chance=round(search.kept / (1 + math.exp(-c)), 2))
                       for i, c in zip(who, chance)]
    for p in (places.take(slice(i, i + 1)) for i in range(min(LISTED, len(places)))):
        y, x, start, value, extra = (float(v[0]) for v in (p.y, p.x, p.start, p.points, p.extra))
        lat, lon = to_degrees(y, x)
        away = math.hypot((x - best.x[0]) * cos_lat(y), y - best.y[0])
        data["places"].append(dict(lat=round(lat, 5), lon=round(lon, 5), start=round(start), value=round(value, 1),
                                   extra=round(extra, 1), away=round(away / 1000, 1),
                                   lines=(np.flatnonzero(p.sample[0] >= 0) + 1).tolist()))
    return data


def write(folder, out, evidence, steps):
    """Writes index.html into the folder and returns its path."""
    folder.mkdir(parents=True, exist_ok=True)
    data = json.dumps(_data(out, evidence, steps), separators=(",", ":")).replace("<", "\\u003c")
    page = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    path = folder / "index.html"
    path.write_text(page.replace("/*DATA*/null", data), encoding="utf-8")
    return path
