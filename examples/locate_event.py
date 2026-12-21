"""Locate a synthetic event from simulated station arrival times.

Run from the project root:  python3 examples/locate_event.py
"""
import json
import math
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from geology_seismic_analyzer import SeismicAPI
from geology_seismic_analyzer.geo import haversine_km
from geology_seismic_analyzer.simulation import generate_network

TRUE_LAT, TRUE_LON, TRUE_DEPTH = 35.2, 140.1, 12.0
VELOCITY = 6.0


def main() -> None:
    api = SeismicAPI()
    stations = generate_network(8, seed=3, centre=(35.0, 140.0), radius_km=160)
    origin = datetime(2026, 1, 1, tzinfo=timezone.utc)
    picks = []
    for station in stations:
        api.register_station(**station.to_dict())
        epi = haversine_km(TRUE_LAT, TRUE_LON, station.latitude, station.longitude)
        travel = math.hypot(epi, TRUE_DEPTH) / VELOCITY
        picks.append({"station_code": station.code, "phase": "P",
                      "arrival_time": origin + timedelta(seconds=travel)})
    result = api.locate(picks, velocity_km_s=VELOCITY)
    print(f"True hypocenter:  lat={TRUE_LAT} lon={TRUE_LON} depth={TRUE_DEPTH} km")
    print("Located:")
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
