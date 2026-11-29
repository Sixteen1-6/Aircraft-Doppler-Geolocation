import math


def alpha(f, T_C=15.0, rh=70.0, pa=101.325):
    T = T_C + 273.15
    T0 = 293.15
    T01 = 273.16
    pr = 101.325
    C = -6.8346 * (T01 / T) ** 1.261 + 4.6151
    psat = pr * 10**C
    h = rh * (psat / pr) / (pa / pr)
    frO = (pa / pr) * (24 + 4.04e4 * h * (0.02 + h) / (0.391 + h))
    frN = (pa / pr) * (T / T0) ** -0.5 * (9 + 280 * h * math.exp(-4.170 * ((T / T0) ** (-1 / 3) - 1)))
    a = (
        8.686
        * f
        * f
        * (
            (1.84e-11 * (pr / pa) * (T / T0) ** 0.5)
            + (T / T0) ** -2.5
            * (
                0.01275 * math.exp(-2239.1 / T) / (frO + f * f / frO)
                + 0.1068 * math.exp(-3352.0 / T) / (frN + f * f / frN)
            )
        )
    )
    return a * 1000  # dB/km


for cond in [(15, 70), (20, 50), (25, 70), (0, 70)]:
    print(f"T={cond[0]:d} C RH={cond[1]:d}%")
    for f in [50, 100, 250, 500, 1000, 2000, 3000, 4000, 6000, 8000]:
        a = alpha(f, *cond)
        print(f"  {f:5d} Hz  {a:7.2f} dB/km   1km {a:6.1f}  3km {3 * a:6.1f}  10km {10 * a:7.1f}")
# geometry
c = 340.0
for name, v in [
    ("approach 140kt", 72.0),
    ("approach 150kt", 77.2),
    ("250kt", 128.6),
    ("cruise 240 m/s, c=295 at altitude", 240.0),
]:
    cc = 295.0 if "cruise" in name else c
    M = v / cc
    print(name, f"M={M:.3f}", f"fmax/f0={1 / (1 - M):.3f} fmin/f0={1 / (1 + M):.3f} ratio={(1 + M) / (1 - M):.2f}")
    for el in (30, 45):
        k = math.cos(math.radians(el))
        print(
            f"   within elevation>={el:d} deg: {1 / (1 - M * k):.3f} .. {1 / (1 + M * k):.3f} "
            f"ratio {(1 + M * k) / (1 - M * k):.2f}"
        )
for d in (5, 10, 20, 30):
    h = d * 1000 * math.tan(math.radians(3))
    print(f"3deg: {d:d} km -> {h:.0f} m ({h / 0.3048:.0f} ft) +15 m TCH")
# spherical spreading
for r in (1000, 3000, 10000, 11000):
    print(f"spreading vs 305 m (1000 ft): {r:d} m -> {20 * math.log10(r / 304.8):.1f} dB")
