"""SQLite persistence: tracks, leaderboard, matches, telemetry."""
from __future__ import annotations

import os
import sqlite3
import time

from backend import BASE_DIR, TrackData

DEFAULT_DB_PATH = os.path.join(BASE_DIR, "racetrack.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS Tracks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_name TEXT UNIQUE NOT NULL,
    grid_width INTEGER NOT NULL,
    grid_height INTEGER NOT NULL,
    map_data TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS Leaderboard (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id INTEGER NOT NULL REFERENCES Tracks(id) ON DELETE CASCADE,
    player_name TEXT NOT NULL,
    laps INTEGER NOT NULL DEFAULT 1,
    total_steps INTEGER NOT NULL,
    completion_time REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS Matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    track_id INTEGER REFERENCES Tracks(id) ON DELETE CASCADE,
    mode TEXT NOT NULL,
    started_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS TelemetryLog (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    match_id INTEGER NOT NULL REFERENCES Matches(id) ON DELETE CASCADE,
    car_index INTEGER NOT NULL DEFAULT 0,
    step_number INTEGER NOT NULL,
    x INTEGER NOT NULL,
    y INTEGER NOT NULL,
    vx INTEGER NOT NULL,
    vy INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_lb_track ON Leaderboard(track_id, total_steps);
CREATE INDEX IF NOT EXISTS idx_tel_match ON TelemetryLog(match_id, car_index, step_number);
"""


class Database:
    def __init__(self, path: str = DEFAULT_DB_PATH):
        self.path = path
        self.conn = sqlite3.connect(path)
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)

    def __enter__(self) -> "Database":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def close(self) -> None:
        if self.conn is not None:
            self.conn.commit()
            self.conn.close()
            self.conn = None  # type: ignore[assignment]

    # --- Tracks ---
    def save_track(self, t: TrackData) -> int:
        self.conn.execute(
            "INSERT INTO Tracks(track_name, grid_width, grid_height, map_data) VALUES (?,?,?,?) "
            "ON CONFLICT(track_name) DO UPDATE SET grid_width=excluded.grid_width, "
            "grid_height=excluded.grid_height, map_data=excluded.map_data",
            (t.name, t.width, t.height, t.map_data),
        )
        self.conn.commit()
        return self.track_id(t.name)

    def track_id(self, name: str) -> int:
        row = self.conn.execute("SELECT id FROM Tracks WHERE track_name=?", (name,)).fetchone()
        if row is None:
            raise KeyError(f"track not found in database: {name!r}")
        return int(row[0])

    def list_tracks(self) -> list[TrackData]:
        rows = self.conn.execute(
            "SELECT track_name, grid_width, grid_height, map_data FROM Tracks ORDER BY id"
        )
        return [TrackData(*r) for r in rows]

    # --- Leaderboard ---
    def add_result(self, track_id: int, player: str, steps: int, seconds: float, laps: int = 1) -> None:
        self.conn.execute(
            "INSERT INTO Leaderboard(track_id, player_name, laps, total_steps, completion_time) "
            "VALUES (?,?,?,?,?)",
            (track_id, player, laps, steps, seconds),
        )
        self.conn.commit()

    def top(self, track_id: int, limit: int = 10) -> list[tuple[str, int, float]]:
        return self.conn.execute(
            "SELECT player_name, total_steps, completion_time FROM Leaderboard "
            "WHERE track_id=? ORDER BY total_steps, completion_time LIMIT ?",
            (track_id, limit),
        ).fetchall()

    # --- Telemetry ---
    def new_match(self, track_id: int, mode: str) -> int:
        cur = self.conn.execute(
            "INSERT INTO Matches(track_id, mode, started_at) VALUES (?,?,?)",
            (track_id, mode, time.time()),
        )
        self.conn.commit()
        return int(cur.lastrowid)

    def log(self, match_id: int, car: int, step: int, x: int, y: int, vx: int, vy: int) -> None:
        self.conn.execute(
            "INSERT INTO TelemetryLog(match_id, car_index, step_number, x, y, vx, vy) "
            "VALUES (?,?,?,?,?,?,?)",
            (match_id, car, step, x, y, vx, vy),
        )

    def commit(self) -> None:
        self.conn.commit()

    def telemetry(self, match_id: int, car: int) -> list[tuple[int, int, int, int, int]]:
        return self.conn.execute(
            "SELECT step_number, x, y, vx, vy FROM TelemetryLog "
            "WHERE match_id=? AND car_index=? ORDER BY step_number",
            (match_id, car),
        ).fetchall()
