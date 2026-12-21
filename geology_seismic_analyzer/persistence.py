"""SQLite persistence for events and stations (stdlib sqlite3)."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .errors import DuplicateError, NotFoundError, StoreError
from .models import SeismicEvent, Station

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
  event_id TEXT PRIMARY KEY, origin_time TEXT NOT NULL, latitude REAL NOT NULL,
  longitude REAL NOT NULL, depth_km REAL NOT NULL, magnitude REAL NOT NULL,
  magnitude_type TEXT NOT NULL, region TEXT NOT NULL, event_type TEXT NOT NULL,
  uncertainty_km REAL NOT NULL, reviewed INTEGER NOT NULL, tags TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_events_time ON events(origin_time);
CREATE INDEX IF NOT EXISTS idx_events_mag ON events(magnitude);
CREATE TABLE IF NOT EXISTS stations (
  code TEXT PRIMARY KEY, name TEXT NOT NULL, latitude REAL NOT NULL,
  longitude REAL NOT NULL, elevation_m REAL NOT NULL, network TEXT NOT NULL,
  channels TEXT NOT NULL, active INTEGER NOT NULL);
"""


class SeismicStore:
    """A small durable store; use as a context manager or call close()."""

    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        try:
            self._conn = sqlite3.connect(self.path)
            self._conn.row_factory = sqlite3.Row
            self._conn.executescript(_SCHEMA)
            self._conn.commit()
        except sqlite3.Error as exc:
            raise StoreError(str(exc)) from exc

    def __enter__(self): return self
    def __exit__(self, *exc): self.close()
    def close(self): self._conn.close()

    # -- events ---------------------------------------------------------
    def add_event(self, event: SeismicEvent, *, replace: bool = False) -> SeismicEvent:
        verb = "INSERT OR REPLACE" if replace else "INSERT"
        try:
            self._conn.execute(
                f"{verb} INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (event.event_id, event.origin_time.isoformat(), event.latitude,
                 event.longitude, event.depth_km, event.magnitude, event.magnitude_type,
                 event.region, event.event_type, event.uncertainty_km,
                 int(event.reviewed), json.dumps(list(event.tags))))
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(f"event {event.event_id} already exists") from exc
        return event

    def add_events(self, events, *, replace: bool = False) -> int:
        count = 0
        for event in events:
            self.add_event(event, replace=replace); count += 1
        return count

    @staticmethod
    def _row_to_event(row) -> SeismicEvent:
        return SeismicEvent(event_id=row["event_id"], origin_time=row["origin_time"],
                            latitude=row["latitude"], longitude=row["longitude"],
                            depth_km=row["depth_km"], magnitude=row["magnitude"],
                            magnitude_type=row["magnitude_type"], region=row["region"],
                            event_type=row["event_type"], uncertainty_km=row["uncertainty_km"],
                            reviewed=bool(row["reviewed"]), tags=tuple(json.loads(row["tags"])))

    def get_event(self, event_id: str) -> SeismicEvent:
        row = self._conn.execute("SELECT * FROM events WHERE event_id=?", (event_id,)).fetchone()
        if row is None:
            raise NotFoundError(f"event {event_id} not found")
        return self._row_to_event(row)

    def delete_event(self, event_id: str) -> None:
        cursor = self._conn.execute("DELETE FROM events WHERE event_id=?", (event_id,))
        self._conn.commit()
        if cursor.rowcount == 0:
            raise NotFoundError(f"event {event_id} not found")

    def query_events(self, *, min_magnitude=None, region_contains=None,
                     start=None, end=None, limit=1000) -> list[SeismicEvent]:
        clauses, params = [], []
        if min_magnitude is not None:
            clauses.append("magnitude >= ?"); params.append(min_magnitude)
        if region_contains:
            clauses.append("region LIKE ?"); params.append(f"%{region_contains}%")
        if start:
            clauses.append("origin_time >= ?"); params.append(str(start))
        if end:
            clauses.append("origin_time <= ?"); params.append(str(end))
        sql = "SELECT * FROM events"
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY origin_time LIMIT ?"; params.append(int(limit))
        return [self._row_to_event(r) for r in self._conn.execute(sql, params)]

    def count_events(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

    # -- stations -------------------------------------------------------
    def add_station(self, station: Station, *, replace: bool = False) -> Station:
        verb = "INSERT OR REPLACE" if replace else "INSERT"
        try:
            self._conn.execute(f"{verb} INTO stations VALUES (?,?,?,?,?,?,?,?)",
                               (station.code, station.name, station.latitude, station.longitude,
                                station.elevation_m, station.network,
                                json.dumps(list(station.channels)), int(station.active)))
            self._conn.commit()
        except sqlite3.IntegrityError as exc:
            raise DuplicateError(f"station {station.code} already exists") from exc
        return station

    def list_stations(self, *, active_only: bool = False) -> list[Station]:
        sql = "SELECT * FROM stations" + (" WHERE active=1" if active_only else "") + " ORDER BY code"
        return [Station(code=r["code"], name=r["name"], latitude=r["latitude"],
                        longitude=r["longitude"], elevation_m=r["elevation_m"],
                        network=r["network"], channels=tuple(json.loads(r["channels"])),
                        active=bool(r["active"])) for r in self._conn.execute(sql)]

    def summary(self) -> dict:
        row = self._conn.execute(
            "SELECT COUNT(*) n, MAX(magnitude) max_mag, AVG(depth_km) avg_depth FROM events").fetchone()
        return {"path": self.path, "events": row["n"], "max_magnitude": row["max_mag"],
                "average_depth_km": row["avg_depth"],
                "stations": self._conn.execute("SELECT COUNT(*) FROM stations").fetchone()[0]}
