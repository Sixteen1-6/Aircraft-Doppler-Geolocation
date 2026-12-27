"""Public seismic data over FDSN web services: find channels, then download waveforms.

Station discovery uses the EarthScope federated catalogue, which knows which data centre holds each
network (EarthScope, SCEDC, NCEDC, ...) and returns the right download address for each. No account is
needed, but since 2026-12-15 EarthScope gives each internet address without one only 1 GiB a day, and then
answers 429 until 00:00 UTC (https://docs.earthscope.org/user-limits/). A free account gets 1 TiB: set
SEISMIC_ENF_TOKEN to its access token (`es user get-access-token` of the package earthscope-cli prints it), which
is sent to EarthScope and to nobody else.

Raspberry Shake (network AM) is left out: its licence forbids redistributing the data.
"""
from __future__ import annotations

import datetime as dt
import os
import time
import urllib.error
import urllib.parse
import urllib.request

FEDCATALOG = "https://service.earthscope.org/irisws/fedcatalog/1/query"
UA = {"User-Agent": "seismic-enf/0.1 (grid-frequency research)"}
EXCLUDED_NETWORKS = {"AM"}
EXCLUDED_CENTRES = {"RASPISHAKE"}
CHANNELS = "HHZ,HNZ,EHZ"          # broadband, strong-motion and short-period verticals at >= 100 Hz
MIN_RATE = 80.0
GIVE_UP = 12                      # downloads that fail in a row before a data centre isn't asked any more
closed = {}                       # {data centre: why it isn't asked any more}, for as long as this Python runs
failed = []                       # what every failed download said, for as long as this Python runs
_failures = {}                    # {data centre: downloads that failed in a row}


class DownloadFailed(RuntimeError):
    """A data centre that can't be reached or is in trouble. It says nothing about whether there is data."""


class AllowanceUsed(DownloadFailed):
    """The data centre gives this internet address nothing more today."""


def _request(url):
    r, host = urllib.request.Request(url, headers=UA), urllib.parse.urlsplit(url).hostname or ""
    token = os.environ.get("SEISMIC_ENF_TOKEN")
    if token and url.startswith("https://") and host.endswith(".earthscope.org"):
        r.add_unredirected_header("Authorization", f"Bearer {token}")
    return r


def iso(ts):
    return dt.datetime.fromtimestamp(ts, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")


def _until(seconds):
    if not seconds.isdigit():
        return ""
    return f" until {dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=int(seconds)):%H:%M} UTC"


def _get(url, timeout=120, retries=3):
    err = None
    for k in range(retries):
        wait = 3 * (k + 1)
        try:
            with urllib.request.urlopen(_request(url), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (204, 404):
                return b""
            if e.code in (401, 403):
                raise RuntimeError(f"HTTP {e.code} from {url.split('?')[0]}: the archive now needs an account. "
                                   "Set SEISMIC_ENF_TOKEN (see README).") from e
            if e.code == 429:              # up to a minute: too many requests at once. Longer: enough for today
                after = (e.headers or {}).get("Retry-After") or ""
                if not after.isdigit() or int(after) > 60:
                    raise AllowanceUsed(f"{urllib.parse.urlsplit(url).hostname} gives everybody a limited amount of "
                                        f"data, and yours is used up{_until(after)}") from e
                wait = int(after)
            err = e
        except Exception as e:          # timeouts, resets
            err = e
        time.sleep(wait)
    refused = isinstance(err, urllib.error.HTTPError) and 400 <= err.code < 500 and err.code not in (408, 429)
    raise (RuntimeError if refused else DownloadFailed)(f"download failed after {retries} tries: {err}")


def catalogue(t0, t1, box, channels=CHANNELS):
    """All channels in the lat/lon box that recorded between t0 and t1.
    Returns a list of dicts: sid, lat, lon, fs, centre, dataselect."""
    q = dict(box, cha=channels, start=iso(t0), end=iso(t1), nodata="404", includeoverlaps="false")
    text = _get(FEDCATALOG + "?" + urllib.parse.urlencode(dict(q, format="text", level="channel"))).decode()
    req = _get(FEDCATALOG + "?" + urllib.parse.urlencode(dict(q, format="request"))).decode()
    # download address per data centre, from the request-format answer
    services, centre = {}, None
    for ln in req.splitlines():
        if ln.startswith("DATACENTER="):
            centre = ln.split("=", 1)[1].split(",")[0]
        elif ln.startswith("DATASELECTSERVICE=") and centre:
            services[centre] = ln.split("=", 1)[1].rstrip("/")
    out, centre, seen = [], None, set()
    for ln in text.splitlines():
        if ln.startswith("#DATACENTER="):
            centre = ln.split("=", 1)[1].split(",")[0]
            continue
        if not ln or ln.startswith("#"):
            continue
        p = ln.split("|")
        if len(p) < 15:
            continue
        net, sta, loc, cha = p[0], p[1], p[2], p[3]
        sid = f"{net}.{sta}.{loc}.{cha}"
        try:
            lat, lon, fs = float(p[4]), float(p[5]), float(p[14])
        except ValueError:
            continue
        if (net in EXCLUDED_NETWORKS or centre in EXCLUDED_CENTRES or centre not in services
                or fs < MIN_RATE or sid in seen):
            continue
        seen.add(sid)
        out.append(dict(sid=sid, lat=lat, lon=lon, fs=fs, centre=centre, dataselect=services[centre]))
    return out


def fetch(ch, t0, t1, timeout=180):
    """Raw miniSEED bytes for one channel between t0 and t1 (b'' when there is no data, or the centre won't give it).
    DownloadFailed if it fails. After GIVE_UP of these in a row, or when the day's allowance is used up, the centre
    isn't asked again."""
    net, sta, loc, cha = ch["sid"].split(".")
    if net in EXCLUDED_NETWORKS:
        raise ValueError(f"{net} is excluded (licence)")
    q = dict(net=net, sta=sta, loc=loc or "--", cha=cha, start=iso(t0), end=iso(t1), nodata="404")
    centre = ch["dataselect"]
    if centre in closed:
        raise DownloadFailed(closed[centre])
    try:
        raw = _get(f"{centre}/query?" + urllib.parse.urlencode(q), timeout=timeout)
    except DownloadFailed as e:
        failed.append(str(e))
        _failures[centre] = _failures.get(centre, 0) + 1
        if isinstance(e, AllowanceUsed) or _failures[centre] >= GIVE_UP:
            closed[centre] = str(e)
        raise
    except RuntimeError as e:
        if "account" in str(e):
            raise
        raw = b""
    _failures[centre] = 0
    return raw
