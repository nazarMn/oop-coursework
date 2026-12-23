"""AI vs AI benchmark: runs both heuristics headless, stores telemetry and plots speed graphs."""
from __future__ import annotations
import sys, time
from backend import Race, Track, TrackData, STRATEGIES
from database import Database


def run(track_path: str, vehicle: int = 0, db_path: str = "racetrack.db") -> int:
    db = Database(db_path)
    td = TrackData.from_file(track_path)
    tid = db.save_track(td)
    race = Race(Track(td), [vehicle, vehicle])
    mid = db.new_match(tid, "AIvsAI")
    t0 = time.time(); nodes = [0, 0]
    while not race.finished and sum(c.steps for c in race.cars()) < 1000:
        i = race.turn
        ax, ay, exp = race.ai_move(i, i)  # car 0 Aggressive, car 1 Cautious
        nodes[i] += max(exp, 0)
        race.move(i, ax, ay)
        c = race.car(i); db.log(mid, i, c.steps, c.x, c.y, c.vx, c.vy)
    db.commit()
    for i, c in enumerate(race.cars()):
        print(f"{STRATEGIES[i]:>10}: steps={c.steps} crashes={c.crashes} expanded={nodes[i]}")
        db.add_result(tid, f"AI-{STRATEGIES[i]}", c.steps, time.time() - t0)
    return mid


def plot(match_id: int, db_path: str = "racetrack.db") -> None:
    import matplotlib.pyplot as plt
    db = Database(db_path)
    for i in range(2):
        rows = db.telemetry(match_id, i)
        plt.plot([r[0] for r in rows], [max(abs(r[3]), abs(r[4])) for r in rows], marker="o", label=STRATEGIES[i])
    plt.xlabel("Step"); plt.ylabel("Speed |v|∞ (cells/turn)"); plt.title("AI vs AI speed profile")
    plt.legend(); plt.grid(True); plt.savefig("speed_profile.png", dpi=120); plt.show()


if __name__ == "__main__":
    mid = run(sys.argv[1] if len(sys.argv) > 1 else "../tracks/hairpin.txt")
    try: plot(mid)
    except ImportError: print("pip install matplotlib to see graphs")
