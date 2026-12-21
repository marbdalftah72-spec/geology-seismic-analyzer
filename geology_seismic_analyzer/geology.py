"""Geological context: rocks, velocity models, site class, faults."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .models import Fault, RockLayer
from .validation import require_positive, require_range

ROCK_CATALOG = {
    "granite": {"type": "igneous", "vp": 6.0, "vs": 3.5, "density": 2.65, "strength_mpa": 200},
    "basalt": {"type": "igneous", "vp": 6.5, "vs": 3.8, "density": 2.95, "strength_mpa": 250},
    "gabbro": {"type": "igneous", "vp": 7.0, "vs": 3.9, "density": 3.0, "strength_mpa": 260},
    "sandstone": {"type": "sedimentary", "vp": 3.5, "vs": 2.0, "density": 2.35, "strength_mpa": 80},
    "limestone": {"type": "sedimentary", "vp": 5.0, "vs": 2.8, "density": 2.6, "strength_mpa": 120},
    "shale": {"type": "sedimentary", "vp": 3.0, "vs": 1.6, "density": 2.4, "strength_mpa": 40},
    "gneiss": {"type": "metamorphic", "vp": 6.2, "vs": 3.6, "density": 2.75, "strength_mpa": 220},
    "marble": {"type": "metamorphic", "vp": 5.8, "vs": 3.2, "density": 2.7, "strength_mpa": 140},
    "schist": {"type": "metamorphic", "vp": 5.5, "vs": 3.1, "density": 2.75, "strength_mpa": 110},
    "alluvium": {"type": "soil", "vp": 1.8, "vs": 0.35, "density": 1.9, "strength_mpa": 5},
}


def rock_info(name: str) -> dict:
    key = name.strip().lower()
    if key not in ROCK_CATALOG:
        raise KeyError(f"unknown rock {name!r}; known: {sorted(ROCK_CATALOG)}")
    return {"name": key, **ROCK_CATALOG[key]}


def rocks_by_type(rock_type: str) -> list[str]:
    return sorted(k for k, v in ROCK_CATALOG.items() if v["type"] == rock_type.lower())


@dataclass
class VelocityModel:
    name: str
    layers: list[RockLayer]

    def __post_init__(self):
        if not self.layers:
            raise ValueError("velocity model needs at least one layer")

    @property
    def total_thickness_km(self) -> float:
        return sum(l.thickness_km for l in self.layers)

    def layer_at_depth(self, depth_km: float) -> RockLayer:
        require_positive(depth_km, "depth_km", allow_zero=True)
        acc = 0.0
        for layer in self.layers:
            acc += layer.thickness_km
            if depth_km <= acc:
                return layer
        return self.layers[-1]

    def vertical_travel_time_s(self, depth_km: float, phase: str = "P") -> float:
        if phase not in ("P", "S"):
            raise ValueError("phase must be P or S")
        remaining, total = depth_km, 0.0
        for layer in self.layers:
            take = min(remaining, layer.thickness_km)
            if take <= 0: break
            total += take / (layer.vp_km_s if phase == "P" else layer.vs_km_s)
            remaining -= take
        if remaining > 0:
            last = self.layers[-1]
            total += remaining / (last.vp_km_s if phase == "P" else last.vs_km_s)
        return total

    def average_velocity(self, depth_km: float, phase: str = "P") -> float:
        t = self.vertical_travel_time_s(depth_km, phase)
        return depth_km / t if t else 0.0


def continental_crust_model() -> VelocityModel:
    return VelocityModel("continental-crust", [
        RockLayer("sediments", 2, 3.5, 1.9, 2.35),
        RockLayer("upper crust", 13, 6.0, 3.5, 2.7),
        RockLayer("lower crust", 20, 6.8, 3.9, 2.95),
        RockLayer("upper mantle", 65, 8.0, 4.6, 3.3),
    ])


def oceanic_crust_model() -> VelocityModel:
    return VelocityModel("oceanic-crust", [
        RockLayer("sediments", 0.5, 2.5, 1.2, 2.1),
        RockLayer("basaltic crust", 6, 6.7, 3.8, 2.95),
        RockLayer("upper mantle", 94, 8.1, 4.7, 3.35),
    ])


def vs30(layer_thicknesses_m, layer_vs_m_s) -> float:
    """Time-averaged shear velocity over the top 30 m."""
    thick, vs = list(layer_thicknesses_m), list(layer_vs_m_s)
    if not thick or len(thick) != len(vs):
        raise ValueError("thickness and Vs lists must match and be non-empty")
    remaining, travel = 30.0, 0.0
    for h, v in zip(thick, vs):
        require_positive(h, "thickness_m"); require_positive(v, "vs_m_s")
        take = min(h, remaining); travel += take / v; remaining -= take
        if remaining <= 0: break
    if remaining > 0:
        travel += remaining / vs[-1]
    return 30.0 / travel


def site_class(vs30_m_s: float) -> dict:
    require_positive(vs30_m_s, "vs30_m_s")
    table = [(1500, "A", "hard rock"), (760, "B", "rock"), (360, "C", "very dense soil / soft rock"),
             (180, "D", "stiff soil"), (0, "E", "soft soil")]
    for limit, code, label in table:
        if vs30_m_s >= limit:
            return {"class": code, "description": label, "vs30_m_s": vs30_m_s}
    return {"class": "E", "description": "soft soil", "vs30_m_s": vs30_m_s}


def liquefaction_susceptibility(soil: str, water_table_m: float, pga_g: float) -> dict:
    require_positive(water_table_m, "water_table_m", allow_zero=True)
    require_positive(pga_g, "pga_g", allow_zero=True)
    base = {"sand": 0.8, "silt": 0.55, "gravel": 0.25, "clay": 0.15, "rock": 0.02}.get(soil.lower())
    if base is None:
        raise KeyError(f"unknown soil {soil!r}")
    score = base * math.exp(-water_table_m / 8.0) * min(1.0, pga_g / 0.3)
    level = "high" if score >= 0.45 else "moderate" if score >= 0.2 else "low"
    return {"soil": soil.lower(), "score": round(score, 4), "level": level}


def fault_moment_rate(fault: Fault, width_km: float = 15.0, rigidity_pa: float = 3e10) -> float:
    """Seismic moment rate (N·m/yr) from slip rate and fault area."""
    require_positive(width_km, "width_km"); require_positive(rigidity_pa, "rigidity_pa")
    area_m2 = fault.length_km * width_km * 1e6
    return rigidity_pa * area_m2 * (fault.slip_rate_mm_yr / 1000.0)


def recurrence_interval_years(fault: Fault, magnitude: float, width_km: float = 15.0) -> float:
    from .magnitude import seismic_moment_nm
    rate = fault_moment_rate(fault, width_km)
    if rate == 0:
        return math.inf
    return seismic_moment_nm(magnitude) / rate


def classify_fault_regime(rake_deg: float) -> str:
    require_range(rake_deg, "rake_deg", -180, 180)
    if 45 <= rake_deg <= 135: return "reverse/thrust regime"
    if -135 <= rake_deg <= -45: return "normal regime"
    return "strike-slip regime"


def moho_depth_class(depth_km: float) -> str:
    require_positive(depth_km, "depth_km")
    if depth_km < 15: return "oceanic"
    if depth_km < 30: return "transitional"
    return "continental"
