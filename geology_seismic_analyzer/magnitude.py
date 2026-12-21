"""Magnitude, energy, moment and intensity conversions.

Formulas are standard textbook relations, documented in docs/science.md.
They are suitable for analysis/education, not operational alerting.
"""
from __future__ import annotations

import math

from .validation import require_positive, validate_magnitude


def seismic_moment_nm(mw) -> float:
    """M0 (N·m) from moment magnitude: log10 M0 = 1.5 Mw + 9.1."""
    return 10 ** (1.5 * validate_magnitude(mw) + 9.1)


def moment_magnitude(moment_nm) -> float:
    require_positive(moment_nm, "moment_nm")
    return (math.log10(moment_nm) - 9.1) / 1.5


def energy_joules(magnitude) -> float:
    """Radiated energy estimate: log10 E(J) = 1.5 M + 4.8."""
    return 10 ** (1.5 * validate_magnitude(magnitude) + 4.8)


def energy_tnt_tons(magnitude) -> float:
    return energy_joules(magnitude) / 4.184e9


def local_magnitude(amplitude_mm, distance_km) -> float:
    """Richter-style ML from Wood-Anderson amplitude (mm) and distance."""
    require_positive(amplitude_mm, "amplitude_mm")
    require_positive(distance_km, "distance_km")
    return math.log10(amplitude_mm) + 1.11 * math.log10(distance_km) + 0.00189 * distance_km - 2.09


def body_wave_magnitude(amplitude_um, period_s, distance_deg) -> float:
    require_positive(amplitude_um, "amplitude_um"); require_positive(period_s, "period_s")
    require_positive(distance_deg, "distance_deg")
    # Simplified distance correction term.
    return math.log10(amplitude_um / period_s) + 0.01 * distance_deg + 3.0


def surface_wave_magnitude(amplitude_um, distance_deg) -> float:
    require_positive(amplitude_um, "amplitude_um"); require_positive(distance_deg, "distance_deg")
    return math.log10(amplitude_um) + 1.66 * math.log10(distance_deg) + 3.3


def magnitude_class(magnitude) -> str:
    m = validate_magnitude(magnitude)
    for limit, label in [(2, "micro"), (4, "minor"), (5, "light"), (6, "moderate"),
                         (7, "strong"), (8, "major"), (10, "great")]:
        if m < limit:
            return label
    return "exceptional"


def amplitude_ratio(m1, m2) -> float:
    return 10 ** (validate_magnitude(m1) - validate_magnitude(m2))


def energy_ratio(m1, m2) -> float:
    return 10 ** (1.5 * (validate_magnitude(m1) - validate_magnitude(m2)))


def mmi_from_magnitude_distance(magnitude, hypocentral_km) -> float:
    """Rough Modified Mercalli intensity (I-XII) attenuation estimate."""
    m = validate_magnitude(magnitude); require_positive(hypocentral_km, "hypocentral_km", allow_zero=True)
    mmi = 1.5 * m - 1.15 * math.log10(hypocentral_km + 10) - 0.0015 * hypocentral_km + 1.5
    return max(1.0, min(12.0, mmi))


def mmi_label(mmi) -> str:
    if not (1 <= mmi <= 12):
        raise ValueError("MMI must be in [1, 12]")
    labels = ["I not felt", "II weak", "III weak", "IV light", "V moderate", "VI strong",
              "VII very strong", "VIII severe", "IX violent", "X extreme", "XI extreme", "XII extreme"]
    return labels[min(11, int(round(mmi)) - 1)]


def rupture_length_km(magnitude) -> float:
    """Empirical subsurface rupture length (Wells & Coppersmith, all types)."""
    return 10 ** (-2.44 + 0.59 * validate_magnitude(magnitude))


def rupture_area_km2(magnitude) -> float:
    return 10 ** (-3.49 + 0.91 * validate_magnitude(magnitude))


def average_slip_m(magnitude, rigidity_pa: float = 3.0e10) -> float:
    require_positive(rigidity_pa, "rigidity_pa")
    area_m2 = rupture_area_km2(magnitude) * 1e6
    return seismic_moment_nm(magnitude) / (rigidity_pa * area_m2)


def equivalent_magnitude(magnitudes) -> float:
    """Magnitude whose energy equals the sum of the given magnitudes."""
    mags = [validate_magnitude(m) for m in magnitudes]
    if not mags:
        raise ValueError("at least one magnitude required")
    total = sum(energy_joules(m) for m in mags)
    return (math.log10(total) - 4.8) / 1.5
