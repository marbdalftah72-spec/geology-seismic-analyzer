"""Markdown, plain-text and HTML reporting."""
from __future__ import annotations

import html
import json

from .alerts import classify_alert
from .catalog import EventCatalog
from .magnitude import energy_joules, energy_tnt_tons, magnitude_class, rupture_length_km
from .models import SeismicEvent
from .visualization import ascii_histogram, ascii_map


def event_summary(event: SeismicEvent) -> dict:
    return {**event.to_dict(), "magnitude_class": magnitude_class(event.magnitude),
            "energy_joules": energy_joules(event.magnitude),
            "energy_tnt_tons": energy_tnt_tons(event.magnitude),
            "rupture_length_km": rupture_length_km(event.magnitude),
            "alert_level": classify_alert(event).level}


def event_report_markdown(event: SeismicEvent) -> str:
    s = event_summary(event)
    return "\n".join([
        f"# Event {event.event_id}", "",
        f"- **Origin time:** {event.origin_time.isoformat()}",
        f"- **Region:** {event.region}",
        f"- **Location:** {event.latitude:.4f}, {event.longitude:.4f}",
        f"- **Depth:** {event.depth_km:.1f} km ({event.depth_class})",
        f"- **Magnitude:** {event.magnitude:.2f} {event.magnitude_type} ({s['magnitude_class']})",
        f"- **Energy:** {s['energy_joules']:.3e} J (~{s['energy_tnt_tons']:.3g} tons TNT equivalent)",
        f"- **Estimated rupture length:** {s['rupture_length_km']:.1f} km",
        f"- **Alert level:** {s['alert_level']}",
        f"- **Reviewed:** {'yes' if event.reviewed else 'no'}",
        ""])


def catalog_report_markdown(catalog: EventCatalog, title: str = "Seismic Catalog Report") -> str:
    stats = catalog.statistics()
    lines = [f"# {title}", ""]
    if not stats["count"]:
        return "\n".join(lines + ["No events in catalog.", ""])
    lines += [
        "## Summary", "",
        f"- Events: **{stats['count']}**",
        f"- Magnitude range: {stats['magnitude_min']:.2f} to {stats['magnitude_max']:.2f}",
        f"- Mean magnitude: {stats['magnitude_mean']:.2f}",
        f"- Equivalent magnitude (total energy): {stats['equivalent_magnitude']:.2f}",
        f"- Mean depth: {stats['depth_mean_km']:.1f} km",
        f"- Period: {stats['first_event']} to {stats['last_event']}",
        f"- Rate: {stats['events_per_year']:.1f} events/year",
        "", "## Magnitude classes", "",
    ]
    for label, count in sorted(stats["by_class"].items()):
        lines.append(f"- {label}: {count}")
    lines += ["", "## Largest events", "",
              "| ID | Time | Region | Mag | Depth km |", "|---|---|---|---:|---:|"]
    for e in catalog.largest(10):
        lines.append(f"| {e.event_id} | {e.origin_time.date()} | {e.region} | {e.magnitude:.2f} | {e.depth_km:.0f} |")
    try:
        b = catalog.b_value(3.0)
        lines += ["", "## Gutenberg-Richter", "",
                  f"- b-value (Mc=3.0): {b['b_value']:.3f} from {b['n']} events",
                  f"- a-value: {b['a_value']:.3f}"]
    except ValueError:
        pass
    lines += ["", "## Magnitude histogram", "", "```",
              ascii_histogram([e.magnitude for e in catalog.all()], bins=10), "```",
              "", "## Event map (equirectangular)", "", "```", ascii_map(catalog.all()), "```", ""]
    return "\n".join(lines)


def catalog_report_html(catalog: EventCatalog, title: str = "Seismic Catalog Report") -> str:
    stats = catalog.statistics()
    rows = "".join(
        f"<tr><td>{html.escape(e.event_id)}</td><td>{e.origin_time.isoformat()}</td>"
        f"<td>{html.escape(e.region)}</td><td>{e.magnitude:.2f}</td><td>{e.depth_km:.0f}</td></tr>"
        for e in catalog.largest(25))
    return ("<!DOCTYPE html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            f"<title>{html.escape(title)}</title>"
            "<style>body{font-family:system-ui,sans-serif;margin:2rem}"
            "table{border-collapse:collapse}td,th{border:1px solid #ccc;padding:.35rem .6rem}</style>"
            f"</head><body><h1>{html.escape(title)}</h1>"
            f"<p>Events: {stats.get('count', 0)}; max magnitude: {stats.get('magnitude_max', 'n/a')}</p>"
            "<table><tr><th>ID</th><th>Origin</th><th>Region</th><th>Mag</th><th>Depth km</th></tr>"
            f"{rows}</table></body></html>")


def hazard_report_markdown(assessment: dict) -> str:
    return "\n".join([
        f"# Hazard assessment for {assessment['event_id']}", "",
        f"- Magnitude: {assessment['magnitude']}",
        f"- Epicentral distance: {assessment['epicentral_km']} km",
        f"- Hypocentral distance: {assessment['hypocentral_km']} km",
        f"- PGA: {assessment['pga_g']:.4f} g",
        f"- PGV: {assessment['pgv_cm_s']:.1f} cm/s",
        f"- Intensity: MMI {assessment['mmi']} ({assessment['mmi_label']})",
        f"- Hazard zone: {assessment['hazard']['zone']} ({assessment['hazard']['label']})",
        f"- Risk: {assessment['risk']['score']}/100 ({assessment['risk']['level']})", ""])


def report_json(catalog: EventCatalog) -> str:
    return json.dumps({"statistics": catalog.statistics(),
                       "largest": [event_summary(e) for e in catalog.largest(10)],
                       "monthly_counts": catalog.monthly_counts()},
                      indent=2, default=str)
