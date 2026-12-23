"""ctypes bridge to the C++ racetrack shared library."""
from __future__ import annotations

import ctypes
import os
import sys
from dataclasses import dataclass

_LIBNAME = {"win32": "racetrack.dll", "darwin": "libracetrack.dylib"}.get(sys.platform, "libracetrack.so")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TRACK_DIR = os.path.normpath(os.path.join(BASE_DIR, "..", "tracks"))


class RtCarInfo(ctypes.Structure):
    _fields_ = [
        (n, ctypes.c_int)
        for n in (
            "x",
            "y",
            "vx",
            "vy",
            "steps",
            "crashes",
            "finished",
            "vehicle_type",
            "max_speed",
            "skip_turns",
        )
    ]


def _load() -> ctypes.CDLL:
    candidates = (
        os.path.join(BASE_DIR, _LIBNAME),
        os.path.join(BASE_DIR, "..", "build", _LIBNAME),
        os.path.join(BASE_DIR, "..", "build", "Release", _LIBNAME),
    )
    for path in candidates:
        if os.path.exists(path):
            lib = ctypes.CDLL(path)
            break
    else:
        raise FileNotFoundError(f"{_LIBNAME} not found - build coursework/ with CMake first")

    vp = ctypes.c_void_p
    i = ctypes.c_int
    ip = ctypes.POINTER(ctypes.c_int)
    sig = {
        "rt_track_create": (vp, [i, i, ctypes.c_char_p]),
        "rt_track_destroy": (None, [vp]),
        "rt_track_cell": (i, [vp, i, i]),
        "rt_race_create": (vp, [vp, ip, i]),
        "rt_race_destroy": (None, [vp]),
        "rt_race_turn": (i, [vp]),
        "rt_race_finished": (i, [vp]),
        "rt_get_car": (i, [vp, i, ctypes.POINTER(RtCarInfo)]),
        "rt_get_history": (i, [vp, i, ip, i]),
        "rt_apply_move": (i, [vp, i, i, i]),
        "rt_move_options": (None, [vp, i, ip]),
        "rt_ai_move": (i, [vp, i, i, ip, ip]),
        "rt_ai_plan": (i, [vp, i, i, ip, i]),
        "rt_last_error": (ctypes.c_char_p, []),
    }
    for name, (res, args) in sig.items():
        fn = getattr(lib, name)
        fn.restype = res
        fn.argtypes = args
    return lib


_lib = _load()

OK, CRASH, FINISH, ILLEGAL = 0, 1, 2, 3
OPT_ILLEGAL, OPT_SAFE, OPT_CRASH, OPT_FINISH = 0, 1, 2, 3
VEHICLES = {0: "Standard", 1: "Sport", 2: "Truck"}
STRATEGIES = {0: "Aggressive", 1: "Cautious"}


def _last_error() -> str:
    raw = _lib.rt_last_error()
    return raw.decode("utf-8", errors="replace") if raw else "unknown backend error"


@dataclass
class TrackData:
    name: str
    width: int
    height: int
    map_data: str  # rows joined with '\n'

    @staticmethod
    def from_file(path: str) -> "TrackData":
        with open(path, encoding="utf-8") as f:
            header = f.readline().strip()
            parts = header.split()
            if len(parts) != 2:
                raise ValueError(f"{path}: expected 'WIDTH HEIGHT' header, got {header!r}")
            try:
                w, h = int(parts[0]), int(parts[1])
            except ValueError as exc:
                raise ValueError(f"{path}: invalid dimensions {header!r}") from exc
            if w <= 0 or h <= 0:
                raise ValueError(f"{path}: track dimensions must be positive ({w}x{h})")

            rows = [line.rstrip("\r\n") for line in f]
        while rows and rows[-1] == "":
            rows.pop()
        if len(rows) < h:
            raise ValueError(f"{path}: expected {h} rows, found {len(rows)}")
        rows = rows[:h]
        for idx, row in enumerate(rows):
            if len(row) != w:
                raise ValueError(f"{path}: row {idx + 1} has width {len(row)}, expected {w}")
        name = os.path.splitext(os.path.basename(path))[0]
        return TrackData(name, w, h, "\n".join(rows))

    def to_file(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"{self.width} {self.height}\n{self.map_data}\n")


class Track:
    def __init__(self, data: TrackData):
        self.data = data
        self._h = _lib.rt_track_create(data.width, data.height, data.map_data.encode("utf-8"))
        if not self._h:
            raise ValueError(_last_error())

    def cell(self, x: int, y: int) -> int:
        return _lib.rt_track_cell(self._h, x, y)

    def close(self) -> None:
        h = getattr(self, "_h", None)
        if h and _lib is not None:
            self._h = None
            _lib.rt_track_destroy(h)

    def __del__(self) -> None:
        self.close()


class Race:
    def __init__(self, track: Track, vehicle_types: list[int]):
        if not vehicle_types:
            raise ValueError("at least one vehicle is required")
        self.track = track  # keep track handle alive longer than race handle
        arr = (ctypes.c_int * len(vehicle_types))(*vehicle_types)
        self._h = _lib.rt_race_create(track._h, arr, len(vehicle_types))
        if not self._h:
            raise ValueError(_last_error())
        self.count = len(vehicle_types)

    @property
    def turn(self) -> int:
        return _lib.rt_race_turn(self._h)

    @property
    def finished(self) -> bool:
        return bool(_lib.rt_race_finished(self._h))

    def car(self, i: int) -> RtCarInfo:
        info = RtCarInfo()
        if not _lib.rt_get_car(self._h, i, ctypes.byref(info)):
            raise IndexError(f"car index out of range: {i}")
        return info

    def cars(self) -> list[RtCarInfo]:
        return [self.car(i) for i in range(self.count)]

    def history_of(self, i: int, max_points: int = 2048) -> list[tuple[int, int]]:
        buf = (ctypes.c_int * (2 * max_points))()
        n = _lib.rt_get_history(self._h, i, buf, max_points)
        if n < 0:
            raise IndexError(f"could not read history for car {i}")
        return [(buf[2 * k], buf[2 * k + 1]) for k in range(n)]

    @property
    def history(self) -> list[list[tuple[int, int]]]:
        return [self.history_of(i) for i in range(self.count)]

    def move(self, i: int, ax: int, ay: int) -> int:
        return _lib.rt_apply_move(self._h, i, ax, ay)

    def options(self, i: int) -> list[int]:
        if i < 0 or i >= self.count:
            raise IndexError(f"car index out of range: {i}")
        mask = (ctypes.c_int * 9)()
        _lib.rt_move_options(self._h, i, mask)
        return list(mask)

    def ai_move(self, i: int, strategy: int) -> tuple[int, int, int]:
        if i < 0 or i >= self.count:
            raise IndexError(f"car index out of range: {i}")
        ax, ay = ctypes.c_int(), ctypes.c_int()
        expanded = _lib.rt_ai_move(self._h, i, strategy, ctypes.byref(ax), ctypes.byref(ay))
        return ax.value, ay.value, expanded

    def ai_plan(self, i: int, strategy: int, max_points: int = 256) -> list[tuple[int, int]]:
        if i < 0 or i >= self.count:
            raise IndexError(f"car index out of range: {i}")
        buf = (ctypes.c_int * (2 * max_points))()
        n = _lib.rt_ai_plan(self._h, i, strategy, buf, max_points)
        return [(buf[2 * k], buf[2 * k + 1]) for k in range(n)]

    def close(self) -> None:
        h = getattr(self, "_h", None)
        if h and _lib is not None:
            self._h = None
            _lib.rt_race_destroy(h)

    def __del__(self) -> None:
        self.close()
