# Usage cookbook

All commands run from the project root with no installation step:
`python3 -m geology_seismic_analyzer <command>`. Add `--help` to any
command for its options.

## 1. Explore with synthetic data

```bash
python3 -m geology_seismic_analyzer demo --events 200 --seed 7
python3 -m geology_seismic_analyzer bvalue --events 1000 --completeness 3.0
python3 -m geology_seismic_analyzer map-svg --events 200 --output map.svg
```

The demo prints a full Markdown catalog report plus the alert
classification of the largest event.

## 2. Work with catalog files

```bash
# Create a catalog in any supported format
python3 -m geology_seismic_analyzer generate --events 300 --format csv --output data/catalog.csv
python3 -m geology_seismic_analyzer generate --events 300 --format geojson --output data/catalog.geojson

# Inspect and report (format inferred from the extension)
python3 -m geology_seismic_analyzer stats data/catalog.csv
python3 -m geology_seismic_analyzer report data/catalog.geojson --output report.md
```

Formats: `json`, `csv`, `geojson`, `xml` (QuakeML-flavoured). The same
event schema is used everywhere; see `docs/api.md` for field definitions.

## 3. Waveforms

```bash
python3 -m geology_seismic_analyzer waveform --magnitude 6.2 --ascii
```

Prints a JSON summary (RMS, peak, dominant frequency, STA/LTA detections)
and optionally an ASCII seismogram. In Python, `waveform.generate_synthetic`
and `detection.detect_onsets` expose the same pipeline for your own samples,
and `io_formats.waveform_from_csv` reads `time_s,amplitude` CSV files.

## 4. Hazard screening

```bash
python3 -m geology_seismic_analyzer hazard \
  --magnitude 6.8 --depth-km 12 \
  --event-lat 35.0 --event-lon 140.0 \
  --site-lat 35.4 --site-lon 140.6 \
  --vs30 270 --population-density 3000
```

Lower `--vs30` (softer soil) increases PGA through site amplification;
higher population density increases the risk score at the same shaking.

## 5. Python workflows

```python
from geology_seismic_analyzer import SeismicAPI

api = SeismicAPI()
api.import_file("data/catalog.json")
nearby = api.search_region(35.0, 140.0, radius_km=300, min_magnitude=5.0)
for event in nearby:
    print(event["event_id"], event["magnitude"], event["distance_km"])
print(api.report("json"))
```

Persistent workflow:

```python
api = SeismicAPI(store_path="seismic.db")   # creates or reopens the store
api.load_synthetic_catalog(n=100)           # in-memory only
api.create_event(event_id="EV-9", origin_time="2026-02-01T00:00:00Z",
                 latitude=34.5, longitude=139.5, depth_km=30,
                 magnitude=5.8, region="Honshu")   # also written to SQLite
api.close()
```

## 6. Location from picks

Register stations, then submit phase picks; the grid search returns the
hypocenter, origin time, RMS residual, azimuthal gap and per-station
residuals. See `examples/locate_event.py` for a runnable script.
