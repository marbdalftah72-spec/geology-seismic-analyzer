"""Waveform container, signal processing and spectral analysis."""
from __future__ import annotations

import cmath
import math
import random
import statistics
from dataclasses import dataclass

from .validation import require_positive, validate_samples


@dataclass
class Waveform:
    samples: list[float]
    sampling_rate_hz: float = 100.0
    station_code: str = "XX001"
    channel: str = "HHZ"
    start_offset_s: float = 0.0

    def __post_init__(self):
        self.samples = validate_samples(self.samples)
        self.sampling_rate_hz = require_positive(self.sampling_rate_hz, "sampling_rate_hz")

    @property
    def duration_s(self) -> float:
        return len(self.samples) / self.sampling_rate_hz

    @property
    def dt(self) -> float:
        return 1.0 / self.sampling_rate_hz

    def times(self) -> list[float]:
        return [self.start_offset_s + i * self.dt for i in range(len(self.samples))]

    def slice_seconds(self, start_s: float, end_s: float) -> "Waveform":
        if end_s <= start_s:
            raise ValueError("end_s must exceed start_s")
        i0 = max(0, int(start_s * self.sampling_rate_hz))
        i1 = min(len(self.samples), int(end_s * self.sampling_rate_hz))
        if i1 <= i0:
            raise ValueError("empty slice")
        return Waveform(self.samples[i0:i1], self.sampling_rate_hz, self.station_code,
                        self.channel, self.start_offset_s + i0 * self.dt)


def mean(xs): return statistics.fmean(validate_samples(xs))
def rms(xs):
    v = validate_samples(xs); return math.sqrt(sum(x * x for x in v) / len(v))
def peak(xs): return max(abs(x) for x in validate_samples(xs))
def peak_to_peak(xs):
    v = validate_samples(xs); return max(v) - min(v)
def variance(xs): return statistics.pvariance(validate_samples(xs))
def stddev(xs): return statistics.pstdev(validate_samples(xs))


def remove_mean(xs) -> list[float]:
    v = validate_samples(xs); m = statistics.fmean(v); return [x - m for x in v]


def detrend(xs) -> list[float]:
    """Remove a least-squares linear trend."""
    v = validate_samples(xs); n = len(v)
    if n < 2: return [0.0] * n
    sx = n * (n - 1) / 2; sxx = (n - 1) * n * (2 * n - 1) / 6
    sy = sum(v); sxy = sum(i * y for i, y in enumerate(v))
    denom = n * sxx - sx * sx
    slope = (n * sxy - sx * sy) / denom if denom else 0.0
    intercept = (sy - slope * sx) / n
    return [y - (intercept + slope * i) for i, y in enumerate(v)]


def moving_average(xs, window: int) -> list[float]:
    v = validate_samples(xs)
    if window < 1: raise ValueError("window must be >= 1")
    out, running = [], 0.0
    for i, x in enumerate(v):
        running += x
        if i >= window: running -= v[i - window]
        out.append(running / min(i + 1, window))
    return out


def difference(xs) -> list[float]:
    v = validate_samples(xs)
    return [0.0] + [v[i] - v[i - 1] for i in range(1, len(v))]


def cumulative_sum(xs, dt: float = 1.0) -> list[float]:
    require_positive(dt, "dt"); total = 0.0; out = []
    for x in validate_samples(xs):
        total += x * dt; out.append(total)
    return out


def normalize(xs) -> list[float]:
    v = validate_samples(xs); p = peak(v)
    return [x / p for x in v] if p else list(v)


def taper(xs, fraction: float = 0.1) -> list[float]:
    """Cosine taper on both ends."""
    v = validate_samples(xs)
    if not (0 <= fraction <= 0.5): raise ValueError("fraction in [0, 0.5]")
    n = len(v); m = int(n * fraction); out = list(v)
    for i in range(m):
        w = 0.5 * (1 - math.cos(math.pi * i / max(1, m)))
        out[i] *= w; out[n - 1 - i] *= w
    return out


def envelope(xs, window: int = 21) -> list[float]:
    return moving_average([abs(x) for x in validate_samples(xs)], window)


def sta_lta(xs, sta_samples: int, lta_samples: int) -> list[float]:
    """Classic recursive-free STA/LTA characteristic function."""
    v = validate_samples(xs)
    if sta_samples < 1 or lta_samples <= sta_samples:
        raise ValueError("need 1 <= sta < lta")
    sq = [x * x for x in v]
    sta = moving_average(sq, sta_samples); lta = moving_average(sq, lta_samples)
    return [s / l if l > 0 else 0.0 for s, l in zip(sta, lta)]


