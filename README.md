# Geology Seismic Analyzer

By Ammar — AI Engineer

A runnable **standard-library-only** Python toolkit for geology and
seismology: seismic event catalogs, waveform signal processing, phase
picking, hypocenter location, geological velocity models, ground-motion and
hazard estimation, alert classification, simulation, persistence, reporting
and visualization — behind both a command-line interface and an in-process
API-like facade.

No third-party packages are required. Python 3.10+ is enough.

## Why this exists

Seismic analysis normally pulls together many subsystems: a catalog with
quality control, signal processing on recorded waveforms, event location
from arrival times, geological context (rock properties, crustal velocity
models, site classification), hazard and risk screening, and reporting for
humans and machines. This project implements each of those subsystems as a
clean, tested module so the pipeline can run anywhere Python runs —
a field laptop, a CI job, or a teaching environment — with zero installs.

> **Scope note.** The ground-motion, intensity and tsunami functions are
> documented textbook-style screening models for analysis and education.
> They are not a substitute for operational agency products or site-specific
> engineering studies.

## Features

### Catalog subsystem (`catalog.py`, `models.py`, `validation.py`)
- Typed `SeismicEvent`, `Station`, `PhasePick`, `Fault`, `RockLayer` models
  with strict validation (coordinate ranges, magnitude bounds, ISO-8601 UTC
  origin times, identifier rules).
- In-memory `EventCatalog` with CRUD, duplicate/not-found errors, rich
  filtering (magnitude, time, region, type, depth class, radius search),
  nearest-event lookup and largest-event ranking.
- Statistics: magnitude/depth summaries, total energy, equivalent magnitude,
  class/depth/type/region breakdowns, event rates, monthly counts.
- Gutenberg–Richter analysis: magnitude-frequency table and Aki
  maximum-likelihood **b-value / a-value** estimation.
- Sequence analysis: foreshocks, aftershocks, declustering, Omori–Utsu
  decay rate and Bath's law.

### Waveform subsystem (`waveform.py`, `detection.py`)
- `Waveform` container with slicing, timing and summaries.
- Signal processing: mean removal, linear detrending, moving averages,
  differentiation/integration, normalization, cosine tapering, envelopes.
- Spectral analysis: radix-2 FFT fast path plus direct DFT fallback,
  dominant frequency, spectral centroid, band-energy ratios, spectrograms.
- STA/LTA characteristic functions, onset detection, threshold picks,
  AIC pick refinement, SNR estimation, multi-station association and
  detection quality grading.
- Synthetic seismograms with distinct P and S wave trains.

### Location subsystem (`location.py`, `geo.py`)
- Spherical geodesy: haversine distance, bearing, destination point,
  midpoint, bounding boxes, antimeridian-safe centroid, grids.
- Hypocenter grid search with analytic origin-time solution, three
  refinement rounds, residual reporting and azimuthal-gap calculation.
- S–P distance estimation and travel-time helpers.

### Geology subsystem (`geology.py`)
- Rock catalog (igneous / sedimentary / metamorphic / soil) with Vp, Vs,
  density and strength.
- Layered velocity models (continental and oceanic crust), vertical travel
  times, average velocities, Vp/Vs and Poisson ratio.
- Vs30 computation and NEHRP-style site classes A–E.
- Fault geometry, maximum-magnitude scaling, seismic moment rate and
  recurrence intervals; liquefaction susceptibility screening.

### Hazard and alerts (`hazard.py`, `alerts.py`, `magnitude.py`)
- Magnitude conversions: moment magnitude, seismic moment, radiated energy,
  TNT equivalence, local/body/surface-wave magnitudes, rupture length/area
  and average slip.
- PGA/PGV ground-motion screening with distance decay and Vs30 site
  amplification, hazard zones I–V, MMI intensity estimation.
- Building damage probability, population-exposure risk scoring,
  Poisson exceedance probability and return periods.
- Green/yellow/orange/red alert classification with reasons and recommended
  actions, user-defined alert rules, filtering and deduplication.

### Data, persistence, reporting, visualization
- Import/export in **JSON, CSV, GeoJSON and QuakeML-flavoured XML**, plus
  station CSV and waveform CSV (`io_formats.py`).
- **SQLite** persistence for events and stations with indexed queries
  (`persistence.py`).
- Markdown, HTML and JSON reports with histograms and event maps
  (`reporting.py`).
- ASCII waveform/histogram/map rendering and dependency-free **SVG**
  line charts and event maps (`visualization.py`).
- Seeded synthetic catalogs (Gutenberg–Richter magnitudes), aftershock
  sequences, station networks and per-station simulated waveforms
  (`simulation.py`).

