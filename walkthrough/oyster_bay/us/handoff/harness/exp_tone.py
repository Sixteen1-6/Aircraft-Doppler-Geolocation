import sys
sys.path[:0] = ["/home/oaydas/Aircraft-Geolocation/Aircraft-Doppler-Geolocation/walkthrough/oyster_bay/us/tests",
                "/home/oaydas/Aircraft-Geolocation/Aircraft-Doppler-Geolocation/walkthrough/oyster_bay/us"]
import conftest  # noqa
import numpy as np
import quiet_heard as qh
import test_quiet_heard as T

def draw_const(W, f, t, tr, mic, f0, level_db):
    tt, X, V = tr
    tq, XV = qh.densify(tt, np.hstack([X, V]), 0.2)
    t_rx, g, R = qh.doppler_factor(tq, XV[:, :3], XV[:, 3:], mic[None, :])
    g_at = np.interp(T.REC0 + t, t_rx[0], g[0], left=np.nan, right=np.nan)
    tc = T.heard_time(tt, X)
    df = f[1] - f[0]
    for j in np.flatnonzero(np.isfinite(g_at) & (np.abs(t - tc) <= 60)):
        b = int(round((f0 * g_at[j] - f[0]) / df))
        if 0 <= b < len(f):
            W[b, j] = 10 * np.log10(10 ** (W[b, j] / 10) + 10 ** (level_db / 10))   # one bin: a narrow tone

W0, f, t = T.noise(0)
for seed, (tc, d, v) in enumerate([(1000.0, 1500.0, 55.0), (700.0, 2500.0, 55.0), (1100.0, 800.0, 70.0), (900, 2900, 40)]):
    tr = T.track(t_cpa=tc, d=d, v=v)
    res = T.judge(W0, f, t, tr)
    print(f"pass d={d} v={v}: verdict {res['verdict']} z {res['z']:.1f} injected {res.get('injected')} map-drawn z {np.round(res.get('z_tone', []), 1)}")
    zs = []
    for f0 in qh.Settings().inject_f0:
        W = W0.copy()
        draw_const(W, f, t, tr, T.MIC, f0, 8.0)
        r2 = T.judge(W, f, t, tr)
        zs.append(r2["z"])
    print(f"      W-drawn (8 dB in one bin, map rebuilt) z {np.round(zs, 1)}")
