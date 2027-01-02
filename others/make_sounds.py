"""Synthesize original Fingerfling sound effects as 16-bit PCM WAV files.

Run from anywhere:
  python others/make_sounds.py

Writes all game sound effects into assets/sounds/ using only the Python
standard library so every asset is deterministic and self-contained.
"""

from array import array
from math import exp, pi, sin, tau
from pathlib import Path
from random import Random
import wave

SOUNDS = Path(__file__).resolve().parents[1] / "assets" / "sounds"
RATE = 44100


def _envelope(t: float, attack: float, decay: float) -> float:
    up = min(1.0, t / attack) if attack > 0 else 1.0
    return up * exp(-t / decay)


def _smooth_edges(samples: list[float], fade_ms: float = 4.0) -> list[float]:
    count = min(len(samples) // 2, round(RATE * fade_ms / 1000))
    for i in range(count):
        gain = i / count
        samples[i] *= gain
        samples[-1 - i] *= gain
    return samples


def _normalize(samples: list[float], peak: float = 0.85) -> list[float]:
    top = max((abs(s) for s in samples), default=0.0)
    if top <= 1e-9:
        return samples
    scale = peak / top
    return [s * scale for s in samples]


def _lowpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1 / (tau * cutoff_hz)
    dt = 1 / RATE
    alpha = dt / (rc + dt)
    out = [0.0] * len(samples)
    prev = 0.0
    for i, x in enumerate(samples):
        prev += alpha * (x - prev)
        out[i] = prev
    return out


def _highpass(samples: list[float], cutoff_hz: float) -> list[float]:
    rc = 1 / (tau * cutoff_hz)
    dt = 1 / RATE
    alpha = rc / (rc + dt)
    out = [0.0] * len(samples)
    prev_y = prev_x = 0.0
    for i, x in enumerate(samples):
        y = alpha * (prev_y + x - prev_x)
        out[i] = y
        prev_y, prev_x = y, x
    return out


def _bandpass(samples: list[float], low_hz: float, high_hz: float) -> list[float]:
    return _lowpass(_highpass(samples, low_hz), high_hz)


def _noise(length: int, seed: int) -> list[float]:
    rng = Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(length)]


def _mix(dest: list[float], src: list[float], offset_s: float = 0.0, gain: float = 1.0) -> None:
    start = round(offset_s * RATE)
    for i, value in enumerate(src):
        idx = start + i
        if 0 <= idx < len(dest):
            dest[idx] += value * gain


def _sweep(duration: float, f0: float, f1: float, attack: float, decay: float,
           harmonic: float = 0.0, mode: str = "exp") -> list[float]:
    n = round(duration * RATE)
    out = [0.0] * n
    phase = 0.0
    for i in range(n):
        t = i / RATE
        u = i / max(1, n - 1)
        freq = f0 * ((f1 / f0) ** u) if mode == "exp" else f0 + (f1 - f0) * u
        phase += tau * freq / RATE
        tone = sin(phase) + harmonic * sin(phase * 2.0)
        out[i] = tone * _envelope(t, attack, decay)
    return out


def _note(duration: float, freq: float, attack: float = 0.006, decay: float = 0.18,
          overtones: tuple[tuple[float, float], ...] = ((2.0, 0.25), (3.0, 0.08))) -> list[float]:
    n = round(duration * RATE)
    out = [0.0] * n
    for i in range(n):
        t = i / RATE
        val = sin(tau * freq * t)
        for mult, amp in overtones:
            val += amp * sin(tau * freq * mult * t) * exp(-t / (decay * 0.65))
        out[i] = val * _envelope(t, attack, decay)
    return out


def _click() -> list[float]:
    buf = [0.0] * round(0.075 * RATE)
    _mix(buf, _sweep(0.065, 640, 920, 0.002, 0.018, harmonic=0.25), 0.0, 1.0)
    _mix(buf, _note(0.05, 1320, 0.001, 0.012, ()), 0.0, 0.3)
    return _normalize(_smooth_edges(buf), 0.72)


def _grab() -> list[float]:
    buf = [0.0] * round(0.14 * RATE)
    _mix(buf, _sweep(0.13, 185, 345, 0.005, 0.042, harmonic=0.3), 0.0, 1.0)
    puff = _bandpass(_noise(round(0.06 * RATE), 11), 600, 1800)
    _mix(buf, [puff[i] * _envelope(i / RATE, 0.004, 0.018) for i in range(len(puff))], 0.0, 0.22)
    return _normalize(_smooth_edges(buf), 0.75)


def _cancel() -> list[float]:
    buf = [0.0] * round(0.15 * RATE)
    _mix(buf, _sweep(0.14, 310, 145, 0.005, 0.048, harmonic=0.2), 0.0, 1.0)
    return _normalize(_smooth_edges(buf), 0.68)


