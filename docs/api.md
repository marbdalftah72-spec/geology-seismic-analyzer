# API reference

`SeismicAPI` is an in-process, API-like facade. Every method returns plain
dicts/lists/strings that serialize to JSON. Domain failures raise subclasses
of `SeismicError`.

```python
from geology_seismic_analyzer import SeismicAPI
api = SeismicAPI()                    # in-memory
api = SeismicAPI(store_path="x.db")   # + SQLite persistence
```

## Events

| Method | Description |
|---|---|
| `create_event(**fields)` | Validate, add and return an event summary |
| `get_event(event_id)` | One event summary (raises `NotFoundError`) |
| `delete_event(event_id)` | Remove from catalog and store |
| `list_events(**filters)` | Filter by magnitude/time/region/type/depth/radius |
| `search_region(lat, lon, radius_km, min_magnitude=None)` | Radius search with distances |
| `catalog_statistics()` | Counts, magnitude/depth stats, energy, rates |
| `b_value(completeness_magnitude=3.0)` | Gutenberg–Richter b/a values |
| `aftershocks(event_id, radius_km=100, days=30)` | Sequence members |

Event fields: `event_id`, `origin_time` (ISO-8601, UTC assumed if naive),
`latitude` [-90, 90], `longitude` [-180, 180], `depth_km` [-5, 800],
`magnitude` [-2, 10.5], `magnitude_type`, `region`, `event_type`
(earthquake/explosion/volcanic/induced/icequake/unknown),
`uncertainty_km`, `reviewed`, `tags`.

Summaries add `depth_class`, `magnitude_class`, `energy_joules`,
`energy_tnt_tons`, `rupture_length_km` and `alert_level`.

## Stations

| Method | Description |
|---|---|
| `register_station(code, name, latitude, longitude, ...)` | Add/replace a station |
| `list_stations()` | All registered stations |

## Analysis

| Method | Description |
|---|---|
| `distance(lat1, lon1, lat2, lon2)` | km, bearing, compass direction |
| `magnitude_info(magnitude)` | Class, moment, energy |
| `hazard_assessment(event_id, site_lat, site_lon, vs30_m_s=, population_density=, vulnerability=)` | PGA/PGV/MMI/zone/risk |
| `alert_for(event_id, population_density=, offshore=)` | Alert level, reasons, actions |
| `matching_rules(event_id, rules)` | Names of matching alert rules |
| `analyze_waveform(samples, sampling_rate_hz=100)` | Summary + STA/LTA detections |
| `synthetic_waveform(**kwargs)` | Generated samples + summary |
| `locate(picks, velocity_km_s=6.0)` | Hypocenter, origin, residuals, gap |
| `sp_distance(sp_seconds)` | Distance from S–P interval |
| `site_info(thicknesses_m, vs_m_s)` | Vs30 and site class A–E |
| `rock(name)` | Rock properties from the catalog |
| `velocity_model()` | Continental crust layers |

## Simulation, IO, reports

| Method | Description |
|---|---|
| `load_synthetic_catalog(n=100, seed=42, ...)` | Replace catalog with synthetic data |
| `simulate_aftershocks(event_id, n=30, seed=7)` | Omori-timed sequence |
| `simulate_network_and_waveform(event_id)` | Stations + waveform + first detection |
| `export_events(fmt)` / `import_events(text, fmt)` | json/csv/geojson/xml strings |
| `export_file(path)` / `import_file(path)` | Format inferred from extension |
| `report(fmt)` | `markdown`, `html` or `json` catalog report |
| `health()` | Status, event/station counts, persistence flag |
| `close()` | Close the SQLite store if open |

## Module-level functions

Each subsystem module is also usable directly, e.g.
`magnitude.energy_joules`, `geo.haversine_km`, `waveform.sta_lta`,
`catalog.omori_rate`, `geology.vs30`, `hazard.pga_g`,
`location.locate_event`, `io_formats.dump_events`,
`persistence.SeismicStore`, `visualization.svg_event_map`.
