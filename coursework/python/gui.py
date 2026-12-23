"""Pygame front-end: race view, track editor, and leaderboard screen."""
from __future__ import annotations

import os
import time

import pygame

from backend import (
    CRASH,
    FINISH,
    ILLEGAL,
    OPT_CRASH,
    OPT_FINISH,
    OPT_SAFE,
    STRATEGIES,
    TRACK_DIR,
    VEHICLES,
    Race,
    Track,
    TrackData,
)
from database import Database
from network import NetPeer

CELL = 22
COLORS = {0: (40, 44, 52), 1: (225, 225, 215), 2: (120, 200, 255), 3: (255, 255, 255)}
CAR_COLORS = [(230, 60, 60), (60, 120, 230), (40, 170, 90), (220, 160, 30)]


class Player:
    """Controller of one car: human (mouse), ai (strategy), or remote (network)."""

    def __init__(self, name: str, kind: str, vehicle: int = 0, strategy: int = 0):
        self.name = name
        self.kind = kind
        self.vehicle = vehicle
        self.strategy = strategy


class RaceScreen:
    def __init__(
        self,
        screen: pygame.Surface,
        db: Database,
        tdata: TrackData,
        players: list[Player],
        mode: str,
        net: NetPeer | None = None,
        ai_delay: float = 0.25,
    ):
        self.screen = screen
        self.db = db
        self.players = players
        self.mode = mode
        self.net = net
        self.tdata = tdata
        self.ai_delay = ai_delay
        self.font = pygame.font.SysFont("consolas", 16)
        self.show_plan = True
        self.plan_strategy = 1  # Cautious by default
        self.track = Track(tdata)
        self.track_id = db.save_track(tdata)
        self.race: Race | None = None
        self._init_race()

    def _init_race(self) -> None:
        if self.race is not None:
            self.race.close()
        self.race = Race(self.track, [p.vehicle for p in self.players])
        self.match_id = self.db.new_match(self.track_id, self.mode)
        self.t0 = time.time()
        self.last_ai = 0.0
        self.message = ""
        self.saved = False
        self.logged_steps = [0 for _ in self.players]
        self._plan_key: tuple | None = None
        self._plan_cache: list[tuple[int, int]] = []
        for i, c in enumerate(self.race.cars()):
            self.db.log(self.match_id, i, 0, c.x, c.y, c.vx, c.vy)
        self.db.commit()

    def _invalidate_plan(self) -> None:
        self._plan_key = None
        self._plan_cache = []

    def _get_plan(self, car_idx: int) -> list[tuple[int, int]]:
        assert self.race is not None
        cars = self.race.cars()
        key = (car_idx, self.plan_strategy, tuple((c.x, c.y, c.vx, c.vy, c.finished) for c in cars))
        if key != self._plan_key:
            self._plan_key = key
            self._plan_cache = self.race.ai_plan(car_idx, self.plan_strategy)
        return self._plan_cache

    def _apply(self, i: int, ax: int, ay: int, from_remote: bool = False) -> bool:
        assert self.race is not None
        res = self.race.move(i, ax, ay)
        if res == ILLEGAL:
            self.message = f"{self.players[i].name}: illegal move ({ax},{ay})"
            return False

        self._invalidate_plan()
        cars = self.race.cars()
        skipped_names: list[str] = []

        for k, c in enumerate(cars):
            prev = self.logged_steps[k]
            if c.steps > prev:
                for step_num in range(prev + 1, c.steps + 1):
                    # Penalty steps stay stopped at the same cell with zero velocity.
                    vx, vy = (c.vx, c.vy) if step_num == c.steps else (0, 0)
                    self.db.log(self.match_id, k, step_num, c.x, c.y, vx, vy)
                self.logged_steps[k] = c.steps
                if k != i:
                    skipped_names.append(self.players[k].name)

        c = cars[i]
        parts: list[str] = []
        if res == CRASH:
            parts.append(f"{self.players[i].name}: CRASH! (+1 penalty turn)")
        elif res == FINISH:
            parts.append(f"{self.players[i].name} finished in {c.steps} steps")
            self.db.add_result(self.track_id, self.players[i].name, c.steps, time.time() - self.t0)
        if skipped_names:
            parts.append(f"{', '.join(skipped_names)} skipped a turn")
        self.message = " | ".join(parts)

        self.db.commit()

        if self.net and not from_remote and self.players[i].kind == "human":
            if not self.net.send({"ax": ax, "ay": ay}):
                self.message = self.net.error or "Network send failed"
        return True

    def handle(self, ev: pygame.event.Event) -> bool:
        assert self.race is not None
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                return False
            if ev.key == pygame.K_p:
                self.show_plan = not self.show_plan
            elif ev.key == pygame.K_s:
                self.plan_strategy = 1 - self.plan_strategy
                self._invalidate_plan()
            elif ev.key == pygame.K_r and self.net is None:
                self._init_race()
                return True

        if self.race.finished:
            return True

        i = self.race.turn
        p = self.players[i]
        if p.kind == "human" and ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
            gx, gy = ev.pos[0] // CELL, ev.pos[1] // CELL
            if 0 <= gx < self.tdata.width and 0 <= gy < self.tdata.height:
                c = self.race.car(i)
                ax, ay = gx - (c.x + c.vx), gy - (c.y + c.vy)
                if abs(ax) <= 1 and abs(ay) <= 1:
                    opt = self.race.options(i)[(ay + 1) * 3 + ax + 1]
                    if opt != 0:
                        self._apply(i, ax, ay)
        return True

    def update(self) -> None:
        assert self.race is not None
        if self.race.finished:
            if not self.saved:
                self.db.commit()
                self.saved = True
                ranked = sorted(
                    zip(self.players, self.race.cars()),
                    key=lambda pc: (pc[1].steps, pc[1].crashes),
                )
                winner, wc = ranked[0]
                self.message = f"Winner: {winner.name} ({wc.steps} steps, {wc.crashes} crashes)"
            return

        i = self.race.turn
        p = self.players[i]
        if p.kind == "ai" and time.time() - self.last_ai >= self.ai_delay:
            ax, ay, exp = self.race.ai_move(i, p.strategy)
            ok = self._apply(i, ax, ay)
            if not ok and exp < 0:
                self.message = f"{p.name}: AI could not find a legal move"
            self.last_ai = time.time()
        elif p.kind == "remote" and self.net:
            msg = self.net.poll()
            if msg is not None:
                ax, ay = msg.get("ax"), msg.get("ay")
                if type(ax) is int and type(ay) is int and abs(ax) <= 1 and abs(ay) <= 1:
                    self._apply(i, ax, ay, from_remote=True)
                else:
                    self.message = f"Ignored invalid remote move: {msg}"
            elif not self.net.connected and self.net.error:
                self.message = self.net.error

    def draw(self) -> None:
        assert self.race is not None
        s = self.screen
        s.fill((20, 22, 28))

        for y in range(self.tdata.height):
            for x in range(self.tdata.width):
                cell = self.track.cell(x, y)
                col = COLORS.get(cell, COLORS[0])
                if cell == 3 and (x + y) % 2:
                    col = (20, 20, 20)
                pygame.draw.rect(s, col, (x * CELL, y * CELL, CELL - 1, CELL - 1))

        for i, hist in enumerate(self.race.history):
            color = CAR_COLORS[i % len(CAR_COLORS)]
            pts = [(x * CELL + CELL // 2, y * CELL + CELL // 2) for x, y in hist]
            if len(pts) > 1:
                pygame.draw.lines(s, color, False, pts, 2)
            for pt in pts:
                pygame.draw.circle(s, color, pt, 3)

        if not self.race.finished:
            i = self.race.turn
            c = self.race.car(i)
            cx, cy = c.x * CELL + CELL // 2, c.y * CELL + CELL // 2
            px, py = c.x + c.vx, c.y + c.vy
            pygame.draw.line(s, (255, 200, 0), (cx, cy), (px * CELL + CELL // 2, py * CELL + CELL // 2), 2)

            if self.show_plan:
                plan = self._get_plan(i)
                if len(plan) > 1:
                    pygame.draw.lines(
                        s,
                        (160, 90, 255),
                        False,
                        [(x * CELL + CELL // 2, y * CELL + CELL // 2) for x, y in plan],
                        1,
                    )

            if self.players[i].kind == "human":
                mx, my = pygame.mouse.get_pos()
                hgx, hgy = mx // CELL, my // CELL
                for k, v in enumerate(self.race.options(i)):
                    if not v:
                        continue
                    ox, oy = px + (k % 3) - 1, py + (k // 3) - 1
                    center = (ox * CELL + CELL // 2, oy * CELL + CELL // 2)
                    if v == OPT_FINISH:
                        col = (255, 215, 0)
                    elif v == OPT_SAFE:
                        col = (0, 200, 0)
                    elif v == OPT_CRASH:
                        col = (230, 50, 50)
                    else:
                        continue
                    radius = 8 if (ox == hgx and oy == hgy) else 6
                    width = 3 if (ox == hgx and oy == hgy) else 2
                    pygame.draw.circle(s, col, center, radius, width)

        for i, c in enumerate(self.race.cars()):
            color = CAR_COLORS[i % len(CAR_COLORS)]
            pygame.draw.circle(s, color, (c.x * CELL + CELL // 2, c.y * CELL + CELL // 2), 8)
            if not self.race.finished and i == self.race.turn:
                pygame.draw.circle(s, (255, 255, 255), (c.x * CELL + CELL // 2, c.y * CELL + CELL // 2), 9, 1)

        y0 = self.tdata.height * CELL + 6
        for i, (p, c) in enumerate(zip(self.players, self.race.cars())):
            marker = ">" if (not self.race.finished and i == self.race.turn) else " "
            role = f"{VEHICLES.get(p.vehicle, '?')}"
            if p.kind == "ai":
                role += f"/{STRATEGIES.get(p.strategy, '?')}"
            status = "FIN" if c.finished else ("SKIP" if c.skip_turns > 0 else "")
            txt = f"{marker} {p.name} [{role}] v=({c.vx},{c.vy}) steps={c.steps} crashes={c.crashes} {status}"
            s.blit(self.font.render(txt, True, CAR_COLORS[i % len(CAR_COLORS)]), (8, y0 + 18 * i))

        controls = f"[P] plan({STRATEGIES[self.plan_strategy]}) [S] strat"
        if self.net is None:
            controls += " [R] restart"
        controls += " [Esc] menu"
        bottom = f"{self.message}   {controls}" if self.message else controls
        s.blit(self.font.render(bottom, True, (230, 230, 230)), (8, y0 + 18 * len(self.players) + 4))

    def close(self) -> None:
        self.db.commit()
        if self.race is not None:
            self.race.close()
            self.race = None
        if self.track is not None:
            self.track.close()
            self.track = None  # type: ignore[assignment]
        if self.net is not None:
            self.net.close()
            self.net = None


class EditorScreen:
    """LMB paint, RMB erase. Keys: 0 wall, 1 road, 2 start, 3 finish, S save, Esc back."""

    BRUSH = {pygame.K_0: "#", pygame.K_1: ".", pygame.K_2: "S", pygame.K_3: "F"}

    def __init__(self, screen: pygame.Surface, db: Database, tdata: TrackData):
        self.screen = screen
        self.db = db
        base_name = tdata.name[:-5] if tdata.name.endswith("_edit") else tdata.name
        self.name = f"{base_name}_edit"
        self.w = tdata.width
        self.h = tdata.height
        raw_rows = tdata.map_data.split("\n")
        self.grid = [
            list((raw_rows[y] if y < len(raw_rows) else "").ljust(self.w, "#")[: self.w])
            for y in range(self.h)
        ]
        self.brush = "."
        self.font = pygame.font.SysFont("consolas", 16)
        self.msg = ""

    def _paint_at(self, pos: tuple[int, int], erase: bool) -> None:
        gx, gy = pos[0] // CELL, pos[1] // CELL
        if 0 < gx < self.w - 1 and 0 < gy < self.h - 1:
            self.grid[gy][gx] = "#" if erase else self.brush

    def handle(self, ev: pygame.event.Event) -> bool:
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                return False
            if ev.key in self.BRUSH:
                self.brush = self.BRUSH[ev.key]
            elif ev.key == pygame.K_s:
                map_data = "\n".join("".join(r) for r in self.grid)
                td = TrackData(self.name, self.w, self.h, map_data)
                try:
                    tmp = Track(td)
                    tmp.close()
                    self.db.save_track(td)
                    td.to_file(os.path.join(TRACK_DIR, f"{self.name}.txt"))
                    self.msg = f"Saved '{self.name}'"
                except Exception as exc:
                    self.msg = f"Error: {exc}"
        elif ev.type == pygame.MOUSEBUTTONDOWN:
            if ev.button == 1:
                self._paint_at(ev.pos, erase=False)
            elif ev.button == 3:
                self._paint_at(ev.pos, erase=True)
        elif ev.type == pygame.MOUSEMOTION:
            buttons = ev.buttons
            if buttons[0]:
                self._paint_at(ev.pos, erase=False)
            elif buttons[2]:
                self._paint_at(ev.pos, erase=True)
        return True

    def update(self) -> None:
        pass

    def draw(self) -> None:
        s = self.screen
        s.fill((20, 22, 28))
        mapping = {"#": 0, ".": 1, "S": 2, "F": 3}
        for y, row in enumerate(self.grid):
            for x, ch in enumerate(row):
                cell = mapping.get(ch, 0)
                col = COLORS[cell]
                if cell == 3 and (x + y) % 2:
                    col = (20, 20, 20)
                pygame.draw.rect(s, col, (x * CELL, y * CELL, CELL - 1, CELL - 1))
        status = f"EDITOR '{self.name}' brush='{self.brush}'  0=# 1=. 2=S 3=F  S=save  Esc=back"
        s.blit(self.font.render(status, True, (230, 230, 230)), (8, self.h * CELL + 8))
        if self.msg:
            col = (255, 110, 110) if self.msg.startswith("Error:") else (120, 235, 120)
            s.blit(self.font.render(self.msg, True, col), (8, self.h * CELL + 28))

    def close(self) -> None:
        pass


class LeaderboardScreen:
    """Shows top SQLite leaderboard results for each track."""

    def __init__(self, screen: pygame.Surface, db: Database, tracks: list[TrackData], track_index: int = 0):
        self.screen = screen
        self.db = db
        self.tracks = tracks
        self.ti = track_index % len(tracks) if tracks else 0
        self.title_font = pygame.font.SysFont("consolas", 22)
        self.font = pygame.font.SysFont("consolas", 18)

    def handle(self, ev: pygame.event.Event) -> bool:
        if ev.type == pygame.KEYDOWN:
            if ev.key == pygame.K_ESCAPE:
                return False
            if ev.key == pygame.K_t and self.tracks:
                self.ti = (self.ti + 1) % len(self.tracks)
        return True

    def update(self) -> None:
        pass

    def draw(self) -> None:
        s = self.screen
        s.fill((20, 22, 28))
        if not self.tracks:
            s.blit(self.title_font.render("No tracks loaded", True, (255, 120, 120)), (40, 40))
            return
        td = self.tracks[self.ti]
        s.blit(self.title_font.render(f"LEADERBOARD — {td.name}", True, (255, 200, 0)), (40, 32))
        s.blit(self.font.render(f"{'#':>2}  {'Player':<18} {'Steps':>6}  {'Time (s)':>9}", True, (170, 180, 200)), (40, 76))
        try:
            tid = self.db.track_id(td.name)
            rows = self.db.top(tid, limit=10)
        except KeyError:
            rows = []
        if not rows:
            s.blit(self.font.render("No results recorded yet.", True, (180, 180, 180)), (40, 112))
        else:
            for rank, (name, steps, secs) in enumerate(rows, start=1):
                line = f"{rank:>2}  {name:<18} {steps:>6}  {secs:>9.2f}"
                col = (255, 215, 0) if rank == 1 else (230, 230, 230)
                s.blit(self.font.render(line, True, col), (40, 76 + 28 * rank))
        s.blit(self.font.render("[T] Next track   [Esc] Menu", True, (180, 190, 210)), (40, s.get_height() - 40))

    def close(self) -> None:
        pass
