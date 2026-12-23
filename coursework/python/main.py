"""Entry point. Usage:
  python main.py                              # menu (PvAI, PvP local, AIvAI, editor, leaderboard)
  python main.py --host 5555                  # networked PvP host
  python main.py --join 127.0.0.1 5555        # networked PvP client
  python main.py --track oval --host 5555     # choose track for networked PvP
"""
from __future__ import annotations

import argparse
import os
import sys

import pygame

from backend import TRACK_DIR, VEHICLES, TrackData
from database import Database
from gui import CELL, EditorScreen, LeaderboardScreen, Player, RaceScreen
from network import NetPeer


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Racetrack — OOP coursework")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--host", type=int, metavar="PORT", help="Host a networked PvP match")
    group.add_argument("--join", nargs=2, metavar=("IP", "PORT"), help="Join a networked PvP match")
    parser.add_argument("--track", metavar="NAME", help="Track name for networked mode")
    return parser.parse_args(argv)


def load_tracks(db: Database) -> list[TrackData]:
    if os.path.isdir(TRACK_DIR):
        for fname in sorted(os.listdir(TRACK_DIR)):
            if not fname.endswith(".txt"):
                continue
            path = os.path.join(TRACK_DIR, fname)
            try:
                db.save_track(TrackData.from_file(path))
            except Exception as exc:
                print(f"Skipping invalid track file {fname}: {exc}", file=sys.stderr)
    return db.list_tracks()


def _select_track(tracks: list[TrackData], name: str | None) -> TrackData:
    if not name:
        return tracks[0]
    for td in tracks:
        if td.name == name:
            return td
    available = ", ".join(t.name for t in tracks)
    raise ValueError(f"Track {name!r} not found. Available: {available}")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    with Database() as db:
        tracks = load_tracks(db)
        if not tracks:
            print(f"No valid tracks found in {TRACK_DIR}", file=sys.stderr)
            return 1

        ti = 0
        vehicle_idx = 0
        status_msg = ""
        net: NetPeer | None = None
        scene = None

        pygame.init()
        try:
            w = max(max(t.width for t in tracks) * CELL, 640)
            h = max(max(t.height for t in tracks) * CELL + 110, 440)
            screen = pygame.display.set_mode((w, h))
            pygame.display.set_caption("Racetrack — OOP coursework")
            font = pygame.font.SysFont("consolas", 22)
            small_font = pygame.font.SysFont("consolas", 16)
            clock = pygame.time.Clock()

            if args.host is not None:
                td = _select_track(tracks, args.track)
                net = NetPeer.host(args.host)
                scene = RaceScreen(
                    screen, db, td, [Player("Host", "human"), Player("Guest", "remote")], "PvP-net", net
                )
                net = None  # owned by RaceScreen now
            elif args.join is not None:
                host_ip, port_str = args.join
                port = int(port_str)
                td = _select_track(tracks, args.track)
                net = NetPeer.join(host_ip, port)
                scene = RaceScreen(
                    screen, db, td, [Player("Host", "remote"), Player("Guest", "human")], "PvP-net", net
                )
                net = None

            menu = [
                "1  Player vs AI (Cautious)",
                "2  Player vs Player (hot-seat)",
                "3  AI Aggressive vs AI Cautious",
                "4  Track editor",
                "L  Leaderboard",
                "T  Next track",
                "V  Cycle vehicle",
                "Q  Quit",
            ]

            running = True
            while running:
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT:
                        running = False
                    elif scene is not None:
                        if not scene.handle(ev):
                            was_editor = isinstance(scene, EditorScreen)
                            scene.close()
                            scene = None
                            if was_editor:
                                tracks = db.list_tracks()
                                if tracks:
                                    ti = ti % len(tracks)
                    elif ev.type == pygame.KEYDOWN:
                        status_msg = ""
                        t = tracks[ti]
                        try:
                            if ev.key == pygame.K_1:
                                scene = RaceScreen(
                                    screen,
                                    db,
                                    t,
                                    [Player("You", "human", vehicle_idx), Player("Bot", "ai", 1, 1)],
                                    "PvAI",
                                )
                            elif ev.key == pygame.K_2:
                                scene = RaceScreen(
                                    screen,
                                    db,
                                    t,
                                    [Player("P1", "human", vehicle_idx), Player("P2", "human", 2)],
                                    "PvP",
                                )
                            elif ev.key == pygame.K_3:
                                scene = RaceScreen(
                                    screen,
                                    db,
                                    t,
                                    [
                                        Player("Aggro", "ai", vehicle_idx, 0),
                                        Player("Safe", "ai", vehicle_idx, 1),
                                    ],
                                    "AIvAI",
                                )
                            elif ev.key == pygame.K_4:
                                scene = EditorScreen(screen, db, t)
                            elif ev.key == pygame.K_l:
                                scene = LeaderboardScreen(screen, db, tracks, ti)
                            elif ev.key == pygame.K_t:
                                tracks = db.list_tracks()
                                if tracks:
                                    ti = (ti + 1) % len(tracks)
                            elif ev.key == pygame.K_v:
                                vehicle_idx = (vehicle_idx + 1) % len(VEHICLES)
                            elif ev.key == pygame.K_q:
                                running = False
                        except Exception as exc:
                            status_msg = f"Error: {exc}"

                if scene is not None:
                    scene.update()
                    scene.draw()
                else:
                    screen.fill((20, 22, 28))
                    header = f"RACETRACK   track: {tracks[ti].name}   vehicle: {VEHICLES[vehicle_idx]}"
                    screen.blit(font.render(header, True, (255, 200, 0)), (40, 40))
                    for k, line in enumerate(menu):
                        screen.blit(font.render(line, True, (230, 230, 230)), (40, 100 + 34 * k))
                    if status_msg:
                        screen.blit(small_font.render(status_msg, True, (255, 110, 110)), (40, 100 + 34 * len(menu) + 12))

                pygame.display.flip()
                clock.tick(60)
        finally:
            if scene is not None:
                scene.close()
            if net is not None:
                net.close()
            pygame.quit()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
