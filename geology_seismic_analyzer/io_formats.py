"""Import/export: JSON, CSV, GeoJSON and a QuakeML-flavoured XML."""
from __future__ import annotations

import csv
import io
import json
import xml.etree.ElementTree as ET

from .catalog import EventCatalog
from .errors import FormatError
from .models import SeismicEvent, Station
from .waveform import Waveform

EVENT_FIELDS = ["event_id", "origin_time", "latitude", "longitude", "depth_km",
                "magnitude", "magnitude_type", "region", "event_type",
                "uncertainty_km", "reviewed", "tags"]


def events_to_json(events) -> str:
    return json.dumps([e.to_dict() for e in events], indent=2, sort_keys=True)


def events_from_json(text: str) -> list[SeismicEvent]:
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise FormatError(f"invalid JSON: {exc}") from exc
    if isinstance(data, dict):
        data = data.get("events", [])
    if not isinstance(data, list):
        raise FormatError("JSON payload must be a list of events")
    try:
        return [SeismicEvent.from_dict(item) for item in data]
    except (KeyError, TypeError, ValueError) as exc:
        raise FormatError(f"invalid event record: {exc}") from exc


def events_to_csv(events) -> str:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=EVENT_FIELDS)
    writer.writeheader()
    for event in events:
        row = event.to_dict()
        row["tags"] = ";".join(row["tags"])
        writer.writerow({k: row.get(k, "") for k in EVENT_FIELDS})
    return buffer.getvalue()


def _coerce_event_row(row: dict) -> SeismicEvent:
    try:
        return SeismicEvent(
            event_id=row["event_id"], origin_time=row["origin_time"],
            latitude=float(row["latitude"]), longitude=float(row["longitude"]),
            depth_km=float(row["depth_km"]), magnitude=float(row["magnitude"]),
            magnitude_type=row.get("magnitude_type") or "Mw",
            region=row.get("region") or "Unknown region",
            event_type=row.get("event_type") or "earthquake",
            uncertainty_km=float(row.get("uncertainty_km") or 5.0),
            reviewed=str(row.get("reviewed", "")).lower() in ("true", "1", "yes"),
            tags=tuple(t for t in str(row.get("tags", "")).split(";") if t))
    except (KeyError, TypeError, ValueError) as exc:
        raise FormatError(f"invalid CSV event row {row}: {exc}") from exc


def events_from_csv(text: str) -> list[SeismicEvent]:
    reader = csv.DictReader(io.StringIO(text))
    if reader.fieldnames is None or "event_id" not in reader.fieldnames:
        raise FormatError("CSV must have a header including event_id")
    return [_coerce_event_row(row) for row in reader if row.get("event_id")]


def events_to_geojson(events) -> str:
    features = []
    for e in events:
        props = e.to_dict()
        features.append({"type": "Feature",
                         "geometry": {"type": "Point",
                                      "coordinates": [e.longitude, e.latitude, -e.depth_km]},
                         "properties": props})
    return json.dumps({"type": "FeatureCollection", "features": features}, indent=2)


def events_from_geojson(text: str) -> list[SeismicEvent]:
    try:
        data = json.loads(text)
        return [SeismicEvent.from_dict(f["properties"]) for f in data["features"]]
    except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
        raise FormatError(f"invalid GeoJSON: {exc}") from exc


