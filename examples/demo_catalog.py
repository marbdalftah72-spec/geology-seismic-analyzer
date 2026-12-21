"""End-to-end catalog demo: simulate, analyze, report.

Run from the project root:  python3 examples/demo_catalog.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geology_seismic_analyzer import SeismicAPI


def main() -> None:
    api = SeismicAPI()
    stats = api.load_synthetic_catalog(n=300, seed=42)
    print("Catalog statistics:")
    print(json.dumps({k: stats[k] for k in
                      ("count", "magnitude_max", "magnitude_mean",
                       "equivalent_magnitude", "events_per_year")}, indent=2))
    print("Gutenberg-Richter:", json.dumps(api.b_value(3.0), indent=2))
    largest = api.catalog.largest(1)[0]
    print("Largest event alert:")
    print(json.dumps(api.alert_for(largest.event_id, population_density=2000), indent=2))
    print("Aftershock simulation (first 3):")
    for shock in api.simulate_aftershocks(largest.event_id, n=10)[:3]:
        print(" ", shock["event_id"], "M", shock["magnitude"], shock["origin_time"])


if __name__ == "__main__":
    main()
