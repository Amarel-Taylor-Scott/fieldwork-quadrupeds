# Native audio/music rendering tools: None exposed in this session; all audio is synthesized from scratch below.
import math
import wave
import numpy as np

SR = 48000
DURATION_S = 24
TOTAL_SAMPLES = SR * DURATION_S


def midi_hz(note):
    return 440.0 * (2.0 ** ((note - 69.0) / 12.0))


def sec_to_sample(sec):
    return int(round(sec * SR))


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


def add_early_reflections(buf, taps, low_hz=110.0, high_hz=2500.0):
    wet = np.empty_like(buf)
    wet[:, 0] = fft_band(buf[:, 0], SR, low_hz, high_hz, order=2)
    wet[:, 1] = fft_band(buf[:, 1], SR, low_hz, high_hz, order=2)
    out = buf.copy()
    for delay_s, gain, cross in taps:
        d = sec_to_sample(delay_s)
        if 0 < d < buf.shape[0]:
            out[d:] += gain * (wet[:-d, ::-1] if cross else wet[:-d])
    return out


def finalize_and_write(path, buf, target_peak=0.72, fade_in_s=0.045, fade_out_s=0.14):
    fi = sec_to_sample(fade_in_s)
    fo = sec_to_sample(fade_out_s)
    fi_w = 0.5 * (1.0 - np.cos(math.pi * np.linspace(0.0, 1.0, fi)))[:, None]
    fo_w = 0.5 * (1.0 + np.cos(math.pi * np.linspace(0.0, 1.0, fo)))[:, None]
    out = buf - np.mean(buf, axis=0, keepdims=True)
    out[:fi] *= fi_w
    out[-fo:] *= fo_w
    assert np.isfinite(out).all()
    peak = float(np.max(np.abs(out)))
    if peak > 1e-9:
        out *= target_peak / peak
    pcm = np.ascontiguousarray(np.clip(np.round(out * 32767.0), -32767, 32767), dtype="<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def synth_plucked_wood(freq, dur_s, vel, rng):
    n = sec_to_sample(dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 8):
        fk = freq * k * math.sqrt(1.0 + 0.00016 * k * k)
        if fk >= 0.45 * SR:
            break
        amp = (1.0 / (k ** 1.48)) * (0.82 if k % 2 == 0 else 1.0) * (0.65 + 0.35 * vel)
        rate = 1.45 + 0.78 * k + (1.0 - vel) * 0.55
        phase = float(rng.uniform(0.0, 0.35))
        tone = np.sin(2.0 * math.pi * fk * t + phase)
        if k <= 2:
            tone = 0.78 * tone + 0.22 * np.sin(2.0 * math.pi * (fk * 1.0014) * t)
        sig += amp * tone * np.exp(-rate * t)
    tap_n = min(n, sec_to_sample(0.028))
    tt = t[:tap_n]
    wood_body = (
        0.16 * np.sin(2.0 * math.pi * 295.0 * tt) * np.exp(-95.0 * tt)
        + 0.10 * np.sin(2.0 * math.pi * 470.0 * tt) * np.exp(-130.0 * tt)
        + 0.09 * fft_band(rng.standard_normal(tap_n), SR, 220.0, 1500.0, order=2) * np.exp(-150.0 * tt)
    )
    sig[:tap_n] += vel * wood_body
    return sig * vel * cosine_env(n, SR, 0.0035, 0.25, 0.06)


def synth_low_pulse(freq, dur_s, vel):
    n = sec_to_sample(dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    vib = 1.0 + 0.0008 * np.sin(2.0 * math.pi * 2.4 * t)
    ph = 2.0 * math.pi * freq * np.cumsum(vib) / SR
    body = np.sin(ph) + 0.26 * np.sin(2.0 * ph + 0.3) + 0.06 * np.sin(3.0 * ph)
    return body * (0.55 * vel) * cosine_env(n, SR, 0.19, 1.05, 0.34)


def render_trail_music():
    rng = np.random.default_rng(20260401)
    buf = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)

    pulses = [
        (0.55, 38, 2.45, 0.42), (3.18, 38, 2.55, 0.45),
        (7.15, 43, 2.30, 0.50), (9.62, 45, 2.20, 0.53), (11.88, 38, 2.15, 0.47),
        (14.85, 41, 2.25, 0.60), (17.12, 43, 2.20, 0.56),
        (19.75, 38, 3.55, 0.48),
    ]
    for onset_s, note, dur_s, vel in pulses:
        sig = synth_low_pulse(midi_hz(note), dur_s, vel)
        mix_stereo(buf, sig, sec_to_sample(onset_s), pan=0.0)

    plucks = [
        # Phrase 1: quiet canyon shade introduction, then pause
        (0.86, 50, 1.85, 0.46, -0.22), (1.66, 57, 1.75, 0.50, 0.16),
        (2.54, 60, 1.60, 0.53, -0.10), (3.42, 62, 2.05, 0.58, 0.22),
        (4.48, 57, 1.85, 0.44, -0.18),
        # Phrase 2: ascending switchback arc, gentle harmony, then breath
        (7.36, 55, 1.85, 0.52, -0.28), (7.98, 62, 1.65, 0.58, 0.12),
        (8.68, 64, 1.55, 0.63, 0.25), (9.46, 65, 1.65, 0.67, -0.08),
        (10.18, 67, 1.95, 0.73, 0.28), (10.22, 57, 1.85, 0.48, -0.20),
        (10.98, 64, 1.65, 0.60, 0.06), (11.78, 62, 2.05, 0.55, -0.22),
        (12.18, 57, 1.95, 0.45, 0.18),
        # Phrase 3: patient rim-overview swell and warm descent
        (15.02, 53, 1.95, 0.60, -0.30), (15.48, 65, 1.60, 0.72, 0.10),
        (16.12, 69, 1.75, 0.82, 0.26), (16.86, 72, 1.90, 0.88, -0.12),
        (16.90, 60, 1.85, 0.54, 0.24), (17.44, 69, 1.65, 0.76, 0.20),
        (18.08, 67, 1.65, 0.67, -0.18), (18.68, 64, 1.80, 0.56, 0.14),
        # Ending: calm open resolution fading into stillness
        (19.82, 50, 3.35, 0.52, -0.26), (20.38, 57, 3.05, 0.48, 0.22),
        (20.96, 64, 2.55, 0.43, -0.08), (21.48, 62, 2.25, 0.42, 0.08),
    ]
    for onset_s, note, dur_s, vel, pan in plucks:
        sig = synth_plucked_wood(midi_hz(note), dur_s, vel, rng)
        mix_stereo(buf, sig, sec_to_sample(onset_s), pan=pan)

    taps = [(0.039, 0.11, True), (0.077, 0.075, False), (0.129, 0.045, True)]
    buf = add_early_reflections(buf, taps, low_hz=120.0, high_hz=2100.0)
    finalize_and_write("trail_music.wav", buf, target_peak=0.72)


def synth_gravel_footfall(vel, rng):
    n = sec_to_sample(0.18)
    t = np.arange(n, dtype=np.float64) / SR
    f_thud = 50.0 + 58.0 * np.exp(-42.0 * t)
    thud = 0.26 * np.sin(2.0 * math.pi * np.cumsum(f_thud) / SR) * np.exp(-36.0 * t)
    scuff = 0.16 * fft_band(rng.standard_normal(n), SR, 450.0, 2600.0, order=2)
    scuff *= np.exp(-26.0 * np.maximum(0.0, t - 0.015)) * (1.0 - np.exp(-160.0 * t))
    sig = thud + scuff

    n_grains = int(rng.integers(11, 16))
    for i in range(n_grains):
        zone = 0.004 + 0.032 * (i / n_grains) if i < n_grains // 2 else 0.048 + 0.058 * ((i - n_grains // 2) / n_grains)
        g_on = sec_to_sample(max(0.0, zone + float(rng.uniform(-0.006, 0.008))))
        g_len = sec_to_sample(float(rng.uniform(0.006, 0.016)))
        if g_on + g_len >= n:
            continue
        lo = float(rng.uniform(1100.0, 2600.0))
        hi = float(rng.uniform(3600.0, 6400.0))
        grain = fft_band(rng.standard_normal(g_len), SR, lo, hi, order=2)
        grain *= cosine_env(g_len, SR, 0.001, float(rng.uniform(140.0, 260.0)), 0.003)
        sig[g_on:g_on + g_len] += float(rng.uniform(0.18, 0.42)) * grain

    return sig * vel * cosine_env(n, SR, 0.002, 4.0, 0.03)


def synth_distant_bird(notes_spec):
    n = sec_to_sample(1.35)
    sig = np.zeros(n, dtype=np.float64)
    for off_s, f0, f1, dur_s, amp in notes_spec:
        m = sec_to_sample(dur_s)
        on = sec_to_sample(off_s)
        if on + m >= n:
            continue
        u = np.linspace(0.0, 1.0, m)
        f_curve = f0 + (f1 - f0) * (u ** 0.75) + 28.0 * np.sin(2.0 * math.pi * 16.0 * u * dur_s)
        ph = 2.0 * math.pi * np.cumsum(f_curve) / SR
        chirp = (np.sin(ph) + 0.18 * np.sin(2.0 * ph)) * cosine_env(m, SR, 0.008, 7.5, 0.018)
        sig[on:on + m] += amp * chirp
    return sig


def render_trail_fx():
    rng = np.random.default_rng(20260402)
    buf = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)
    t = np.arange(TOTAL_SAMPLES, dtype=np.float64) / SR

    for ch, ph_shift in ((0, 0.0), (1, 1.25)):
        raw = rng.standard_normal(TOTAL_SAMPLES)
        hollow = fft_band(raw, SR, 105.0, 390.0, order=2)
        breeze = fft_band(raw, SR, 540.0, 2350.0, order=2)
        air_hi = fft_band(raw, SR, 2200.0, 5200.0, order=2)
        swell_low = 0.52 + 0.34 * np.sin(2.0 * math.pi * 0.075 * t + ph_shift) + 0.14 * np.sin(2.0 * math.pi * 0.19 * t)
        swell_air = 0.44 + 0.36 * np.sin(2.0 * math.pi * 0.11 * t + ph_shift * 1.4) + 0.20 * np.sin(2.0 * math.pi * 0.27 * t + 0.6)
        buf[:, ch] += 0.055 * hollow * swell_low + 0.048 * breeze * swell_air + 0.014 * air_hi * (np.maximum(swell_air, 0.0) ** 1.4)

    steps = [
        (2.12, 0.72, -0.14), (3.06, 0.66, 0.12), (3.98, 0.74, -0.11),
        (4.95, 0.68, 0.14), (5.94, 0.60, -0.09),
        (9.22, 0.70, 0.11), (10.17, 0.76, -0.13), (11.11, 0.67, 0.13),
        (12.09, 0.71, -0.10), (13.12, 0.58, 0.09),
        (17.62, 0.44, -0.18), (18.70, 0.38, -0.22),
    ]
    for onset_s, vel, pan in steps:
        mix_stereo(buf, synth_gravel_footfall(vel, rng), sec_to_sample(onset_s), pan=pan)

    call_a = [
        (0.00, 3550.0, 3280.0, 0.075, 0.11), (0.11, 3320.0, 2980.0, 0.080, 0.13),
        (0.23, 3040.0, 2720.0, 0.085, 0.14), (0.36, 2790.0, 2510.0, 0.095, 0.13),
        (0.50, 2560.0, 2340.0, 0.115, 0.10), (0.66, 2320.0, 2440.0, 0.130, 0.08),
    ]
    call_b = [
        (0.00, 3420.0, 3150.0, 0.075, 0.075), (0.12, 3160.0, 2860.0, 0.085, 0.085),
        (0.25, 2890.0, 2610.0, 0.095, 0.085), (0.40, 2620.0, 2430.0, 0.120, 0.065),
    ]
    for onset_s, spec, pan in ((6.85, call_a, 0.54), (15.15, call_b, -0.50)):
        bird = synth_distant_bird(spec)
        bird_lp = fft_band(bird, SR, 600.0, 3400.0, order=2)
        mix_stereo(buf, bird, sec_to_sample(onset_s), pan=pan)
        mix_stereo(buf, 0.28 * bird_lp, sec_to_sample(onset_s + 0.17), pan=-0.65 * pan)
        mix_stereo(buf, 0.12 * bird_lp, sec_to_sample(onset_s + 0.36), pan=0.40 * pan)

    finalize_and_write("trail_fx.wav", buf, target_peak=0.65)


