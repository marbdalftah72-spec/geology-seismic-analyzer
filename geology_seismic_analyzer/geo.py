"""Geodesy helpers on a spherical Earth (WGS-84 mean radius)."""
from __future__ import annotations

import math

from .validation import require_positive, require_range, validate_latitude, validate_longitude

EARTH_RADIUS_KM = 6371.0088


def haversine_km(lat1, lon1, lat2, lon2) -> float:
    lat1, lon1, lat2, lon2 = (validate_latitude(lat1), validate_longitude(lon1),
                              validate_latitude(lat2), validate_longitude(lon2))
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1); dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))


def bearing_deg(lat1, lon1, lat2, lon2) -> float:
    validate_latitude(lat1); validate_longitude(lon1); validate_latitude(lat2); validate_longitude(lon2)
    p1, p2 = math.radians(lat1), math.radians(lat2); dl = math.radians(lon2 - lon1)
    x = math.sin(dl) * math.cos(p2)
    y = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(x, y)) + 360) % 360


def destination_point(lat, lon, bearing, distance_km) -> tuple[float, float]:
    validate_latitude(lat); validate_longitude(lon)
    bearing = require_range(bearing % 360.0, "bearing", 0, 360); require_positive(distance_km, "distance_km", allow_zero=True)
    d = distance_km / EARTH_RADIUS_KM; br = math.radians(bearing); p1 = math.radians(lat); l1 = math.radians(lon)
    p2 = math.asin(math.sin(p1) * math.cos(d) + math.cos(p1) * math.sin(d) * math.cos(br))
    l2 = l1 + math.atan2(math.sin(br) * math.sin(d) * math.cos(p1), math.cos(d) - math.sin(p1) * math.sin(p2))
    return (round(math.degrees(p2), 6), round((math.degrees(l2) + 540) % 360 - 180, 6))


def midpoint(lat1, lon1, lat2, lon2) -> tuple[float, float]:
    validate_latitude(lat1); validate_longitude(lon1); validate_latitude(lat2); validate_longitude(lon2)
    p1, p2 = math.radians(lat1), math.radians(lat2); dl = math.radians(lon2 - lon1)
    bx = math.cos(p2) * math.cos(dl); by = math.cos(p2) * math.sin(dl)
    p3 = math.atan2(math.sin(p1) + math.sin(p2), math.hypot(math.cos(p1) + bx, by))
    l3 = math.radians(lon1) + math.atan2(by, math.cos(p1) + bx)
    return (round(math.degrees(p3), 6), round((math.degrees(l3) + 540) % 360 - 180, 6))


def epicentral_and_hypocentral_km(lat1, lon1, lat2, lon2, depth_km) -> tuple[float, float]:
    epi = haversine_km(lat1, lon1, lat2, lon2)
    require_range(depth_km, "depth_km", -5, 800)
    return epi, math.hypot(epi, max(0.0, depth_km))


def bounding_box(lat, lon, radius_km) -> dict:
    validate_latitude(lat); validate_longitude(lon); require_positive(radius_km, "radius_km")
    dlat = math.degrees(radius_km / EARTH_RADIUS_KM)
    coslat = max(0.01, math.cos(math.radians(lat)))
    dlon = dlat / coslat
    return {"min_lat": max(-90, lat - dlat), "max_lat": min(90, lat + dlat),
            "min_lon": max(-180, lon - dlon), "max_lon": min(180, lon + dlon)}


def in_bounding_box(lat, lon, box: dict) -> bool:
    return box["min_lat"] <= lat <= box["max_lat"] and box["min_lon"] <= lon <= box["max_lon"]


def km_per_degree(lat) -> tuple[float, float]:
    validate_latitude(lat)
    return 111.195, 111.195 * math.cos(math.radians(lat))


def grid_points(min_lat, max_lat, min_lon, max_lon, step_deg):
    require_positive(step_deg, "step_deg")
    if min_lat > max_lat or min_lon > max_lon:
        raise ValueError("min must not exceed max")
    pts, lat = [], min_lat
    while lat <= max_lat + 1e-9:
        lon = min_lon
        while lon <= max_lon + 1e-9:
            pts.append((round(lat, 6), round(lon, 6))); lon += step_deg
        lat += step_deg
    return pts


def centroid(points) -> tuple[float, float]:
    pts = list(points)
    if not pts:
        raise ValueError("centroid needs at least one point")
    # Vector mean handles the antimeridian correctly.
    x = y = z = 0.0
    for lat, lon in pts:
        validate_latitude(lat); validate_longitude(lon)
        p, l = math.radians(lat), math.radians(lon)
        x += math.cos(p) * math.cos(l); y += math.cos(p) * math.sin(l); z += math.sin(p)
    lon = math.degrees(math.atan2(y, x)); hyp = math.hypot(x, y)
    lat = math.degrees(math.atan2(z, hyp))
    return round(lat, 6), round(lon, 6)


def compass_direction(bearing) -> str:
    require_range(bearing, "bearing", 0, 360)
    names = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
    return names[int((bearing + 22.5) % 360 // 45)]
