"""In-memory event catalog: CRUD, filtering, statistics, sequences."""
from __future__ import annotations

import math
import statistics
from collections import Counter
from datetime import datetime, timedelta

from .errors import DuplicateError, NotFoundError
from .geo import haversine_km
from .magnitude import energy_joules, equivalent_magnitude, magnitude_class
from .models import SeismicEvent
from .validation import parse_datetime, require_positive


class EventCatalog:
    def __init__(self, events=None):
        self._events: dict[str, SeismicEvent] = {}
        for event in events or []:
            self.add(event)

    def __len__(self): return len(self._events)
    def __iter__(self): return iter(self.all())
    def __contains__(self, event_id): return event_id in self._events

    def add(self, event: SeismicEvent, *, replace: bool = False) -> SeismicEvent:
        if event.event_id in self._events and not replace:
            raise DuplicateError(f"event {event.event_id} already exists")
        self._events[event.event_id] = event
        return event

    def get(self, event_id: str) -> SeismicEvent:
        try:
            return self._events[event_id]
        except KeyError as exc:
            raise NotFoundError(f"event {event_id} not found") from exc

    def remove(self, event_id: str) -> SeismicEvent:
        event = self.get(event_id); del self._events[event_id]; return event

    def all(self) -> list[SeismicEvent]:
        return sorted(self._events.values(), key=lambda e: e.origin_time)

    def filter(self, *, min_magnitude=None, max_magnitude=None, start=None, end=None,
               region_contains=None, event_type=None, depth_class=None,
               centre=None, radius_km=None, reviewed=None) -> list[SeismicEvent]:
        start_dt = parse_datetime(start) if start else None
        end_dt = parse_datetime(end) if end else None
        if radius_km is not None:
            require_positive(radius_km, "radius_km")
            if centre is None:
                raise ValueError("radius_km requires centre=(lat, lon)")
        out = []
        for e in self.all():
            if min_magnitude is not None and e.magnitude < min_magnitude: continue
            if max_magnitude is not None and e.magnitude > max_magnitude: continue
            if start_dt and e.origin_time < start_dt: continue
            if end_dt and e.origin_time > end_dt: continue
            if region_contains and region_contains.lower() not in e.region.lower(): continue
            if event_type and e.event_type != event_type: continue
            if depth_class and e.depth_class != depth_class: continue
            if reviewed is not None and e.reviewed != reviewed: continue
            if centre is not None and radius_km is not None:
                if haversine_km(centre[0], centre[1], e.latitude, e.longitude) > radius_km: continue
            out.append(e)
        return out

    def largest(self, n: int = 10) -> list[SeismicEvent]:
        return sorted(self._events.values(), key=lambda e: e.magnitude, reverse=True)[:n]

    def nearest(self, lat, lon, n: int = 5) -> list[tuple[SeismicEvent, float]]:
        ranked = sorted(((e, haversine_km(lat, lon, e.latitude, e.longitude))
                         for e in self._events.values()), key=lambda pair: pair[1])
        return ranked[:n]

    def statistics(self) -> dict:
        events = self.all()
        if not events:
            return {"count": 0}
        mags = [e.magnitude for e in events]
        depths = [e.depth_km for e in events]
        span_days = max(0.0, (events[-1].origin_time - events[0].origin_time).total_seconds() / 86400)
        return {
            "count": len(events),
            "magnitude_min": min(mags), "magnitude_max": max(mags),
            "magnitude_mean": statistics.fmean(mags),
            "magnitude_median": statistics.median(mags),
            "depth_mean_km": statistics.fmean(depths),
            "depth_max_km": max(depths),
            "total_energy_joules": sum(energy_joules(m) for m in mags),
            "equivalent_magnitude": equivalent_magnitude(mags),
            "by_class": dict(Counter(magnitude_class(m) for m in mags)),
            "by_depth_class": dict(Counter(e.depth_class for e in events)),
            "by_type": dict(Counter(e.event_type for e in events)),
            "by_region": dict(Counter(e.region for e in events).most_common(10)),
            "first_event": events[0].origin_time.isoformat(),
            "last_event": events[-1].origin_time.isoformat(),
            "span_days": span_days,
            "events_per_year": (len(events) / (span_days / 365.25)) if span_days else float(len(events)),
            "reviewed_fraction": sum(e.reviewed for e in events) / len(events),
        }

    def magnitude_frequency(self, bin_width: float = 0.5) -> list[dict]:
        require_positive(bin_width, "bin_width")
        if not self._events: return []
        mags = [e.magnitude for e in self._events.values()]
        lo = math.floor(min(mags) / bin_width) * bin_width
        hi = math.ceil(max(mags) / bin_width) * bin_width
        rows, edge = [], lo
        while edge < hi - 1e-9:
            count = sum(1 for m in mags if edge <= m < edge + bin_width)
            cumulative = sum(1 for m in mags if m >= edge)
            rows.append({"bin_start": round(edge, 3), "bin_end": round(edge + bin_width, 3),
                         "count": count, "cumulative_ge": cumulative})
            edge += bin_width
        return rows

    def b_value(self, completeness_magnitude: float) -> dict:
        """Gutenberg-Richter b-value by the Aki maximum-likelihood estimator."""
        mags = [e.magnitude for e in self._events.values() if e.magnitude >= completeness_magnitude]
        if len(mags) < 2:
            raise ValueError("need at least 2 events at/above completeness magnitude")
        mean_mag = statistics.fmean(mags)
        denom = mean_mag - completeness_magnitude
        if denom <= 0:
            raise ValueError("mean magnitude must exceed completeness magnitude")
        b = math.log10(math.e) / denom
        a = math.log10(len(mags)) + b * completeness_magnitude
        return {"b_value": b, "a_value": a, "n": len(mags),
                "completeness_magnitude": completeness_magnitude, "mean_magnitude": mean_mag}

    def aftershocks(self, mainshock_id: str, radius_km: float = 100.0,
                    days: float = 30.0) -> list[SeismicEvent]:
        main = self.get(mainshock_id)
        require_positive(radius_km, "radius_km"); require_positive(days, "days")
        window_end = main.origin_time + timedelta(days=days)
        return [e for e in self.all() if e.event_id != main.event_id
                and main.origin_time < e.origin_time <= window_end
                and haversine_km(main.latitude, main.longitude, e.latitude, e.longitude) <= radius_km]

    def foreshocks(self, mainshock_id: str, radius_km: float = 100.0,
                   days: float = 30.0) -> list[SeismicEvent]:
        main = self.get(mainshock_id)
        window_start = main.origin_time - timedelta(days=days)
        return [e for e in self.all() if e.event_id != main.event_id
                and window_start <= e.origin_time < main.origin_time
                and haversine_km(main.latitude, main.longitude, e.latitude, e.longitude) <= radius_km]

    def decluster(self, radius_km: float = 50.0, days: float = 30.0) -> list[SeismicEvent]:
        """Keep only events that are not aftershocks of an earlier larger event."""
        kept: list[SeismicEvent] = []
        for event in sorted(self._events.values(), key=lambda e: -e.magnitude):
            is_aftershock = any(
                other.origin_time < event.origin_time <= other.origin_time + timedelta(days=days)
                and haversine_km(other.latitude, other.longitude, event.latitude, event.longitude) <= radius_km
                for other in kept)
            if not is_aftershock:
                kept.append(event)
        return sorted(kept, key=lambda e: e.origin_time)

    def monthly_counts(self) -> dict[str, int]:
        return dict(sorted(Counter(e.origin_time.strftime("%Y-%m") for e in self._events.values()).items()))


def omori_rate(days_since_mainshock: float, k: float = 100.0, c: float = 0.1, p: float = 1.1) -> float:
    """Omori-Utsu aftershock rate n(t) = K / (t + c)^p."""
    if days_since_mainshock < 0: raise ValueError("time must be non-negative")
    require_positive(k, "k"); require_positive(c, "c"); require_positive(p, "p")
    return k / (days_since_mainshock + c) ** p


def bath_largest_aftershock_magnitude(mainshock_magnitude: float) -> float:
    """Bath's law: largest aftershock is typically ~1.2 units smaller."""
    return round(mainshock_magnitude - 1.2, 2)