def synth_pizzicato(freq, dur_s, vel, rng):
    n = sec_to_sample(dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.zeros(n, dtype=np.float64)
    base_decay = 4.6 + 0.0065 * freq
    for k in range(1, 7):
        fk = freq * k * math.sqrt(1.0 + 0.00025 * k * k)
        if fk >= 0.45 * SR:
            break
        amp = (1.0 / (k ** 1.35)) * (0.6 + 0.4 * vel)
        sig += amp * np.sin(2.0 * math.pi * fk * t) * np.exp(-(base_decay + 1.55 * k) * t)
    pluck_n = min(n, sec_to_sample(0.012))
    burst = fft_band(rng.standard_normal(pluck_n), SR, 450.0, 2400.0, order=2)
    sig[:pluck_n] += 0.16 * vel * burst * np.exp(-240.0 * t[:pluck_n])
    return sig * vel * cosine_env(n, SR, 0.0022, 0.4, 0.035)


def synth_glass_marimba(freq, dur_s, vel):
    n = sec_to_sample(dur_s)
    t = np.arange(n, dtype=np.float64) / SR
    sig = np.sin(2.0 * math.pi * freq * t) * np.exp(-2.85 * t)
    sig += 0.10 * np.sin(2.0 * math.pi * (2.0 * freq) * t + 0.2) * np.exp(-4.8 * t)
    if 2.756 * freq < 0.45 * SR:
        sig += (0.30 * vel) * np.sin(2.0 * math.pi * (2.756 * freq) * t + 0.5) * np.exp(-8.2 * t)
    if 5.404 * freq < 0.45 * SR:
        sig += (0.11 * vel) * np.sin(2.0 * math.pi * (5.404 * freq) * t + 1.1) * np.exp(-15.5 * t)
    hit_n = min(n, sec_to_sample(0.006))
    sig[:hit_n] += 0.12 * vel * np.sin(2.0 * math.pi * min(3800.0, 3.1 * freq) * t[:hit_n]) * np.exp(-420.0 * t[:hit_n])
    return sig * (0.82 * vel) * cosine_env(n, SR, 0.0018, 0.35, 0.05)


def render_garden_music():
    rng = np.random.default_rng(20260403)
    buf = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)

    pizz_notes = [
        # Phrase 1: curious tiptoe sprout motif & pause
        (0.50, 48, 0.58, 0.52, -0.25), (0.92, 55, 0.54, 0.50, -0.15),
        (1.34, 62, 0.54, 0.56, -0.05), (1.78, 66, 0.68, 0.60, 0.05),
        (4.05, 55, 0.62, 0.45, -0.20), (4.46, 60, 0.72, 0.48, -0.12),
        # Phrase 2: playful walking stems & leaves dialogue
        (5.95, 45, 0.62, 0.56, -0.28), (6.40, 52, 0.56, 0.54, -0.18),
        (6.85, 60, 0.56, 0.60, -0.08), (7.30, 59, 0.56, 0.56, -0.15),
        (7.75, 43, 0.62, 0.58, -0.26), (8.20, 50, 0.56, 0.55, -0.16),
        (8.65, 59, 0.56, 0.62, -0.05), (9.10, 62, 0.62, 0.64, 0.05),
        (9.75, 48, 0.62, 0.60, -0.24), (10.20, 55, 0.56, 0.58, -0.14),
        (10.65, 64, 0.66, 0.65, 0.02), (11.15, 67, 0.76, 0.58, 0.10),
        # Phrase 3: sunlit blossoming rise, then softening
        (12.95, 41, 0.66, 0.64, -0.28), (13.40, 48, 0.62, 0.66, -0.18),
        (13.85, 57, 0.62, 0.70, -0.06), (14.30, 64, 0.62, 0.74, 0.06),
        (14.75, 43, 0.66, 0.70, -0.26), (15.20, 50, 0.62, 0.72, -0.16),
        (15.65, 59, 0.62, 0.76, -0.04), (16.10, 66, 0.66, 0.78, 0.08),
        (16.75, 45, 0.66, 0.64, -0.22), (17.25, 52, 0.66, 0.58, -0.12),
        (17.80, 60, 0.78, 0.52, -0.02),
        # Ending: gentle ritardando cadence
        (19.15, 48, 0.85, 0.50, -0.24), (19.74, 55, 0.85, 0.48, -0.12),
        (20.40, 62, 0.92, 0.45, 0.02), (21.22, 60, 1.35, 0.44, -0.16),
    ]
    for onset_s, note, dur_s, vel, pan in pizz_notes:
        mix_stereo(buf, synth_pizzicato(midi_hz(note), dur_s, vel, rng), sec_to_sample(onset_s), pan=pan)

    marimba_notes = [
        # Phrase 1 answer
        (2.55, 74, 1.15, 0.54, 0.26), (2.93, 78, 1.15, 0.58, 0.34), (3.33, 79, 1.45, 0.62, 0.20),
        # Phrase 2 sparkling counterpoint
        (6.18, 72, 1.10, 0.58, 0.24), (6.62, 76, 1.10, 0.62, 0.30), (7.10, 78, 1.25, 0.66, 0.18),
        (7.98, 79, 1.10, 0.68, 0.28), (8.42, 74, 1.05, 0.60, 0.16), (8.88, 81, 1.35, 0.72, 0.34),
        (10.00, 79, 1.10, 0.66, 0.25), (10.42, 76, 1.10, 0.62, 0.15), (10.90, 74, 1.45, 0.64, 0.22),
        # Phrase 3 luminous canopy bloom
        (13.15, 72, 1.20, 0.70, 0.20), (13.60, 76, 1.20, 0.75, 0.28), (14.05, 81, 1.30, 0.82, 0.35),
        (14.52, 83, 1.30, 0.85, 0.24), (14.55, 71, 1.25, 0.52, -0.06),
        (14.98, 79, 1.20, 0.80, 0.16), (15.42, 86, 1.45, 0.88, 0.32), (15.45, 74, 1.35, 0.54, 0.04),
        (15.88, 83, 1.25, 0.78, 0.22), (16.35, 78, 1.25, 0.72, 0.14),
        (16.98, 79, 1.30, 0.66, 0.26), (17.50, 76, 1.45, 0.60, 0.18),
        # Ending crystalline settle
        (19.44, 74, 1.35, 0.52, 0.22), (20.06, 78, 1.45, 0.50, 0.30),
        (20.82, 76, 1.65, 0.48, 0.18), (21.36, 72, 2.25, 0.46, 0.12), (21.43, 79, 2.25, 0.44, 0.28),
    ]
    for onset_s, note, dur_s, vel, pan in marimba_notes:
        mix_stereo(buf, synth_glass_marimba(midi_hz(note), dur_s, vel), sec_to_sample(onset_s), pan=pan)

    taps = [(0.026, 0.08, True), (0.054, 0.05, False)]
    buf = add_early_reflections(buf, taps, low_hz=180.0, high_hz=3800.0)
    finalize_and_write("garden_music.wav", buf, target_peak=0.72)


