"""Adapted from the Gemini Antigravity synthesis in Fieldwork Outdoors."""
import numpy as np
import math

def cosine_env(n, sr, attack_s, decay_rate, release_s):
    t = np.arange(n, dtype=np.float64) / sr
    env = np.exp(-decay_rate * t)
    att_n = max(2, min(n, int(round(attack_s * sr))))
    rel_n = max(2, min(n, int(round(release_s * sr))))
    env[:att_n] *= 0.5 * (1.0 - np.cos(math.pi * np.linspace(0.0, 1.0, att_n)))
    env[-rel_n:] *= 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, rel_n)))
    return env


def fft_band(sig, sr, low_hz=0.0, high_hz=0.0, order=2):
    n = sig.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / sr)
    mask = np.ones_like(freqs)
    if low_hz > 0.0 and n > 1:
        mask[0] = 0.0
        mask[1:] /= np.sqrt(1.0 + (low_hz / freqs[1:]) ** (2 * order))
    if high_hz > 0.0:
        mask /= np.sqrt(1.0 + (freqs / high_hz) ** (2 * order))
    return np.fft.irfft(np.fft.rfft(sig) * mask, n=n)


def mix_stereo(buf, sig, onset_sample, pan=0.0):
    onset = int(onset_sample)
    if onset < 0:
        sig = sig[-onset:]
        onset = 0
    end = min(buf.shape[0], onset + sig.shape[0])
    length = end - onset
    if length <= 0:
        return
    p = max(-1.0, min(1.0, float(pan)))
    angle = (p + 1.0) * (0.25 * math.pi)
    buf[onset:end, 0] += sig[:length] * math.cos(angle)
    buf[onset:end, 1] += sig[:length] * math.sin(angle)


def synth_water_droplet(rng, SR, amp=1.0):
    dur_s = float(rng.uniform(0.010, 0.022))
    n = int(round(dur_s*SR))
    u = np.linspace(0.0, 1.0, n)
    f0 = float(rng.uniform(620.0, 2350.0))
    f_inst = f0 * (1.0 + float(rng.uniform(0.28, 0.55)) * (u ** 1.3))
    plink = np.sin(2.0 * math.pi * np.cumsum(f_inst) / SR) * cosine_env(n, SR, 0.001, 180.0, 0.004)
    splat = 0.45 * fft_band(rng.standard_normal(n), SR, 1400.0, 5800.0, order=2) * cosine_env(n, SR, 0.0008, 260.0, 0.003)
    return amp * (plink + splat)



# Timing and frequency bands are sound design choices for the 16 second cut.
SWELLS = ((3.05, 4.60, 0.36, -0.40), (8.05, 9.78, 0.95, 0.10), (12.08, 13.85, 0.25, 0.48))
BANDS = ((48.0, 275.0), (180.0, 780.0))

def fx(SR, seconds, seed):
    rng = np.random.default_rng(seed)
    frames = SR * seconds
    sec_to_sample = lambda value: round(value * SR)
    buf = np.zeros((frames, 2))
    t = np.arange(frames) / SR
    for ch, ph in ((0, 0.0), (1, 1.7)):
        raw = rng.standard_normal(frames)
        low = fft_band(raw, SR, *BANDS[0])
        high = fft_band(raw, SR, *BANDS[1])
        env = 0.65 + 1.2 * np.exp(-0.5 * ((t - (9.0 + 0.14 * ch)) / 0.6) ** 2)
        flutter = 0.72 + 0.28 * np.sin(2.0 * math.pi * t * 6 / seconds + ph) * np.sin(2.0 * math.pi * t * 3 / seconds + 0.5 * ph)
        buf[:, ch] += (0.42 * low + 0.095 * high) * env * flutter
    for start_s, end_s, gain, pan_bias in SWELLS:
        n = sec_to_sample(end_s - start_s)
        lt = np.linspace(0.0, 1.0, n, dtype=np.float64)
        swell = np.sin(math.pi * np.clip(lt / 0.16, 0.0, 0.5)) ** 2 * np.cos(0.5 * math.pi * np.clip((lt - 0.82) / 0.18, 0.0, 1.0)) ** 2
        splash = (0.070 * fft_band(rng.standard_normal(n), SR, 115.0, 620.0, order=2)
                  + 0.048 * fft_band(rng.standard_normal(n), SR, 620.0, 1880.0, order=2)) * swell * gain
        mix_stereo(buf, splash, sec_to_sample(start_s), pan=pan_bias)
        for dt in rng.uniform(0.04, (end_s - start_s) + 0.85, int(68 * gain)):
            amp = gain * (0.85 if dt < (end_s - start_s) else 0.42) * rng.uniform(0.45, 1.05)
            mix_stereo(buf, synth_water_droplet(rng, SR, amp=amp * 0.13), sec_to_sample(start_s + dt), pan=pan_bias + rng.uniform(-0.35, 0.35))

    return buf
