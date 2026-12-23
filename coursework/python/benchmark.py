"""AI vs AI benchmark: runs both heuristics headless, stores telemetry, and plots speed graphs."""
from __future__ import annotations

import argparse
import os
import time

from backend import BASE_DIR, ILLEGAL, STRATEGIES, TRACK_DIR, VEHICLES, Race, Track, TrackData
from database import DEFAULT_DB_PATH, Database


def run(track_path: str, vehicle: int = 0, db_path: str = DEFAULT_DB_PATH) -> int:
    with Database(db_path) as db:
        td = TrackData.from_file(track_path)
        tid = db.save_track(td)
        track = Track(td)
        race = Race(track, [vehicle, vehicle])
        mid = db.new_match(tid, "AIvsAI")
        t0 = time.time()
        nodes = [0, 0]
        logged_steps = [0, 0]

        for i, c in enumerate(race.cars()):
            db.log(mid, i, 0, c.x, c.y, c.vx, c.vy)

        try:
            while not race.finished and sum(c.steps for c in race.cars()) < 1000:
                i = race.turn
                ax, ay, exp = race.ai_move(i, i)  # car 0 Aggressive, car 1 Cautious
                nodes[i] += max(exp, 0)
                res = race.move(i, ax, ay)
                if res == ILLEGAL:
                    print(f"Aborting: AI {STRATEGIES[i]} produced illegal move ({ax}, {ay})")
                    break
                for k, c in enumerate(race.cars()):
                    prev = logged_steps[k]
                    if c.steps > prev:
                        for step_num in range(prev + 1, c.steps + 1):
                            vx, vy = (c.vx, c.vy) if step_num == c.steps else (0, 0)
                            db.log(mid, k, step_num, c.x, c.y, vx, vy)
                        logged_steps[k] = c.steps
            db.commit()

            elapsed = time.time() - t0
            print(f"Track: {td.name} | Vehicle: {VEHICLES[vehicle]}")
            for i, c in enumerate(race.cars()):
                status = "FIN" if c.finished else "DNF"
                print(
                    f"  {STRATEGIES[i]:>10}: {status} steps={c.steps} "
                    f"crashes={c.crashes} expanded={nodes[i]}"
                )
                if c.finished:
                    db.add_result(tid, f"AI-{STRATEGIES[i]}", c.steps, elapsed)
        finally:
            race.close()
            track.close()
        return mid


def plot(match_id: int, db_path: str = DEFAULT_DB_PATH, out_path: str | None = None, show: bool = True) -> None:
    import matplotlib.pyplot as plt

    target = out_path or os.path.join(BASE_DIR, "speed_profile.png")
    with Database(db_path) as db:
        for i in range(2):
            rows = db.telemetry(match_id, i)
            plt.plot(
                [r[0] for r in rows],
                [max(abs(r[3]), abs(r[4])) for r in rows],
                marker="o",
                label=STRATEGIES[i],
            )
    plt.xlabel("Step")
    plt.ylabel("Speed |v|∞ (cells/turn)")
    plt.title("AI vs AI speed profile")
    plt.legend()
    plt.grid(True)
    plt.savefig(target, dpi=120)
    print(f"Saved plot to {target}")
    if show:
        plt.show()
    plt.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run headless AI vs AI benchmark")
    parser.add_argument(
        "track",
        nargs="?",
        default=os.path.join(TRACK_DIR, "hairpin.txt"),
        help="Path to track file (default: coursework/tracks/hairpin.txt)",
    )
    parser.add_argument("--vehicle", type=int, choices=sorted(VEHICLES), default=0, help="0=Standard, 1=Sport, 2=Truck")
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="SQLite database path")
    parser.add_argument("--out", default=os.path.join(BASE_DIR, "speed_profile.png"), help="Output PNG path")
    parser.add_argument("--no-show", action="store_true", help="Save graph without opening a window")
    args = parser.parse_args()

    mid = run(args.track, vehicle=args.vehicle, db_path=args.db)
    try:
        plot(mid, db_path=args.db, out_path=args.out, show=not args.no_show)
    except ImportError:
        print("Install matplotlib to generate speed profile graphs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
