"""Alert classification and rule evaluation for seismic events."""
from __future__ import annotations

from dataclasses import dataclass, field

from .hazard import tsunami_potential
from .magnitude import magnitude_class
from .models import SeismicEvent
from .validation import require_positive, require_range

LEVELS = ["green", "yellow", "orange", "red"]


@dataclass
class Alert:
    event_id: str
    level: str
    headline: str
    reasons: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)

    def to_dict(self):
        return {"event_id": self.event_id, "level": self.level, "headline": self.headline,
                "reasons": self.reasons, "recommended_actions": self.recommended_actions}

    def format_text(self) -> str:
        lines = [f"[{self.level.upper()}] {self.headline}"]
        lines += [f"  - {r}" for r in self.reasons]
        lines += [f"  Action: {a}" for a in self.recommended_actions]
        return "\n".join(lines)


def classify_alert(event: SeismicEvent, population_density: float = 100.0,
                   offshore: bool = False) -> Alert:
    require_positive(population_density, "population_density", allow_zero=True)
    score, reasons = 0.0, []
    if event.magnitude >= 7.0:
        score += 4; reasons.append(f"major magnitude {event.magnitude}")
    elif event.magnitude >= 6.0:
        score += 3; reasons.append(f"strong magnitude {event.magnitude}")
    elif event.magnitude >= 5.0:
        score += 2; reasons.append(f"moderate magnitude {event.magnitude}")
    elif event.magnitude >= 4.0:
        score += 1; reasons.append(f"light magnitude {event.magnitude}")
    if event.depth_km <= 30 and event.magnitude >= 5.0:
        score += 1; reasons.append("shallow hypocenter increases surface shaking")
    if population_density >= 1000 and event.magnitude >= 5.0:
        score += 1; reasons.append("dense population exposure")
    tsunami = tsunami_potential(event, offshore)
    if tsunami["level"] == "high":
        score += 1; reasons.append("tsunami screening is high; await sea-level confirmation")
    level = "red" if score >= 5 else "orange" if score >= 3 else "yellow" if score >= 1.5 else "green"
    actions = {
        "green": ["Log the event and continue routine monitoring."],
        "yellow": ["Review the solution and check nearby station data."],
        "orange": ["Notify duty staff", "Prepare a public information statement."],
        "red": ["Activate emergency coordination", "Issue public guidance immediately",
                "Assess critical infrastructure and aftershock risk."],
    }[level]
    headline = (f"M{event.magnitude:.1f} {magnitude_class(event.magnitude)} event, "
                f"{event.region}, depth {event.depth_km:.0f} km")
    return Alert(event.event_id, level, headline, reasons or ["below alerting thresholds"], actions)


@dataclass
class AlertRule:
    name: str
    min_magnitude: float
    max_depth_km: float = 800.0
    region_contains: str = ""

    def __post_init__(self):
        require_range(self.min_magnitude, "min_magnitude", -2, 10.5)
        require_positive(self.max_depth_km, "max_depth_km")

    def matches(self, event: SeismicEvent) -> bool:
        if event.magnitude < self.min_magnitude or event.depth_km > self.max_depth_km:
            return False
        return not self.region_contains or self.region_contains.lower() in event.region.lower()


def evaluate_rules(event: SeismicEvent, rules: list[AlertRule]) -> list[str]:
    return [rule.name for rule in rules if rule.matches(event)]


def filter_alerts(alerts: list[Alert], min_level: str = "yellow") -> list[Alert]:
    if min_level not in LEVELS:
        raise ValueError(f"min_level must be one of {LEVELS}")
    threshold = LEVELS.index(min_level)
    return [a for a in alerts if LEVELS.index(a.level) >= threshold]


def deduplicate_alerts(alerts: list[Alert]) -> list[Alert]:
    """Keep the highest-level alert per event."""
    best: dict[str, Alert] = {}
    for alert in alerts:
        current = best.get(alert.event_id)
        if current is None or LEVELS.index(alert.level) > LEVELS.index(current.level):
            best[alert.event_id] = alert
    return list(best.values())