def synth_soil_tap(vel, rng):
    n = sec_to_sample(0.055)
    t = np.arange(n, dtype=np.float64) / SR
    f0 = float(rng.uniform(175.0, 310.0))
    thud = 0.34 * np.sin(2.0 * math.pi * f0 * t) * np.exp(-155.0 * t)
    earth = 0.38 * fft_band(rng.standard_normal(n), SR, 300.0, 1700.0, order=2) * np.exp(-130.0 * t)
    sig = thud + earth
    for _ in range(int(rng.integers(2, 5))):
        c_on = sec_to_sample(float(rng.uniform(0.001, 0.024)))
        c_len = sec_to_sample(float(rng.uniform(0.003, 0.007)))
        if c_on + c_len < n:
            crumb = fft_band(rng.standard_normal(c_len), SR, 1700.0, 5200.0, order=2)
            sig[c_on:c_on + c_len] += 0.25 * crumb * cosine_env(c_len, SR, 0.0006, 260.0, 0.0015)
    return sig * vel * cosine_env(n, SR, 0.001, 12.0, 0.012)


def synth_water_droplet(rng, amp=1.0):
    dur_s = float(rng.uniform(0.010, 0.022))
    n = sec_to_sample(dur_s)
    u = np.linspace(0.0, 1.0, n)
    f0 = float(rng.uniform(620.0, 2350.0))
    f_inst = f0 * (1.0 + float(rng.uniform(0.28, 0.55)) * (u ** 1.3))
    plink = np.sin(2.0 * math.pi * np.cumsum(f_inst) / SR) * cosine_env(n, SR, 0.001, 180.0, 0.004)
    splat = 0.45 * fft_band(rng.standard_normal(n), SR, 1400.0, 5800.0, order=2) * cosine_env(n, SR, 0.0008, 260.0, 0.003)
    return amp * (plink + splat)


