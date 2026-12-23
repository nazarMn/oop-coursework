"""Pygame front-end: race view (9-cell acceleration picker, inertia vector, AI plan) + track editor."""
from __future__ import annotations
import time
import pygame
from backend import Race, Track, TrackData, CRASH, FINISH, VEHICLES, STRATEGIES
from database import Database
from network import NetPeer

CELL = 22
COLORS = {0: (40, 44, 52), 1: (225, 225, 215), 2: (120, 200, 255), 3: (255, 255, 255)}
CAR_COLORS = [(230, 60, 60), (60, 120, 230), (40, 170, 90), (220, 160, 30)]


class Player:
    """Controller of one car: human (mouse), AI (strategy), or remote (network)."""
    def __init__(self, name: str, kind: str, vehicle: int = 0, strategy: int = 0):
        self.name, self.kind, self.vehicle, self.strategy = name, kind, vehicle, strategy


class RaceScreen:
    def __init__(self, screen, db: Database, tdata: TrackData, players: list[Player],
                 mode: str, net: NetPeer | None = None, ai_delay: float = 0.25):
        self.screen, self.db, self.players, self.net = screen, db, players, net
        self.track = Track(tdata)
        self.tdata = tdata
        self.race = Race(self.track, [p.vehicle for p in players])
        self.track_id = db.save_track(tdata)
        self.match_id = db.new_match(self.track_id, mode)
        self.t0 = time.time(); self.ai_delay = ai_delay; self.last_ai = 0.0
        self.font = pygame.font.SysFont("consolas", 16)
        self.show_plan = True; self.message = ""; self.saved = False
        for i, c in enumerate(self.race.cars()):
            db.log(self.match_id, i, 0, c.x, c.y, c.vx, c.vy)

    def _apply(self, i: int, ax: int, ay: int) -> None:
        res = self.race.move(i, ax, ay)
        c = self.race.car(i)
        self.db.log(self.match_id, i, c.steps, c.x, c.y, c.vx, c.vy)
        if res == CRASH: self.message = f"{self.players[i].name}: CRASH! (+1 penalty)"
        if res == FINISH:
            self.message = f"{self.players[i].name} finished in {c.steps} steps"
            self.db.add_result(self.track_id, self.players[i].name, c.steps, time.time() - self.t0)
        if self.net and self.players[i].kind == "human":
            self.net.send({"ax": ax, "ay": ay})

    def handle(self, ev) -> bool:
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_p: self.show_plan = not self.show_plan
        if ev.type == pygame.KEYDOWN and ev.key == pygame.K_ESCAPE: return False
        if self.race.finished: return True
        i = self.race.turn; p = self.players[i]
        if p.kind == "human" and ev.type == pygame.MOUSEBUTTONDOWN:
            c = self.race.car(i)
            gx, gy = ev.pos[0] // CELL, ev.pos[1] // CELL
            ax, ay = gx - (c.x + c.vx), gy - (c.y + c.vy)
            if abs(ax) <= 1 and abs(ay) <= 1 and self.race.options(i)[(ay + 1) * 3 + ax + 1]:
                self._apply(i, ax, ay)
        return True

    def update(self) -> None:
        if self.race.finished:
            if not self.saved: self.db.commit(); self.saved = True
            return
        i = self.race.turn; p = self.players[i]
        if p.kind == "ai" and time.time() - self.last_ai > self.ai_delay:
            ax, ay, _ = self.race.ai_move(i, p.strategy)
            self._apply(i, ax, ay); self.last_ai = time.time()
        elif p.kind == "remote" and self.net:
            msg = self.net.poll()
            if msg: self.race.move(i, msg["ax"], msg["ay"])

    def draw(self) -> None:
        s = self.screen; s.fill((20, 22, 28))
        for y in range(self.tdata.height):
            for x in range(self.tdata.width):
                col = COLORS[self.track.cell(x, y)]
                if self.track.cell(x, y) == 3 and (x + y) % 2: col = (20, 20, 20)
                pygame.draw.rect(s, col, (x * CELL, y * CELL, CELL - 1, CELL - 1))
        for i, hist in enumerate(self.race.history):
            pts = [(x * CELL + CELL // 2, y * CELL + CELL // 2) for x, y in hist]
            if len(pts) > 1: pygame.draw.lines(s, CAR_COLORS[i], False, pts, 2)
            for pt in pts: pygame.draw.circle(s, CAR_COLORS[i], pt, 3)
        if not self.race.finished:
            i = self.race.turn; c = self.race.car(i)
            cx, cy = c.x * CELL + CELL // 2, c.y * CELL + CELL // 2
            px, py = c.x + c.vx, c.y + c.vy
            pygame.draw.line(s, (255, 200, 0), (cx, cy), (px * CELL + CELL // 2, py * CELL + CELL // 2), 2)  # inertia
            if self.players[i].kind == "human":
                for k, v in enumerate(self.race.options(i)):
                    if not v: continue
                    ox, oy = px + k % 3 - 1, py + k // 3 - 1
                    pygame.draw.circle(s, (0, 200, 0) if v == 1 else (230, 0, 0),
                                       (ox * CELL + CELL // 2, oy * CELL + CELL // 2), 6, 2)
                if self.show_plan:
                    plan = self.race.ai_plan(i, 1)
                    if len(plan) > 1:
                        pygame.draw.lines(s, (160, 90, 255), False,
                                          [(x * CELL + CELL // 2, y * CELL + CELL // 2) for x, y in plan], 1)
        for i, c in enumerate(self.race.cars()):
            pygame.draw.circle(s, CAR_COLORS[i], (c.x * CELL + CELL // 2, c.y * CELL + CELL // 2), 8)
        y0 = self.tdata.height * CELL + 6
        for i, (p, c) in enumerate(zip(self.players, self.race.cars())):
            txt = (f"{p.name} [{VEHICLES[p.vehicle]}{'/' + STRATEGIES[p.strategy] if p.kind == 'ai' else ''}] "
                   f"v=({c.vx},{c.vy}) steps={c.steps} crashes={c.crashes} {'FIN' if c.finished else ''}")
            s.blit(self.font.render(txt, True, CAR_COLORS[i]), (8, y0 + 18 * i))
        s.blit(self.font.render(self.message + "   [P] plan  [Esc] menu", True, (230, 230, 230)),
               (8, y0 + 18 * len(self.players)))


class EditorScreen:
    """LMB paint, RMB erase. Keys: 1 road, 2 start, 3 finish, 0 wall, S save to DB + file."""
    BRUSH = {pygame.K_0: "#", pygame.K_1: ".", pygame.K_2: "S", pygame.K_3: "F"}

    def __init__(self, screen, db: Database, tdata: TrackData):
        self.screen, self.db = screen, db
        self.name = tdata.name + "_edit"
        self.w, self.h = tdata.width, tdata.height
        self.grid = [list(r.ljust(self.w, "#")) for r in tdata.map_data.split("\n")]
        self.brush = "."; self.font = pygame.font.SysFont("consolas", 16); self.msg = ""

    def handle(self, ev) -> bool:
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE: return False
            if ev.key in self.BRUSH: self.brush = self.BRUSH[ev.key]
            if ev.key == pygame.K_s:
                td = TrackData(self.name, self.w, self.h, "\n".join("".join(r) for r in self.grid))
                try:
                    Track(td); self.db.save_track(td); td.to_file(f"../tracks/{self.name}.txt")
                    self.msg = f"Saved '{self.name}'"
                except Exception as e: self.msg = f"Error: {e}"
        buttons = pygame.mouse.get_pressed()
        if any(buttons):
            x, y = pygame.mouse.get_pos(); gx, gy = x // CELL, y // CELL
            if 0 < gx < self.w - 1 and 0 < gy < self.h - 1:
                self.grid[gy][gx] = "#" if buttons[2] else self.brush
        return True

    def update(self) -> None: pass

    def draw(self) -> None:
        s = self.screen; s.fill((20, 22, 28))
        m = {"#": 0, ".": 1, "S": 2, "F": 3}
        for y, row in enumerate(self.grid):
            for x, ch in enumerate(row):
                pygame.draw.rect(s, COLORS[m.get(ch, 0)], (x * CELL, y * CELL, CELL - 1, CELL - 1))
        s.blit(self.font.render(f"EDITOR brush='{self.brush}'  0/1/2/3 select, S save, Esc back   {self.msg}",
                                True, (230, 230, 230)), (8, self.h * CELL + 6))
