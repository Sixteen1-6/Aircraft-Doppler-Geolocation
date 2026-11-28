"""Ground height at each candidate site from AWS Terrarium tiles (zoom 12, ~30 m), orthometric metres."""
import io, json, math, sys, urllib.request
from PIL import Image
Z = 12
cache = {}
def tile(x, y):
    if (x, y) not in cache:
        u = f"https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png"
        cache[(x, y)] = Image.open(io.BytesIO(urllib.request.urlopen(u, timeout=60).read())).convert("RGB")
    return cache[(x, y)]
def elev(lat, lon):
    n = 2 ** Z
    xf = (lon + 180) / 360 * n
    yf = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    x, y = int(xf), int(yf)
    px, py = int((xf - x) * 256), int((yf - y) * 256)
    r, g, b = tile(x, y).getpixel((px, py))
    return r * 256 + g + b / 256 - 32768
sites = json.load(open(sys.argv[1]))
for s in sites:
    s["elev_m"] = round(elev(s["lat"], s["lon"]), 1)
json.dump(sites, open(sys.argv[1], "w"))
print("elevations:", min(s["elev_m"] for s in sites), "to", max(s["elev_m"] for s in sites), "m")
