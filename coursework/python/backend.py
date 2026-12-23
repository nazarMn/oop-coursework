"""ctypes bridge to the C++ racetrack shared library."""
from __future__ import annotations
import ctypes, os, sys
from dataclasses import dataclass

_LIBNAME = {"win32": "racetrack.dll", "darwin": "libracetrack.dylib"}.get(sys.platform, "libracetrack.so")


class RtCarInfo(ctypes.Structure):
    _fields_ = [(n, ctypes.c_int) for n in
                ("x", "y", "vx", "vy", "steps", "crashes", "finished", "vehicle_type", "max_speed")]


def _load() -> ctypes.CDLL:
    here = os.path.dirname(os.path.abspath(__file__))
    for p in (os.path.join(here, _LIBNAME), os.path.join(here, "..", "build", _LIBNAME),
              os.path.join(here, "..", "build", "Release", _LIBNAME)):
        if os.path.exists(p):
            lib = ctypes.CDLL(p)
            break
    else:
        raise FileNotFoundError(f"{_LIBNAME} not found - build with CMake first")
    vp, i, ip = ctypes.c_void_p, ctypes.c_int, ctypes.POINTER(ctypes.c_int)
    sig = {
        "rt_track_create": (vp, [i, i, ctypes.c_char_p]), "rt_track_destroy": (None, [vp]),
        "rt_track_cell": (i, [vp, i, i]), "rt_race_create": (vp, [vp, ip, i]),
        "rt_race_destroy": (None, [vp]), "rt_race_turn": (i, [vp]), "rt_race_finished": (i, [vp]),
        "rt_get_car": (i, [vp, i, ctypes.POINTER(RtCarInfo)]), "rt_apply_move": (i, [vp, i, i, i]),
        "rt_move_options": (None, [vp, i, ip]), "rt_ai_move": (i, [vp, i, i, ip, ip]),
        "rt_ai_plan": (i, [vp, i, i, ip, i]), "rt_last_error": (ctypes.c_char_p, []),
    }
    for name, (res, args) in sig.items():
        f = getattr(lib, name)
        f.restype, f.argtypes = res, args
    return lib


_lib = _load()

OK, CRASH, FINISH, ILLEGAL = range(4)
VEHICLES = {0: "Standard", 1: "Sport", 2: "Truck"}
STRATEGIES = {0: "Aggressive", 1: "Cautious"}


@dataclass
class TrackData:
    name: str
    width: int
    height: int
    map_data: str  # rows joined with '\n'

    @staticmethod
    def from_file(path: str) -> "TrackData":
        with open(path, encoding="utf-8") as f:
            w, h = map(int, f.readline().split())
            rows = [line.rstrip("\n") for line in f][:h]
        return TrackData(os.path.splitext(os.path.basename(path))[0], w, h, "\n".join(rows))

    def to_file(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"{self.width} {self.height}\n{self.map_data}\n")


class Track:
    def __init__(self, data: TrackData):
        self.data = data
        self._h = _lib.rt_track_create(data.width, data.height, data.map_data.encode())
        if not self._h:
            raise ValueError(_lib.rt_last_error().decode())

    def cell(self, x: int, y: int) -> int:
        return _lib.rt_track_cell(self._h, x, y)

    def __del__(self):
        if getattr(self, "_h", None):
            _lib.rt_track_destroy(self._h)


class Race:
    def __init__(self, track: Track, vehicle_types: list[int]):
        self.track = track  # keep track alive
        arr = (ctypes.c_int * len(vehicle_types))(*vehicle_types)
        self._h = _lib.rt_race_create(track._h, arr, len(vehicle_types))
        if not self._h:
            raise ValueError(_lib.rt_last_error().decode())
        self.count = len(vehicle_types)
        self.history: list[list[tuple[int, int]]] = [[(c.x, c.y)] for c in self.cars()]

    @property
    def turn(self) -> int: return _lib.rt_race_turn(self._h)

    @property
    def finished(self) -> bool: return bool(_lib.rt_race_finished(self._h))

    def car(self, i: int) -> RtCarInfo:
        info = RtCarInfo()
        _lib.rt_get_car(self._h, i, ctypes.byref(info))
        return info

    def cars(self) -> list[RtCarInfo]: return [self.car(i) for i in range(self.count)]

    def move(self, i: int, ax: int, ay: int) -> int:
        res = _lib.rt_apply_move(self._h, i, ax, ay)
        if res != ILLEGAL:
            c = self.car(i)
            self.history[i].append((c.x, c.y))
        return res

    def options(self, i: int) -> list[int]:
        mask = (ctypes.c_int * 9)()
        _lib.rt_move_options(self._h, i, mask)
        return list(mask)

    def ai_move(self, i: int, strategy: int) -> tuple[int, int, int]:
        ax, ay = ctypes.c_int(), ctypes.c_int()
        expanded = _lib.rt_ai_move(self._h, i, strategy, ctypes.byref(ax), ctypes.byref(ay))
        return ax.value, ay.value, expanded

    def ai_plan(self, i: int, strategy: int, max_points: int = 256) -> list[tuple[int, int]]:
        buf = (ctypes.c_int * (2 * max_points))()
        n = _lib.rt_ai_plan(self._h, i, strategy, buf, max_points)
        return [(buf[2 * k], buf[2 * k + 1]) for k in range(n)]

    def __del__(self):
        if getattr(self, "_h", None):
            _lib.rt_race_destroy(self._h)