## Quick start

```bash
cd project56-geology-seismic-analyzer

# End-to-end synthetic demo (catalog + report + alert)
python3 -m geology_seismic_analyzer demo --events 120 --seed 42

# Magnitude / energy / moment
python3 -m geology_seismic_analyzer magnitude 7.1

# Distance and bearing
python3 -m geology_seismic_analyzer distance 35.0 140.0 36.0 141.0

# Generate, inspect and report on a catalog file
python3 -m geology_seismic_analyzer generate --events 200 --output data/catalog.json
python3 -m geology_seismic_analyzer stats data/catalog.json
python3 -m geology_seismic_analyzer report data/catalog.json --output report.md

# Waveform analysis with an ASCII seismogram
python3 -m geology_seismic_analyzer waveform --magnitude 6.0 --ascii

# Hazard screening for a scenario event
python3 -m geology_seismic_analyzer hazard --magnitude 6.5 --vs30 270

# Gutenberg-Richter b-value, histogram and map
python3 -m geology_seismic_analyzer bvalue --events 800

# SVG event map
python3 -m geology_seismic_analyzer map-svg --events 150 --output map.svg
```

## Python API

```python
from geology_seismic_analyzer import SeismicAPI

api = SeismicAPI(store_path="seismic.db")          # optional SQLite persistence
api.load_synthetic_catalog(n=300, seed=42)          # or import real data
print(api.catalog_statistics())
print(api.b_value(completeness_magnitude=3.0))

api.create_event(event_id="EV-1", origin_time="2026-01-01T00:00:00Z",
                 latitude=35.0, longitude=140.0, depth_km=18,
                 magnitude=6.4, region="Honshu")
print(api.alert_for("EV-1", population_density=2000))
print(api.hazard_assessment("EV-1", 35.6, 140.7, vs30_m_s=270))
print(api.search_region(35.0, 140.0, radius_km=250, min_magnitude=5.0))
print(api.report("markdown"))
api.export_file("catalog.geojson")
```

Every API method returns plain dicts/lists, so results serialize directly
to JSON. See [docs/api.md](docs/api.md) for the full surface.

## Project layout

```
geology_seismic_analyzer/
  __init__.py      public exports and version
  __main__.py      python -m entry point
  errors.py        typed exception hierarchy
  validation.py    input validation helpers
  models.py        Station, SeismicEvent, PhasePick, Fault, RockLayer
  geo.py           spherical geodesy
  magnitude.py     magnitude / moment / energy / intensity
  waveform.py      signal processing and spectra
  detection.py     STA/LTA picking and association
  location.py      hypocenter grid search
  catalog.py       catalog CRUD, statistics, b-value, sequences
  geology.py       rocks, velocity models, Vs30, faults
  hazard.py        PGA/PGV, risk, probability
  alerts.py        alert levels and rules
  io_formats.py    JSON / CSV / GeoJSON / XML
  persistence.py   SQLite store
  simulation.py    synthetic catalogs, networks, waveforms
  reporting.py     Markdown / HTML / JSON reports
  visualization.py ASCII and SVG rendering
  api.py           SeismicAPI facade
  cli.py           argparse command-line interface
tests/             unittest suite (69 tests)
docs/              architecture, usage, API and science notes
examples/          runnable example scripts
data/              sample catalog files
```

## Running the tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers geodesy, magnitude conversions, waveform processing,
detection, catalog statistics, location recovery, geology, hazard, all
four interchange formats, SQLite persistence, reporting, visualization,
the API facade and the CLI.

## Documentation

- [docs/architecture.md](docs/architecture.md) — subsystem design and data flow
- [docs/usage.md](docs/usage.md) — CLI cookbook and workflows
- [docs/api.md](docs/api.md) — `SeismicAPI` reference
- [docs/science.md](docs/science.md) — formulas, assumptions and limits

## License

MIT License.


---

## 🖼️ Project Snapshot

![Geology Seismic Analyzer cover](https://capsule-render.vercel.app/api?type=waving&color=0:355c7d,50:6c5b7b,100:c06c84&height=160&section=header&text=Geology%20Seismic%20Analyzer&fontSize=38&fontColor=ffffff&animation=fadeIn)

![Geology Seismic Analyzer repository card](https://github-readme-stats.vercel.app/api/pin/?username=marbdalftah72-spec&repo=geology-seismic-analyzer&theme=tokyonight&hide_border=true)

[🌐 Portfolio](https://marbdalftah72-spec.github.io/portfolio/) · [🐙 GitHub Profile](https://github.com/marbdalftah72-spec)
