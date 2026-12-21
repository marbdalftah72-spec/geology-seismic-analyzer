"""Event detection and phase picking from waveform samples."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from .models import PhasePick
from .validation import require_positive
from .waveform import Waveform, remove_mean, rms, sta_lta


@dataclass
class Detection:
    index: int
    time_s: float
    ratio: float
    amplitude: float


def detect_onsets(waveform: Waveform, sta_s=0.5, lta_s=5.0, threshold=4.0,
                  min_separation_s=2.0) -> list[Detection]:
    require_positive(threshold, "threshold")
    sr = waveform.sampling_rate_hz
    sta = max(1, int(sta_s * sr)); lta = max(sta + 1, int(lta_s * sr))
    ratios = sta_lta(remove_mean(waveform.samples), sta, lta)
    detections, last = [], -10 ** 9
    for i, ratio in enumerate(ratios):
        # Skip the LTA warm-up so early noise cannot trigger.
        if i < lta:
            continue
        if ratio >= threshold and (i - last) >= min_separation_s * sr:
            detections.append(Detection(i, waveform.start_offset_s + i / sr, ratio,
                                        abs(waveform.samples[i])))
            last = i
    return detections


def first_onset(waveform: Waveform, **kwargs) -> Detection | None:
    found = detect_onsets(waveform, **kwargs)
    return found[0] if found else None


def threshold_pick(waveform: Waveform, fraction_of_peak=0.1) -> Detection | None:
    if not (0 < fraction_of_peak < 1):
        raise ValueError("fraction_of_peak in (0, 1)")
    peak = max(abs(x) for x in waveform.samples)
    level = fraction_of_peak * peak
    for i, x in enumerate(waveform.samples):
        if abs(x) >= level:
            return Detection(i, waveform.start_offset_s + i / waveform.sampling_rate_hz,
                             abs(x) / level if level else 0.0, abs(x))
    return None


def refine_pick_aic(waveform: Waveform, approx_index: int, window: int = 200) -> int:
    """Akaike Information Criterion refinement around an approximate pick."""
    import math
    samples = waveform.samples
    lo = max(1, approx_index - window); hi = min(len(samples) - 1, approx_index + window)
    if hi <= lo:
        return approx_index
    best_i, best_val = approx_index, math.inf
    segment = samples[lo:hi + 1]
    for k in range(1, len(segment)):
        left, right = segment[:k], segment[k:]
        def var(xs):
            m = sum(xs) / len(xs)
            return sum((x - m) ** 2 for x in xs) / len(xs) + 1e-18
        val = k * math.log(var(left)) + (len(segment) - k) * math.log(var(right))
        if val < best_val:
            best_val, best_i = val, lo + k
    return best_i


def make_pick(waveform: Waveform, detection: Detection, phase="P",
              origin: datetime | None = None) -> PhasePick:
    origin = origin or datetime(2026, 1, 1, tzinfo=timezone.utc)
    sr = waveform.sampling_rate_hz
    noise = waveform.samples[:max(1, detection.index - int(sr))]
    signal = waveform.samples[detection.index:detection.index + int(sr)] or [detection.amplitude]
    snr = rms(signal) / rms(noise) if noise and rms(noise) else 0.0
    return PhasePick(waveform.station_code, phase,
                     origin + timedelta(seconds=detection.time_s),
                     amplitude=detection.amplitude, snr=snr)


def associate_detections(detections_by_station: dict[str, list[Detection]],
                         max_spread_s: float = 30.0) -> list[dict]:
    """Greedy association: group earliest detections within a time window."""
    require_positive(max_spread_s, "max_spread_s")
    pool = [(d.time_s, station, d) for station, ds in detections_by_station.items() for d in ds]
    pool.sort(key=lambda item: item[0])
    groups, used = [], set()
    for idx, (t, station, det) in enumerate(pool):
        if idx in used:
            continue
        group = [(station, det)]; used.add(idx); seen = {station}
        for j, (t2, station2, det2) in enumerate(pool):
            if j in used or station2 in seen:
                continue
            if abs(t2 - t) <= max_spread_s:
                group.append((station2, det2)); used.add(j); seen.add(station2)
        groups.append({"start_s": t, "stations": [s for s, _ in group],
                       "detections": [d for _, d in group], "count": len(group)})
    return groups


def quality_grade(snr: float, station_count: int) -> str:
    if snr >= 10 and station_count >= 6: return "A"
    if snr >= 5 and station_count >= 4: return "B"
    if snr >= 2 and station_count >= 3: return "C"
    return "D"
