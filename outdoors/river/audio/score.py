import numpy as np

def render(rate=48000, seconds=16, seed=20261227):
    n, rng = int(rate * seconds), np.random.default_rng(seed)
    t, f = np.arange(n, dtype=np.float64) / rate, np.fft.rfftfreq(n, 1.0 / rate)
    s, music, water = seconds / 16.0, np.zeros((n, 2)), np.zeros((n, 2))
    cdist = lambda c: (t - c * s + 0.5 * seconds) % seconds - 0.5 * seconds
    pan = lambda p: np.array([np.cos((p + 1.0) * np.pi / 4.0), np.sin((p + 1.0) * np.pi / 4.0)])
    chords = [(2.0, 2.2, [50, 57, 64, 66, 73], -0.15), (6.0, 2.1, [47, 54, 62, 66, 69], 0.15),
              (9.0, 0.85, [52, 59, 66, 68, 75], 0.0), (11.6, 1.6, [43, 50, 57, 59, 66], -0.18),
              (14.5, 1.7, [45, 52, 57, 61, 68], 0.12)]
    for c, w, mids, p in chords:
        env = np.exp(-0.5 * (cdist(c) / (w * s)) ** 2) * 0.048
        for k, m in enumerate(mids):
            fq, ph = np.round(440.0 * 2.0 ** ((m - 69) / 12.0) * seconds) / seconds, rng.uniform(0, 2 * np.pi)
            sig = (np.sin(2 * np.pi * fq * t + ph) + 0.28 * np.sin(4 * np.pi * fq * t - ph)) * env
            music += sig[:, None] * pan(np.clip(p + (k - 2) * 0.16, -0.85, 0.85))
    score = [
        (0.1,50,.72,2.5,-.2),(0.55,57,.56,1.9,.15),(1.08,66,.7,2.1,-.25),(1.78,69,.66,1.8,.28),(2.38,68,.58,1.6,.08),
        (2.9,66,.62,1.8,-.22),(3.48,64,.54,1.6,.18),(4.05,47,.72,2.5,.12),(4.52,54,.56,1.8,-.18),(5.05,62,.65,1.9,.24),
        (5.68,66,.68,1.8,-.2),(6.22,73,.64,1.9,.26),(6.85,71,.58,1.7,-.15),(7.4,69,.54,1.4,.1),(8.0,52,.86,0.9,-.3),
        (8.5,56,.82,0.85,.25),(9.0,54,.85,0.85,-.2),(9.5,57,.84,0.9,.2),(10.05,43,.78,2.9,-.15),(10.1,78,.72,2.4,.28),
        (10.68,74,.65,2.1,-.24),(11.35,71,.62,2.1,.2),(12.1,69,.6,2.2,-.18),(12.95,45,.72,2.7,.1),(13.45,66,.62,2.2,.24),
        (14.25,64,.58,2.2,-.2),(15.08,62,.54,2.1,.08)
    ] + [(8.0 + i * 0.125, m, 0.82 + 0.1 * (i % 2), 0.44, -0.65 + 1.3 * i / 15.0)
         for i, m in enumerate([64,68,71,73,76,80,78,76,73,78,81,83,80,76,73,69])]
    for t0, m, vel, dur, p in score:
        L = min(n, max(16, int(dur * s * rate)))
        tau, ir = np.arange(L, dtype=np.float64) / rate, (int(t0 * s * rate) + np.arange(L)) % n
        il, g = (ir + int(0.00032 * rate * np.sign(p))) % n, pan(p)
        fq = 440.0 * 2.0 ** ((m - 69) / 12.0) * (1.0 + 0.0016 * np.sin(2 * np.pi * 5.1 * tau))
        ph, br = np.cumsum(2 * np.pi * fq / rate), 0.45 + 0.8 * (8.0 <= t0 < 10.0)
        tone = np.sin(ph + br * np.exp(-tau * 11.0) * np.sin(2 * ph)) + 0.25 * np.exp(-tau * 7.0) * np.sin(3 * ph)
        env = vel * 0.22 * (1.0 - np.exp(-tau / 0.005)) * np.exp(-tau / (0.36 * dur * s)) * (1.0 - tau * rate / L) ** 2
        music[il, 0] += tone * env * g[0]
        music[ir, 1] += tone * env * g[1]
    wet = 0.32 * np.roll(music, int(0.113 * rate), 0) + 0.24 * np.roll(music[:, ::-1], int(0.241 * rate), 0) + 0.15 * np.roll(music, int(0.389 * rate), 0)
    music += np.fft.irfft(np.fft.rfft(wet, axis=0) / (1.0 + (f / 1800.0) ** 2)[:, None], n=n, axis=0)
    return music / np.max(np.abs(music))
