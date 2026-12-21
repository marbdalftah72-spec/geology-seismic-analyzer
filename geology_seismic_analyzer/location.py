"""Hypocenter location by grid search and S-P distance estimation."""
from __future__ import annotations

import math
import statistics
from dataclasses import dataclass
from datetime import datetime, timedelta

from .errors import LocationError
from .geo import centroid, haversine_km
from .models import PhasePick, Station
from .validation import require_positive


@dataclass
class LocationResult:
    latitude: float
    longitude: float
    depth_km: float
    origin_time: datetime
    rms_residual_s: float
    station_count: int
    azimuthal_gap_deg: float

    def to_dict(self):
        return {"latitude": self.latitude, "longitude": self.longitude,
                "depth_km": self.depth_km, "origin_time": self.origin_time.isoformat(),
                "rms_residual_s": self.rms_residual_s, "station_count": self.station_count,
                "azimuthal_gap_deg": self.azimuthal_gap_deg}


def sp_distance_km(sp_seconds: float, vp_km_s: float = 6.0, vs_km_s: float = 3.46) -> float:
    require_positive(sp_seconds, "sp_seconds", allow_zero=True)
    require_positive(vp_km_s, "vp_km_s"); require_positive(vs_km_s, "vs_km_s")
    if vs_km_s >= vp_km_s:
        raise ValueError("Vs must be smaller than Vp")
    return sp_seconds * vp_km_s * vs_km_s / (vp_km_s - vs_km_s)


def azimuthal_gap(event_lat, event_lon, stations: list[Station]) -> float:
    from .geo import bearing_deg
    if len(stations) < 2:
        return 360.0
    angles = sorted(bearing_deg(event_lat, event_lon, s.latitude, s.longitude) for s in stations)
    gaps = [b - a for a, b in zip(angles, angles[1:])] + [angles[0] + 360 - angles[-1]]
    return max(gaps)


def locate_event(stations: list[Station], picks: list[PhasePick],
                 velocity_km_s: float = 6.0, depths_km=(2, 5, 10, 20, 40, 80),
                 search_radius_deg: float = 2.0, coarse_step_deg: float = 0.2) -> LocationResult:
    """Grid-search hypocenter minimizing arrival-time residual RMS.

    Origin time is solved analytically at each grid node as the mean of
    (arrival - travel time), which makes the search robust and fast.
    """
    require_positive(velocity_km_s, "velocity_km_s")
    by_code = {s.code: s for s in stations}
    usable = [(by_code[p.station_code], p) for p in picks if p.station_code in by_code]
    if len(usable) < 3:
        raise LocationError("at least 3 picks at known stations are required")
    centre_lat, centre_lon = centroid([(s.latitude, s.longitude) for s, _ in usable])
    t0 = min(p.arrival_time for _, p in usable)
    arrivals = [(s, (p.arrival_time - t0).total_seconds()) for s, p in usable]

    def evaluate(lat, lon, depth):
        origins = []
        for station, arrival in arrivals:
            epi = haversine_km(lat, lon, station.latitude, station.longitude)
            travel = math.hypot(epi, depth) / velocity_km_s
            origins.append(arrival - travel)
        origin = statistics.fmean(origins)
        rms = math.sqrt(statistics.fmean([(o - origin) ** 2 for o in origins]))
        return rms, origin

    best = None
    step = coarse_step_deg
    lat_c, lon_c = centre_lat, centre_lon
    # Three refinement rounds: coarse -> fine around the best node.
    for _round in range(3):
        lat = lat_c - search_radius_deg
        while lat <= lat_c + search_radius_deg + 1e-9:
            lon = lon_c - search_radius_deg
            while lon <= lon_c + search_radius_deg + 1e-9:
                if -90 <= lat <= 90 and -180 <= lon <= 180:
                    for depth in depths_km:
                        rms, origin = evaluate(lat, lon, depth)
                        if best is None or rms < best[0]:
                            best = (rms, lat, lon, depth, origin)
                lon += step
            lat += step
        _, lat_c, lon_c, _, _ = best
        search_radius_deg = step
        step /= 5.0
    rms, lat, lon, depth, origin = best
    return LocationResult(round(lat, 5), round(lon, 5), float(depth),
                          t0 + timedelta(seconds=origin), rms, len(usable),
                          azimuthal_gap(lat, lon, [s for s, _ in usable]))


def travel_time_s(distance_km: float, depth_km: float, velocity_km_s: float = 6.0) -> float:
    require_positive(distance_km, "distance_km", allow_zero=True)
    require_positive(velocity_km_s, "velocity_km_s")
    return math.hypot(distance_km, max(0.0, depth_km)) / velocity_km_s


def residual_report(result: LocationResult, stations, picks, velocity_km_s=6.0) -> list[dict]:
    by_code = {s.code: s for s in stations}
    rows = []
    for pick in picks:
        station = by_code.get(pick.station_code)
        if station is None:
            continue
        epi = haversine_km(result.latitude, result.longitude, station.latitude, station.longitude)
        predicted = travel_time_s(epi, result.depth_km, velocity_km_s)
        observed = (pick.arrival_time - result.origin_time).total_seconds()
        rows.append({"station": pick.station_code, "phase": pick.phase,
                     "distance_km": round(epi, 2), "observed_s": round(observed, 3),
                     "predicted_s": round(predicted, 3),
                     "residual_s": round(observed - predicted, 3)})
    return rows