def _fft(values):
    """Iterative radix-2 FFT for power-of-two lengths."""
    n = len(values)
    j = 0
    a = list(values)
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit; bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        ang = -2j * math.pi / length
        wlen = cmath.exp(ang)
        for i in range(0, n, length):
            w = 1 + 0j
            for k in range(length // 2):
                u = a[i + k]; v = a[i + k + length // 2] * w
                a[i + k] = u + v; a[i + k + length // 2] = u - v
                w *= wlen
        length <<= 1
    return a


def dft_magnitudes(xs) -> list[float]:
    """FFT magnitudes (radix-2 fast path, direct DFT otherwise)."""
    v = validate_samples(xs); n = len(v)
    if n > 16384: raise ValueError("spectrum limited to 16384 samples; slice first")
    if n & (n - 1) == 0:
        spectrum = _fft([complex(x, 0) for x in v])
        return [abs(spectrum[k]) / n for k in range(n // 2 + 1)]
    out = []
    for k in range(n // 2 + 1):
        total = sum(v[t] * cmath.exp(-2j * math.pi * k * t / n) for t in range(n))
        out.append(abs(total) / n)
    return out


def dominant_frequency(xs, sampling_rate_hz: float) -> tuple[float, float]:
    require_positive(sampling_rate_hz, "sampling_rate_hz")
    mags = dft_magnitudes(remove_mean(xs))
    if len(mags) < 2: return 0.0, 0.0
    k = max(range(1, len(mags)), key=lambda i: mags[i])
    return k * sampling_rate_hz / len(validate_samples(xs)), mags[k]


def spectral_centroid(xs, sampling_rate_hz: float) -> float:
    mags = dft_magnitudes(remove_mean(xs)); n = len(validate_samples(xs))
    denom = sum(mags)
    if denom == 0: return 0.0
    return sum((k * sampling_rate_hz / n) * m for k, m in enumerate(mags)) / denom


def band_energy_ratio(xs, sampling_rate_hz, lo_hz, hi_hz) -> float:
    if lo_hz < 0 or hi_hz <= lo_hz: raise ValueError("need 0 <= lo < hi")
    mags = dft_magnitudes(remove_mean(xs)); n = len(validate_samples(xs))
    total = sum(m * m for m in mags)
    if total == 0: return 0.0
    band = sum(m * m for k, m in enumerate(mags) if lo_hz <= k * sampling_rate_hz / n <= hi_hz)
    return band / total


def zero_crossing_rate(xs) -> float:
    v = validate_samples(xs)
    if len(v) < 2: return 0.0
    return sum(1 for a, b in zip(v, v[1:]) if (a < 0) != (b < 0)) / (len(v) - 1)


def signal_to_noise(signal_xs, noise_xs) -> float:
    n = rms(noise_xs)
    if n == 0: raise ValueError("noise RMS is zero")
    return rms(signal_xs) / n


def spectrogram(xs, sampling_rate_hz, window: int = 128, hop: int = 64) -> list[dict]:
    v = validate_samples(xs)
    if window < 8 or hop < 1: raise ValueError("window >= 8 and hop >= 1")
    frames = []
    for start in range(0, max(1, len(v) - window + 1), hop):
        frame = v[start:start + window]
        if len(frame) < window: break
        freq, amp = dominant_frequency(frame, sampling_rate_hz)
        frames.append({"start_s": start / sampling_rate_hz, "dominant_hz": freq,
                       "amplitude": amp, "rms": rms(frame)})
    return frames


def generate_synthetic(duration_s=30.0, sampling_rate_hz=100.0, p_arrival_s=5.0,
                       s_arrival_s=9.0, magnitude=5.0, noise=0.02, seed=42) -> Waveform:
    """Synthetic seismogram: noise + P wave train + larger S wave train."""
    require_positive(duration_s, "duration_s"); require_positive(sampling_rate_hz, "sampling_rate_hz")
    if not (0 <= p_arrival_s < s_arrival_s < duration_s):
        raise ValueError("need 0 <= P < S < duration")
    rng = random.Random(seed)
    n = int(duration_s * sampling_rate_hz)
    amp = 10 ** (0.5 * (magnitude - 5.0))
    samples = []
    for i in range(n):
        t = i / sampling_rate_hz
        v = rng.gauss(0, noise)
        if t >= p_arrival_s:
            env = math.exp(-(t - p_arrival_s) / 4.0) * (1 - math.exp(-(t - p_arrival_s) * 3))
            v += 0.35 * amp * env * math.sin(2 * math.pi * 6.0 * (t - p_arrival_s))
        if t >= s_arrival_s:
            env = math.exp(-(t - s_arrival_s) / 7.0) * (1 - math.exp(-(t - s_arrival_s) * 2))
            v += 1.0 * amp * env * math.sin(2 * math.pi * 2.5 * (t - s_arrival_s))
        samples.append(v)
    return Waveform(samples, sampling_rate_hz)


def waveform_summary(w: Waveform) -> dict:
    freq, amp = dominant_frequency(w.samples[:512], w.sampling_rate_hz)
    return {"station": w.station_code, "channel": w.channel, "samples": len(w.samples),
            "duration_s": round(w.duration_s, 4), "sampling_rate_hz": w.sampling_rate_hz,
            "mean": mean(w.samples), "rms": rms(w.samples), "peak": peak(w.samples),
            "peak_to_peak": peak_to_peak(w.samples), "stddev": stddev(w.samples),
            "dominant_hz": freq, "dominant_amplitude": amp,
            "zero_crossing_rate": zero_crossing_rate(w.samples)}