def _launch() -> list[float]:
    n = round(0.28 * RATE)
    buf = [0.0] * n
    # Elastic snap + airy upward whoosh.
    _mix(buf, _sweep(0.16, 155, 470, 0.003, 0.045, harmonic=0.35), 0.0, 0.9)
    _mix(buf, _sweep(0.22, 260, 620, 0.01, 0.065, harmonic=0.15), 0.02, 0.55)
    raw = _bandpass(_noise(n, 21), 500, 2600)
    whoosh = [raw[i] * sin(pi * min(1.0, (i / RATE) / 0.24)) * exp(-(i / RATE) / 0.11)
              for i in range(n)]
    _mix(buf, whoosh, 0.015, 0.45)
    return _normalize(_smooth_edges(buf), 0.85)


def _dash() -> list[float]:
    n = round(0.26 * RATE)
    buf = [0.0] * n
    _mix(buf, _sweep(0.22, 360, 1480, 0.004, 0.075, harmonic=0.25), 0.0, 0.95)
    _mix(buf, _sweep(0.18, 720, 2200, 0.008, 0.055), 0.015, 0.4)
    air = _bandpass(_noise(n, 31), 1200, 5200)
    _mix(buf, [air[i] * _envelope(i / RATE, 0.015, 0.08) for i in range(n)], 0.0, 0.4)
    return _normalize(_smooth_edges(buf), 0.84)


def _trio() -> list[float]:
    buf = [0.0] * round(0.28 * RATE)
    for idx, (offset, f0, f1) in enumerate(((0.0, 660, 1046), (0.05, 830, 1318), (0.10, 990, 1568))):
        _mix(buf, _sweep(0.13, f0, f1, 0.003, 0.036, harmonic=0.22), offset, 0.85 + idx * 0.08)
    return _normalize(_smooth_edges(buf), 0.82)


def _boulder() -> list[float]:
    n = round(0.34 * RATE)
    buf = [0.0] * n
    _mix(buf, _sweep(0.26, 620, 95, 0.005, 0.095, harmonic=0.2), 0.0, 0.85)
    _mix(buf, _sweep(0.28, 175, 58, 0.01, 0.11, harmonic=0.35), 0.03, 0.95)
    rumble = _lowpass(_noise(n, 41), 420)
    _mix(buf, [rumble[i] * _envelope(i / RATE, 0.01, 0.11) for i in range(n)], 0.0, 0.5)
    return _normalize(_smooth_edges(buf), 0.86)


def _nova() -> list[float]:
    n = round(0.48 * RATE)
    buf = [0.0] * n
    _mix(buf, _sweep(0.36, 160, 34, 0.004, 0.14, harmonic=0.3), 0.0, 1.0)
    boom = _lowpass(_noise(n, 51), 950)
    _mix(buf, [boom[i] * _envelope(i / RATE, 0.005, 0.15) for i in range(n)], 0.0, 0.85)
    shimmer = _highpass(_noise(n, 52), 2600)
    _mix(buf, [shimmer[i] * _envelope(i / RATE, 0.02, 0.12) for i in range(n)], 0.015, 0.25)
    _mix(buf, _sweep(0.24, 960, 320, 0.006, 0.075), 0.01, 0.28)
    return _normalize(_smooth_edges(buf), 0.88)


def _impact() -> list[float]:
    n = round(0.12 * RATE)
    buf = [0.0] * n
    _mix(buf, _sweep(0.10, 155, 56, 0.002, 0.032, harmonic=0.18), 0.0, 1.0)
    thump = _lowpass(_noise(n, 61), 520)
    _mix(buf, [thump[i] * _envelope(i / RATE, 0.002, 0.028) for i in range(n)], 0.0, 0.6)
    return _normalize(_smooth_edges(buf), 0.78)


def _wood() -> list[float]:
    n = round(0.22 * RATE)
    buf = [0.0] * n
    # Hollow woody knock + splintering snaps.
    _mix(buf, _sweep(0.11, 290, 165, 0.002, 0.028, harmonic=0.3), 0.0, 0.85)
    _mix(buf, _note(0.09, 430, 0.001, 0.022, ((1.62, 0.45),)), 0.0, 0.55)
    crack = _bandpass(_noise(n, 71), 450, 2600)
    _mix(buf, [crack[i] * _envelope(i / RATE, 0.001, 0.035) for i in range(n)], 0.0, 0.95)
    for seed, offset, amp in ((72, 0.038, 0.45), (73, 0.076, 0.28)):
        sub = round(0.055 * RATE)
        splinter = _bandpass(_noise(sub, seed), 700, 3400)
        _mix(buf, [splinter[i] * _envelope(i / RATE, 0.001, 0.014) for i in range(sub)], offset, amp)
    return _normalize(_smooth_edges(buf), 0.82)


