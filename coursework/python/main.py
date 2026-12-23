"""Entry point. Usage:
  python main.py                      # menu (PvAI, PvP local, AIvAI, editor)
  python main.py --host 5555          # networked PvP host
  python main.py --join 127.0.0.1 5555
"""
from __future__ import annotations
import os, sys
import pygame
from backend import TrackData
from database import Database
from gui import CELL, EditorScreen, Player, RaceScreen
from network import NetPeer

TRACK_DIR = os.path.join(os.path.dirname(__file__), "..", "tracks")


def load_tracks(db: Database) -> list[TrackData]:
    for f in sorted(os.listdir(TRACK_DIR)):
        if f.endswith(".txt"): db.save_track(TrackData.from_file(os.path.join(TRACK_DIR, f)))
    return db.list_tracks()


def main() -> None:
    db = Database()
    tracks = load_tracks(db); ti = 0
    pygame.init()
    w = max(t.width for t in tracks) * CELL; h = max(t.height for t in tracks) * CELL + 110
    screen = pygame.display.set_mode((w, h)); pygame.display.set_caption("Racetrack — OOP coursework")
    font = pygame.font.SysFont("consolas", 22); clock = pygame.time.Clock()
    net = None; scene = None
    if "--host" in sys.argv:
        net = NetPeer.host(int(sys.argv[sys.argv.index("--host") + 1]))
        scene = RaceScreen(screen, db, tracks[0], [Player("Host", "human"), Player("Guest", "remote")], "PvP-net", net)
    elif "--join" in sys.argv:
        k = sys.argv.index("--join"); net = NetPeer.join(sys.argv[k + 1], int(sys.argv[k + 2]))
        scene = RaceScreen(screen, db, tracks[0], [Player("Host", "remote"), Player("Guest", "human")], "PvP-net", net)
    menu = ["1  Player vs AI (Cautious)", "2  Player vs Player (hot-seat)", "3  AI Aggressive vs AI Cautious",
            "4  Track editor", "T  Next track", "Q  Quit"]
    running = True
    while running:
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT: running = False
            elif scene:
                if not scene.handle(ev): scene = None
            elif ev.type == pygame.KEYDOWN:
                t = tracks[ti]
                if ev.key == pygame.K_1:
                    scene = RaceScreen(screen, db, t, [Player("You", "human"), Player("Bot", "ai", 1, 1)], "PvAI")
                elif ev.key == pygame.K_2:
                    scene = RaceScreen(screen, db, t, [Player("P1", "human"), Player("P2", "human", 2)], "PvP")
                elif ev.key == pygame.K_3:
                    scene = RaceScreen(screen, db, t, [Player("Aggro", "ai", 0, 0), Player("Safe", "ai", 0, 1)], "AIvAI")
                elif ev.key == pygame.K_4: scene = EditorScreen(screen, db, t)
                elif ev.key == pygame.K_t: tracks = db.list_tracks(); ti = (ti + 1) % len(tracks)
                elif ev.key == pygame.K_q: running = False
        if scene: scene.update(); scene.draw()
        else:
            screen.fill((20, 22, 28))
            screen.blit(font.render(f"RACETRACK   track: {tracks[ti].name}", True, (255, 200, 0)), (40, 40))
            for k, line in enumerate(menu): screen.blit(font.render(line, True, (230, 230, 230)), (40, 100 + 34 * k))
        pygame.display.flip(); clock.tick(60)
    db.commit(); pygame.quit()


if __name__ == "__main__":
    main()