def render_garden_fx():
    rng = np.random.default_rng(404)
    buf = np.zeros((TOTAL_SAMPLES, 2), dtype=np.float64)
    t = np.arange(TOTAL_SAMPLES, dtype=np.float64) / SR

    breeze_centers = [(2.1, 1.35, 0.85), (8.2, 1.55, 0.72), (12.6, 1.10, 0.48), (21.2, 1.45, 0.80)]
    for ch, ph in ((0, 0.0), (1, 1.7)):
        raw = rng.standard_normal(TOTAL_SAMPLES)
        leaf_mid = fft_band(raw, SR, 1250.0, 3600.0, order=2)
        leaf_crisp = fft_band(raw, SR, 3400.0, 8800.0, order=2)
        env = np.full(TOTAL_SAMPLES, 0.10, dtype=np.float64)
        for center_s, width_s, strength in breeze_centers:
            env += strength * np.exp(-0.5 * ((t - (center_s + 0.14 * ch)) / width_s) ** 2)
        flutter = 0.72 + 0.28 * np.sin(2.0 * math.pi * 2.3 * t + ph) * np.sin(2.0 * math.pi * 0.61 * t + 0.5 * ph)
        buf[:, ch] += (0.042 * leaf_mid + 0.026 * leaf_crisp) * env * flutter

    tap_events = [
        (0.58, 0.78, -0.22), (0.94, 0.64, -0.14), (1.36, 0.88, 0.08), (1.82, 0.72, 0.18), (2.28, 0.82, -0.06),
        (9.65, 0.70, 0.24), (10.18, 0.84, 0.12), (10.74, 0.62, -0.16), (18.60, 0.76, -0.20), (19.22, 0.68, 0.10),
    ]
    for onset_s, vel, pan in tap_events:
        mix_stereo(buf, synth_soil_tap(vel, rng), sec_to_sample(onset_s), pan=pan)

    for start_s, end_s, gain, pan_bias in ((3.05, 6.05, 1.0, -0.08), (14.10, 16.75, 0.78, 0.14)):
        n = sec_to_sample(end_s - start_s)
        lt = np.linspace(0.0, 1.0, n, dtype=np.float64)
        swell = np.sin(math.pi * np.clip(lt / 0.16, 0.0, 0.5)) ** 2 * np.cos(0.5 * math.pi * np.clip((lt - 0.82) / 0.18, 0.0, 1.0)) ** 2
        splash = (0.070 * fft_band(rng.standard_normal(n), SR, 450.0, 2400.0, order=2)
                  + 0.048 * fft_band(rng.standard_normal(n), SR, 2400.0, 7600.0, order=2)) * swell * gain
        mix_stereo(buf, splash, sec_to_sample(start_s), pan=pan_bias)
        for dt in rng.uniform(0.04, (end_s - start_s) + 0.85, int(68 * gain)):
            amp = gain * (0.85 if dt < (end_s - start_s) else 0.42) * rng.uniform(0.45, 1.05)
            mix_stereo(buf, synth_water_droplet(rng, amp=amp), sec_to_sample(start_s + dt), pan=pan_bias + rng.uniform(-0.35, 0.35))

    finalize_and_write("garden_fx.wav", buf, target_peak=0.65)


if __name__ == "__main__":
    render_trail_music()
    render_trail_fx()
    render_garden_music()
    render_garden_fx()