def _glass() -> list[float]:
    n = round(0.30 * RATE)
    buf = [0.0] * n
    # High crystalline crack + sparkling glass shards.
    crisp = _highpass(_noise(round(0.08 * RATE), 81), 3200)
    _mix(buf, [crisp[i] * _envelope(i / RATE, 0.001, 0.018) for i in range(len(crisp))], 0.0, 0.75)
    shards = (
        (0.000, 2640, 0.055, 0.50),
        (0.008, 3720, 0.065, 0.48),
        (0.022, 4880, 0.060, 0.42),
        (0.044, 3190, 0.070, 0.36),
        (0.072, 5420, 0.055, 0.32),
        (0.105, 4150, 0.065, 0.24),
    )
    for offset, freq, decay, amp in shards:
        _mix(buf, _note(0.16, freq, 0.001, decay, ((1.47, 0.35), (2.23, 0.18))), offset, amp)
    return _normalize(_smooth_edges(buf), 0.80)


def _metal() -> list[float]:
    n = round(0.36 * RATE)
    buf = [0.0] * n
    # Sharp strike + metallic inharmonic clang.
    strike = _bandpass(_noise(round(0.06 * RATE), 91), 1100, 4800)
    _mix(buf, [strike[i] * _envelope(i / RATE, 0.001, 0.014) for i in range(len(strike))], 0.0, 0.65)
    partials = ((460, 0.14, 0.75), (728, 0.13, 0.60), (1185, 0.11, 0.45),
                (1840, 0.09, 0.32), (2690, 0.07, 0.18))
    for freq, decay, amp in partials:
        _mix(buf, _note(0.34, freq, 0.001, decay, ()), 0.0, amp)
    return _normalize(_smooth_edges(buf), 0.82)


def _pig() -> list[float]:
    n = round(0.24 * RATE)
    buf = [0.0] * n
    # Playful comic squeak followed by a crisp bubble pop.
    _mix(buf, _sweep(0.11, 430, 790, 0.004, 0.045, harmonic=0.28), 0.0, 0.85)
    _mix(buf, _sweep(0.09, 760, 320, 0.003, 0.032, harmonic=0.2), 0.07, 0.65)
    _mix(buf, _sweep(0.055, 290, 980, 0.001, 0.014), 0.125, 0.75)
    return _normalize(_smooth_edges(buf), 0.84)


def _win() -> list[float]:
    # Brief 70 ms lead-in lets the final pig pop register cleanly first.
    buf = [0.0] * round(0.92 * RATE)
    melody = (
        (0.07, 523.25, 0.24, 0.11, 0.72),  # C5
        (0.19, 659.25, 0.24, 0.11, 0.78),  # E5
        (0.31, 783.99, 0.26, 0.13, 0.84),  # G5
        (0.43, 1046.50, 0.46, 0.22, 1.00), # C6
        (0.43, 523.25, 0.46, 0.22, 0.45),  # C5 warmth
    )
    for offset, freq, dur, decay, amp in melody:
        _mix(buf, _note(dur, freq, 0.005, decay, ((2.0, 0.28), (3.0, 0.10))), offset, amp)
    return _normalize(_smooth_edges(buf, 6.0), 0.85)


def _lose() -> list[float]:
    buf = [0.0] * round(0.80 * RATE)
    steps = (
        (0.04, 392.00, 370.00, 0.20, 0.09, 0.78),  # G4 -> F#4
        (0.24, 349.23, 329.63, 0.20, 0.09, 0.75),  # F4 -> E4
        (0.44, 311.13, 246.94, 0.34, 0.15, 0.85),  # Eb4 -> B3 sigh
    )
    for offset, f0, f1, dur, decay, amp in steps:
        _mix(buf, _sweep(dur, f0, f1, 0.008, decay, harmonic=0.22, mode="linear"), offset, amp)
    return _normalize(_smooth_edges(buf, 6.0), 0.80)


GENERATORS = {
    "click": _click,
    "grab": _grab,
    "cancel": _cancel,
    "launch": _launch,
    "dash": _dash,
    "trio": _trio,
    "boulder": _boulder,
    "nova": _nova,
    "impact": _impact,
    "wood": _wood,
    "glass": _glass,
    "metal": _metal,
    "pig": _pig,
    "win": _win,
    "lose": _lose,
}


def write_wav(path: Path, samples: list[float]) -> None:
    pcm = array("h", (max(-32767, min(32767, round(sample * 32767))) for sample in samples))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(RATE)
        wav.writeframes(pcm.tobytes())


def main() -> None:
    SOUNDS.mkdir(parents=True, exist_ok=True)
    for name, builder in GENERATORS.items():
        write_wav(SOUNDS / f"{name}.wav", builder())


if __name__ == "__main__":
    main()