def events_to_xml(events) -> str:
    root = ET.Element("quakeml", {"version": "1.0"})
    catalog_el = ET.SubElement(root, "eventParameters")
    for e in events:
        el = ET.SubElement(catalog_el, "event", {"publicID": e.event_id})
        for tag, value in [("originTime", e.origin_time.isoformat()),
                           ("latitude", e.latitude), ("longitude", e.longitude),
                           ("depthKm", e.depth_km), ("magnitude", e.magnitude),
                           ("magnitudeType", e.magnitude_type), ("region", e.region),
                           ("eventType", e.event_type)]:
            child = ET.SubElement(el, tag); child.text = str(value)
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def events_from_xml(text: str) -> list[SeismicEvent]:
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        raise FormatError(f"invalid XML: {exc}") from exc
    events = []
    for el in root.iter("event"):
        def txt(tag, default=""):
            child = el.find(tag)
            return child.text if child is not None and child.text else default
        try:
            events.append(SeismicEvent(
                event_id=el.get("publicID", ""), origin_time=txt("originTime"),
                latitude=float(txt("latitude")), longitude=float(txt("longitude")),
                depth_km=float(txt("depthKm")), magnitude=float(txt("magnitude")),
                magnitude_type=txt("magnitudeType", "Mw"), region=txt("region", "Unknown region"),
                event_type=txt("eventType", "earthquake")))
        except ValueError as exc:
            raise FormatError(f"invalid XML event: {exc}") from exc
    return events


def stations_to_csv(stations) -> str:
    buffer = io.StringIO()
    fields = ["code", "name", "latitude", "longitude", "elevation_m", "network", "channels", "active"]
    writer = csv.DictWriter(buffer, fieldnames=fields); writer.writeheader()
    for s in stations:
        row = s.to_dict(); row["channels"] = ";".join(row["channels"])
        writer.writerow({k: row[k] for k in fields})
    return buffer.getvalue()


def stations_from_csv(text: str) -> list[Station]:
    reader = csv.DictReader(io.StringIO(text))
    stations = []
    for row in reader:
        try:
            stations.append(Station(
                code=row["code"], name=row["name"], latitude=float(row["latitude"]),
                longitude=float(row["longitude"]), elevation_m=float(row.get("elevation_m") or 0),
                network=row.get("network") or "XX",
                channels=tuple(c for c in str(row.get("channels", "HHZ")).split(";") if c),
                active=str(row.get("active", "true")).lower() in ("true", "1", "yes")))
        except (KeyError, TypeError, ValueError) as exc:
            raise FormatError(f"invalid station row {row}: {exc}") from exc
    return stations


def waveform_to_csv(waveform: Waveform) -> str:
    buffer = io.StringIO(); writer = csv.writer(buffer)
    writer.writerow(["time_s", "amplitude"])
    for t, x in zip(waveform.times(), waveform.samples):
        writer.writerow([f"{t:.6f}", f"{x:.10g}"])
    return buffer.getvalue()


def waveform_from_csv(text: str, sampling_rate_hz: float | None = None) -> Waveform:
    rows = list(csv.DictReader(io.StringIO(text)))
    if not rows:
        raise FormatError("empty waveform CSV")
    try:
        times = [float(r["time_s"]) for r in rows]
        samples = [float(r["amplitude"]) for r in rows]
    except (KeyError, TypeError, ValueError) as exc:
        raise FormatError(f"invalid waveform CSV: {exc}") from exc
    if sampling_rate_hz is None:
        if len(times) < 2 or times[1] <= times[0]:
            raise FormatError("cannot infer sampling rate")
        sampling_rate_hz = 1.0 / (times[1] - times[0])
    return Waveform(samples, sampling_rate_hz, start_offset_s=times[0])


SERIALIZERS = {"json": events_to_json, "csv": events_to_csv,
               "geojson": events_to_geojson, "xml": events_to_xml}
PARSERS = {"json": events_from_json, "csv": events_from_csv,
           "geojson": events_from_geojson, "xml": events_from_xml}


def dump_events(events, fmt: str) -> str:
    try:
        return SERIALIZERS[fmt.lower()](list(events))
    except KeyError as exc:
        raise FormatError(f"unsupported format {fmt!r}; use {sorted(SERIALIZERS)}") from exc


def load_events(text: str, fmt: str) -> EventCatalog:
    try:
        parser = PARSERS[fmt.lower()]
    except KeyError as exc:
        raise FormatError(f"unsupported format {fmt!r}; use {sorted(PARSERS)}") from exc
    return EventCatalog(parser(text))
