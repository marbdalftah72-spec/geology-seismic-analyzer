"""Seeded synthetic catalogs, aftershock sequences and networks."""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

from .catalog import EventCatalog
from .geo import destination_point
from .models import SeismicEvent, Station
from .validation import require_int_range, require_positive
from .waveform import Waveform, generate_synthetic

REGIONS = ["Aleutian Arc", "Hindu Kush", "Central Chile", "Honshu", "Mindanao",
           "South Sandwich", "Banda Sea", "Kuril Islands", "Vanuatu", "Sumatra"]


def _gr_magnitude(rng: random.Random, min_mag: float, max_mag: float, b: float = 1.0) -> float:
    """Sample a Gutenberg-Richter magnitude by inverse transform."""
    u = rng.random()
    beta = b * math.log(10)
    mag = min_mag - math.log(1 - u * (1 - math.exp(-beta * (max_mag - min_mag)))) / beta
    return round(min(max_mag, mag), 2)


def generate_catalog(n: int = 100, seed: int = 42, centre=(35.0, 140.0),
                     spread_deg: float = 8.0, min_magnitude: float = 3.0,
                     max_magnitude: float = 8.0,
                     start: datetime | None = None, days: float = 365.0) -> EventCatalog:
    require_int_range(n, "n", 1, 100000)
    require_positive(spread_deg, "spread_deg"); require_positive(days, "days")
    if max_magnitude <= min_magnitude:
        raise ValueError("max_magnitude must exceed min_magnitude")
    rng = random.Random(seed)
    start = start or datetime(2025, 1, 1, tzinfo=timezone.utc)
    catalog = EventCatalog()
    for i in range(n):
        lat = max(-89, min(89, centre[0] + rng.gauss(0, spread_deg / 2)))
        lon = ((centre[1] + rng.gauss(0, spread_deg / 2) + 540) % 360) - 180
        depth = round(min(650, abs(rng.expovariate(1 / 60.0)) + 2), 1)
        catalog.add(SeismicEvent(
            event_id=f"SIM{seed}-{i:05d}",
            origin_time=start + timedelta(days=rng.random() * days),
            latitude=round(lat, 4), longitude=round(lon, 4), depth_km=depth,
            magnitude=_gr_magnitude(rng, min_magnitude, max_magnitude),
            region=rng.choice(REGIONS), reviewed=rng.random() < 0.8,
            tags=("synthetic",)))
    return catalog


def generate_aftershocks(mainshock: SeismicEvent, n: int = 30, seed: int = 7,
                         days: float = 30.0) -> list[SeismicEvent]:
    require_int_range(n, "n", 0, 100000); require_positive(days, "days")
    rng = random.Random(seed)
    events = []
    for i in range(n):
        # Omori-like timing: many early, few late.
        offset_days = days * (rng.random() ** 2.5)
        distance = abs(rng.gauss(0, 25))
        lat, lon = destination_point(mainshock.latitude, mainshock.longitude,
                                     rng.uniform(0, 360), distance)
        mag = _gr_magnitude(rng, max(1.0, mainshock.magnitude - 3.5),
                            max(1.5, mainshock.magnitude - 0.3))
        events.append(SeismicEvent(
            event_id=f"{mainshock.event_id}-AS{i:03d}",
            origin_time=mainshock.origin_time + timedelta(days=offset_days),
            latitude=lat, longitude=lon,
            depth_km=max(1.0, mainshock.depth_km + rng.gauss(0, 5)),
            magnitude=mag, region=mainshock.region, tags=("aftershock", "synthetic")))
    return sorted(events, key=lambda e: e.origin_time)


def generate_network(n: int = 8, seed: int = 3, centre=(35.0, 140.0),
                     radius_km: float = 200.0, network: str = "SIM") -> list[Station]:
    require_int_range(n, "n", 1, 10000); require_positive(radius_km, "radius_km")
    rng = random.Random(seed)
    stations = []
    for i in range(n):
        lat, lon = destination_point(centre[0], centre[1], 360 * i / n + rng.uniform(-10, 10),
                                     radius_km * rng.uniform(0.4, 1.0))
        stations.append(Station(code=f"{network}{i:03d}", name=f"Simulated site {i}",
                                latitude=lat, longitude=lon,
                                elevation_m=round(rng.uniform(0, 1500), 1), network=network))
    return stations


def simulate_waveform(event: SeismicEvent, station: Station, seed: int = 11,
                      velocity_km_s: float = 6.0, duration_s: float = 60.0) -> Waveform:
    from .geo import haversine_km
    epi = haversine_km(event.latitude, event.longitude, station.latitude, station.longitude)
    hypo = math.hypot(epi, event.depth_km)
    p_time = hypo / velocity_km_s
    s_time = hypo / (velocity_km_s / 1.78)
    if s_time >= duration_s:
        duration_s = s_time + 20
    wave = generate_synthetic(duration_s=duration_s, p_arrival_s=max(0.1, p_time),
                              s_arrival_s=s_time, magnitude=event.magnitude,
                              noise=0.02, seed=seed)
    wave.station_code = station.code
    return wave
