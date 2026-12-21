"""Core domain models: stations, events, picks, faults and layers."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from .validation import (
    parse_datetime, require_id, require_positive, require_range, require_text,
    validate_depth_km, validate_latitude, validate_longitude, validate_magnitude,
)

EVENT_TYPES = {"earthquake", "explosion", "volcanic", "induced", "icequake", "unknown"}
PHASES = {"P", "S", "Pg", "Sg", "Pn", "Sn", "Lg"}


@dataclass
class Station:
    code: str
    name: str
    latitude: float
    longitude: float
    elevation_m: float = 0.0
    network: str = "XX"
    channels: tuple[str, ...] = ("HHZ", "HHN", "HHE")
    active: bool = True

    def __post_init__(self):
        self.code = require_id(self.code, "station code")
        self.name = require_text(self.name, "station name")
        self.latitude = validate_latitude(self.latitude)
        self.longitude = validate_longitude(self.longitude)
        self.elevation_m = require_range(self.elevation_m, "elevation_m", -500, 9000)
        self.network = require_id(self.network, "network")
        self.channels = tuple(require_id(c, "channel") for c in self.channels)
        if not self.channels:
            raise ValueError("station needs at least one channel")

    def to_dict(self):
        d = asdict(self); d["channels"] = list(self.channels); return d

    @classmethod
    def from_dict(cls, d):
        d = dict(d); d["channels"] = tuple(d.get("channels", ("HHZ",))); return cls(**d)


@dataclass
class SeismicEvent:
    event_id: str
    origin_time: datetime
    latitude: float
    longitude: float
    depth_km: float
    magnitude: float
    magnitude_type: str = "Mw"
    region: str = "Unknown region"
    event_type: str = "earthquake"
    uncertainty_km: float = 5.0
    reviewed: bool = False
    tags: tuple[str, ...] = ()

    def __post_init__(self):
        self.event_id = require_id(self.event_id, "event_id")
        self.origin_time = parse_datetime(self.origin_time)
        self.latitude = validate_latitude(self.latitude)
        self.longitude = validate_longitude(self.longitude)
        self.depth_km = validate_depth_km(self.depth_km)
        self.magnitude = validate_magnitude(self.magnitude)
        self.magnitude_type = require_text(self.magnitude_type, "magnitude_type", max_len=8)
        self.region = require_text(self.region, "region")
        if self.event_type not in EVENT_TYPES:
            raise ValueError(f"event_type must be one of {sorted(EVENT_TYPES)}")
        self.uncertainty_km = require_positive(self.uncertainty_km, "uncertainty_km", allow_zero=True)
        self.tags = tuple(require_text(t, "tag", max_len=40) for t in self.tags)

    @property
    def depth_class(self) -> str:
        if self.depth_km < 70: return "shallow"
        if self.depth_km < 300: return "intermediate"
        return "deep"

    @property
    def is_major(self) -> bool:
        return self.magnitude >= 7.0

    def to_dict(self):
        d = asdict(self)
        d["origin_time"] = self.origin_time.astimezone(timezone.utc).isoformat()
        d["tags"] = list(self.tags)
        d["depth_class"] = self.depth_class
        return d

    @classmethod
    def from_dict(cls, d):
        d = {k: v for k, v in dict(d).items() if k != "depth_class"}
        d["tags"] = tuple(d.get("tags", ())); return cls(**d)


@dataclass
class PhasePick:
    station_code: str
    phase: str
    arrival_time: datetime
    amplitude: float = 0.0
    snr: float = 0.0
    uncertainty_s: float = 0.1

    def __post_init__(self):
        self.station_code = require_id(self.station_code, "station_code")
        if self.phase not in PHASES:
            raise ValueError(f"phase must be one of {sorted(PHASES)}")
        self.arrival_time = parse_datetime(self.arrival_time)
        self.amplitude = require_positive(self.amplitude, "amplitude", allow_zero=True)
        self.snr = require_positive(self.snr, "snr", allow_zero=True)
        self.uncertainty_s = require_positive(self.uncertainty_s, "uncertainty_s")


@dataclass
class Fault:
    fault_id: str
    name: str
    fault_type: str  # normal, reverse, strike-slip, thrust, oblique
    strike_deg: float
    dip_deg: float
    rake_deg: float = 0.0
    length_km: float = 10.0
    slip_rate_mm_yr: float = 1.0
    last_rupture_year: int | None = None

    def __post_init__(self):
        self.fault_id = require_id(self.fault_id, "fault_id")
        self.name = require_text(self.name, "fault name")
        if self.fault_type not in {"normal", "reverse", "strike-slip", "thrust", "oblique"}:
            raise ValueError("unsupported fault_type")
        self.strike_deg = require_range(self.strike_deg, "strike_deg", 0, 360)
        self.dip_deg = require_range(self.dip_deg, "dip_deg", 0, 90)
        self.rake_deg = require_range(self.rake_deg, "rake_deg", -180, 180)
        self.length_km = require_positive(self.length_km, "length_km")
        self.slip_rate_mm_yr = require_positive(self.slip_rate_mm_yr, "slip_rate_mm_yr", allow_zero=True)

    def max_magnitude_estimate(self) -> float:
        """Wells-Coppersmith style length scaling (illustrative)."""
        import math
        return round(5.08 + 1.16 * math.log10(self.length_km), 2)


@dataclass
class RockLayer:
    name: str
    thickness_km: float
    vp_km_s: float
    vs_km_s: float
    density_g_cm3: float = 2.7

    def __post_init__(self):
        self.name = require_text(self.name, "layer name")
        self.thickness_km = require_positive(self.thickness_km, "thickness_km")
        self.vp_km_s = require_positive(self.vp_km_s, "vp_km_s")
        self.vs_km_s = require_positive(self.vs_km_s, "vs_km_s")
        if self.vs_km_s >= self.vp_km_s:
            raise ValueError("Vs must be smaller than Vp")
        self.density_g_cm3 = require_range(self.density_g_cm3, "density_g_cm3", 0.5, 6.0)

    @property
    def vp_vs_ratio(self) -> float:
        return self.vp_km_s / self.vs_km_s

    @property
    def poisson_ratio(self) -> float:
        r2 = self.vp_vs_ratio ** 2
        return (r2 - 2) / (2 * (r2 - 1))
