"""API-like facade: one object exposing every subsystem.

This is an in-process API (no network server, no third-party packages).
Every method returns plain dicts/lists so results serialize to JSON.
"""
from __future__ import annotations

from pathlib import Path

from . import io_formats
from .alerts import AlertRule, classify_alert, evaluate_rules
from .catalog import EventCatalog
from .detection import detect_onsets, make_pick
from .geo import bearing_deg, compass_direction, haversine_km
from .geology import continental_crust_model, rock_info, site_class, vs30
from .hazard import assess_site
from .location import locate_event, residual_report, sp_distance_km
from .magnitude import energy_joules, magnitude_class, moment_magnitude, seismic_moment_nm
from .models import PhasePick, SeismicEvent, Station
from .persistence import SeismicStore
from .reporting import catalog_report_html, catalog_report_markdown, event_summary, report_json
from .simulation import generate_aftershocks, generate_catalog, generate_network, simulate_waveform
from .waveform import Waveform, generate_synthetic, waveform_summary


class SeismicAPI:
    def __init__(self, catalog: EventCatalog | None = None, store_path: str | None = None):
        self.catalog = catalog or EventCatalog()
        self.stations: dict[str, Station] = {}
        self.store = SeismicStore(store_path) if store_path else None
        if self.store:
            for event in self.store.query_events(limit=100000):
                self.catalog.add(event, replace=True)
            for station in self.store.list_stations():
                self.stations[station.code] = station

    def close(self):
        if self.store:
            self.store.close(); self.store = None

    # Events ------------------------------------------------------------
    def create_event(self, **fields) -> dict:
        event = SeismicEvent(**fields)
        self.catalog.add(event)
        if self.store:
            self.store.add_event(event)
        return event_summary(event)

    def get_event(self, event_id: str) -> dict:
        return event_summary(self.catalog.get(event_id))

    def delete_event(self, event_id: str) -> dict:
        event = self.catalog.remove(event_id)
        if self.store:
            self.store.delete_event(event_id)
        return {"deleted": event.event_id}

    def list_events(self, **filters) -> list[dict]:
        return [event_summary(e) for e in self.catalog.filter(**filters)]

    def search_region(self, lat, lon, radius_km, min_magnitude=None) -> list[dict]:
        events = self.catalog.filter(centre=(lat, lon), radius_km=radius_km,
                                     min_magnitude=min_magnitude)
        return [{**event_summary(e),
                 "distance_km": round(haversine_km(lat, lon, e.latitude, e.longitude), 2)}
                for e in events]

    def catalog_statistics(self) -> dict:
        return self.catalog.statistics()

    def b_value(self, completeness_magnitude: float = 3.0) -> dict:
        return self.catalog.b_value(completeness_magnitude)

    def aftershocks(self, event_id: str, radius_km=100.0, days=30.0) -> list[dict]:
        return [event_summary(e) for e in self.catalog.aftershocks(event_id, radius_km, days)]

    # Stations ----------------------------------------------------------
    def register_station(self, **fields) -> dict:
        station = Station(**fields)
        self.stations[station.code] = station
        if self.store:
            self.store.add_station(station, replace=True)
        return station.to_dict()

    def list_stations(self) -> list[dict]:
        return [s.to_dict() for s in sorted(self.stations.values(), key=lambda s: s.code)]

    # Analysis ----------------------------------------------------------
    def distance(self, lat1, lon1, lat2, lon2) -> dict:
        bearing = bearing_deg(lat1, lon1, lat2, lon2)
        return {"distance_km": haversine_km(lat1, lon1, lat2, lon2),
                "bearing_deg": bearing, "direction": compass_direction(bearing)}

    def magnitude_info(self, magnitude: float) -> dict:
        moment = seismic_moment_nm(magnitude)
        return {"magnitude": magnitude, "class": magnitude_class(magnitude),
                "seismic_moment_nm": moment,
                "moment_magnitude_check": moment_magnitude(moment),
                "energy_joules": energy_joules(magnitude)}

    def hazard_assessment(self, event_id: str, site_lat, site_lon, **kwargs) -> dict:
        return assess_site(self.catalog.get(event_id), site_lat, site_lon, **kwargs)

    def alert_for(self, event_id: str, **kwargs) -> dict:
        return classify_alert(self.catalog.get(event_id), **kwargs).to_dict()

    def matching_rules(self, event_id: str, rules: list[dict]) -> list[str]:
        return evaluate_rules(self.catalog.get(event_id), [AlertRule(**r) for r in rules])

    def analyze_waveform(self, samples, sampling_rate_hz=100.0, station_code="XX001") -> dict:
        wave = Waveform(list(samples), sampling_rate_hz, station_code=station_code)
        detections = detect_onsets(wave)
        return {"summary": waveform_summary(wave),
                "detections": [{"time_s": d.time_s, "ratio": d.ratio,
                                "amplitude": d.amplitude} for d in detections]}

    def synthetic_waveform(self, **kwargs) -> dict:
        wave = generate_synthetic(**kwargs)
        return {"summary": waveform_summary(wave), "samples": wave.samples}

    def locate(self, picks: list[dict], velocity_km_s: float = 6.0) -> dict:
        phase_picks = [PhasePick(**p) for p in picks]
        result = locate_event(list(self.stations.values()), phase_picks, velocity_km_s)
        return {**result.to_dict(),
                "residuals": residual_report(result, list(self.stations.values()),
                                             phase_picks, velocity_km_s)}

    def sp_distance(self, sp_seconds: float) -> dict:
        return {"sp_seconds": sp_seconds, "distance_km": sp_distance_km(sp_seconds)}

    def site_info(self, thicknesses_m, vs_m_s) -> dict:
        value = vs30(thicknesses_m, vs_m_s)
        return {"vs30_m_s": value, **site_class(value)}

    def rock(self, name: str) -> dict:
        return rock_info(name)

    def velocity_model(self) -> dict:
        model = continental_crust_model()
        return {"name": model.name, "total_thickness_km": model.total_thickness_km,
                "layers": [{"name": l.name, "thickness_km": l.thickness_km,
                            "vp_km_s": l.vp_km_s, "vs_km_s": l.vs_km_s,
                            "vp_vs_ratio": l.vp_vs_ratio} for l in model.layers]}

    # Simulation / IO / reports ----------------------------------------
    def load_synthetic_catalog(self, n=100, seed=42, **kwargs) -> dict:
        self.catalog = generate_catalog(n=n, seed=seed, **kwargs)
        return self.catalog_statistics()

    def simulate_aftershocks(self, event_id: str, n=30, seed=7) -> list[dict]:
        return [event_summary(e) for e in
                generate_aftershocks(self.catalog.get(event_id), n=n, seed=seed)]

    def simulate_network_and_waveform(self, event_id: str, n_stations=6) -> dict:
        event = self.catalog.get(event_id)
        stations = generate_network(n=n_stations, centre=(event.latitude, event.longitude))
        for station in stations:
            self.stations[station.code] = station
        wave = simulate_waveform(event, stations[0])
        detections = detect_onsets(wave)
        return {"stations": [s.to_dict() for s in stations],
                "waveform": waveform_summary(wave),
                "first_detection_s": detections[0].time_s if detections else None}

    def export_events(self, fmt: str = "json") -> str:
        return io_formats.dump_events(self.catalog.all(), fmt)

    def import_events(self, text: str, fmt: str = "json", *, replace: bool = False) -> dict:
        incoming = io_formats.load_events(text, fmt)
        for event in incoming.all():
            self.catalog.add(event, replace=replace)
            if self.store:
                self.store.add_event(event, replace=replace)
        return {"imported": len(incoming), "catalog_size": len(self.catalog)}

    def import_file(self, path: str, fmt: str | None = None) -> dict:
        p = Path(path)
        return self.import_events(p.read_text(encoding="utf-8"),
                                  fmt or p.suffix.lstrip(".").lower() or "json")

    def export_file(self, path: str, fmt: str | None = None) -> dict:
        p = Path(path)
        text = self.export_events(fmt or p.suffix.lstrip(".").lower() or "json")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return {"path": str(p), "bytes": len(text.encode("utf-8"))}

    def report(self, fmt: str = "markdown") -> str:
        if fmt == "markdown": return catalog_report_markdown(self.catalog)
        if fmt == "html": return catalog_report_html(self.catalog)
        if fmt == "json": return report_json(self.catalog)
        raise ValueError("fmt must be markdown, html or json")

    def health(self) -> dict:
        return {"status": "ok", "events": len(self.catalog),
                "stations": len(self.stations),
                "persistent": self.store is not None}
