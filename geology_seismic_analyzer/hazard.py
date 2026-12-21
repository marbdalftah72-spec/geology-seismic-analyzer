"""Seismic hazard, ground-motion and risk estimation."""
from __future__ import annotations

import math

from .geo import haversine_km
from .magnitude import mmi_from_magnitude_distance, mmi_label
from .models import SeismicEvent
from .validation import require_positive, require_range, validate_magnitude

G_M_S2 = 9.80665


def pga_g(magnitude, hypocentral_km, vs30_m_s: float = 760.0) -> float:
    """Illustrative ground-motion model: peak ground acceleration in g.

    log10(PGA) grows with magnitude, decays with distance, and is amplified
    on soft soils (low Vs30). Calibrated to plausible textbook ranges.
    """
    m = validate_magnitude(magnitude)
    require_positive(hypocentral_km, "hypocentral_km", allow_zero=True)
    require_positive(vs30_m_s, "vs30_m_s")
    log_pga = (0.55 * (m - 6.0) - 1.05 * math.log10(hypocentral_km + 12.0)
               + 0.55 - 0.35 * math.log10(vs30_m_s / 760.0))
    return max(0.0001, min(2.5, 10 ** log_pga))


def pgv_cm_s(magnitude, hypocentral_km, vs30_m_s: float = 760.0) -> float:
    return pga_g(magnitude, hypocentral_km, vs30_m_s) * G_M_S2 * 12.0


def hazard_zone(pga) -> dict:
    require_positive(pga, "pga_g", allow_zero=True)
    for limit, zone, label in [(0.02, "I", "very low"), (0.08, "II", "low"),
                               (0.18, "III", "moderate"), (0.35, "IV", "high")]:
        if pga < limit:
            return {"zone": zone, "label": label, "pga_g": pga}
    return {"zone": "V", "label": "very high", "pga_g": pga}


def site_amplification(vs30_m_s: float) -> float:
    require_positive(vs30_m_s, "vs30_m_s")
    return max(0.7, min(2.5, (760.0 / vs30_m_s) ** 0.35))


def shaking_damage_probability(pga, vulnerability: float = 0.5) -> float:
    """Logistic damage probability for a building stock vulnerability 0-1."""
    require_positive(pga, "pga_g", allow_zero=True)
    require_range(vulnerability, "vulnerability", 0, 1)
    x = 6.0 * (math.log10(pga + 1e-6) + 0.9) + 2.0 * (vulnerability - 0.5)
    return 1.0 / (1.0 + math.exp(-x))


def risk_score(pga, population_density_per_km2, vulnerability: float = 0.5) -> dict:
    require_positive(population_density_per_km2, "population_density", allow_zero=True)
    damage = shaking_damage_probability(pga, vulnerability)
    exposure = min(1.0, math.log10(population_density_per_km2 + 1) / 4.0)
    score = round(100 * damage * (0.35 + 0.65 * exposure), 2)
    level = "extreme" if score >= 60 else "high" if score >= 35 else "moderate" if score >= 15 else "low"
    return {"score": score, "level": level, "damage_probability": damage,
            "exposure_factor": exposure, "pga_g": pga}


def assess_site(event: SeismicEvent, site_lat, site_lon, vs30_m_s=760.0,
                population_density=100.0, vulnerability=0.5) -> dict:
    epi = haversine_km(event.latitude, event.longitude, site_lat, site_lon)
    hypo = math.hypot(epi, max(0.0, event.depth_km))
    pga = pga_g(event.magnitude, hypo, vs30_m_s)
    mmi = mmi_from_magnitude_distance(event.magnitude, hypo)
    return {"event_id": event.event_id, "magnitude": event.magnitude,
            "epicentral_km": round(epi, 2), "hypocentral_km": round(hypo, 2),
            "pga_g": pga, "pgv_cm_s": pgv_cm_s(event.magnitude, hypo, vs30_m_s),
            "mmi": round(mmi, 2), "mmi_label": mmi_label(mmi),
            "hazard": hazard_zone(pga),
            "risk": risk_score(pga, population_density, vulnerability)}


def poisson_probability(annual_rate: float, years: float) -> float:
    require_positive(annual_rate, "annual_rate", allow_zero=True)
    require_positive(years, "years")
    return 1.0 - math.exp(-annual_rate * years)


def return_period_years(annual_rate: float) -> float:
    require_positive(annual_rate, "annual_rate")
    return 1.0 / annual_rate


def annual_rate_from_probability(probability: float, years: float) -> float:
    if not (0 < probability < 1):
        raise ValueError("probability in (0, 1)")
    require_positive(years, "years")
    return -math.log(1 - probability) / years


def tsunami_potential(event: SeismicEvent, offshore: bool) -> dict:
    """Screening heuristic only; real warning needs sea-level data."""
    score = 0.0
    if offshore: score += 0.35
    if event.magnitude >= 7.0: score += 0.35
    elif event.magnitude >= 6.5: score += 0.2
    if event.depth_km <= 50: score += 0.3
    elif event.depth_km <= 100: score += 0.1
    level = "high" if score >= 0.8 else "moderate" if score >= 0.5 else "low"
    return {"score": round(score, 2), "level": level, "offshore": offshore}
