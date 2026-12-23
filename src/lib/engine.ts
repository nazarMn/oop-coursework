// TypeScript port of the C++ engine (Vehicle / Track / PhysicsEngine / RaceState / AIPlanner).
export type Vec = { x: number; y: number };
export const enum CellT { Wall = 0, Road = 1, Start = 2, Finish = 3 }
export const Outcome = { Ok: 0, Crash: 1, Finish: 2, Illegal: 3 } as const;

export abstract class Vehicle {
  abstract name: string;
  abstract maxSpeed: number;
  grip = 1;
  skidThreshold = 99;
  canApply(v: Vec, a: Vec): boolean {
    if (Math.abs(a.x) > 1 || Math.abs(a.y) > 1) return false;
    if (Math.max(Math.abs(v.x + a.x), Math.abs(v.y + a.y)) > this.maxSpeed) return false;
    if (this.grip < 1 && Math.max(Math.abs(v.x), Math.abs(v.y)) >= this.skidThreshold && a.x && a.y) return false;
    return true;
  }
  static create(t: number): Vehicle {
    return t === 1 ? new SportCar() : t === 2 ? new HeavyTruck() : new StandardCar();
  }
}
export class StandardCar extends Vehicle { name = "Standard"; maxSpeed = 6; }
export class SportCar extends Vehicle { name = "Sport"; maxSpeed = 8; grip = 0.7; skidThreshold = 5; }
export class HeavyTruck extends Vehicle { name = "Truck"; maxSpeed = 4; }

export class Track {
  cells: CellT[];
  starts: Vec[] = [];
  dist: number[];
  clear: number[];
  constructor(public w: number, public h: number, map: string) {
    const flat = map.replace(/[\r\n]/g, "");
    this.cells = new Array(w * h).fill(CellT.Wall);
    for (let i = 0; i < w * h && i < flat.length; i++) {
      const c = flat[i];
      this.cells[i] = c === "." ? CellT.Road : c === "S" ? CellT.Start : c === "F" ? CellT.Finish : CellT.Wall;
      if (c === "S") this.starts.push({ x: i % w, y: Math.floor(i / w) });
    }
    this.dist = this.bfs((i) => this.cells[i] === CellT.Finish, (i) => this.cells[i] !== CellT.Wall);
    this.clear = this.bfs((i) => this.cells[i] === CellT.Wall, () => true).map((d) => (d < 0 ? 99 : d));
  }
  private bfs(src: (i: number) => boolean, pass: (i: number) => boolean) {
    const f = new Array(this.w * this.h).fill(-1);
    const q: number[] = [];
    for (let i = 0; i < f.length; i++) if (src(i)) { f[i] = 0; q.push(i); }
    for (let h = 0; h < q.length; h++) {
      const x = q[h] % this.w, y = Math.floor(q[h] / this.w);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) {
        const nx = x + dx, ny = y + dy;
        if (!this.inside(nx, ny)) continue;
        const j = ny * this.w + nx;
        if (f[j] !== -1 || !pass(j)) continue;
        f[j] = f[q[h]] + 1; q.push(j);
      }
    }
    return f;
  }
  inside(x: number, y: number) { return x >= 0 && y >= 0 && x < this.w && y < this.h; }
  at(x: number, y: number) { return this.inside(x, y) ? this.cells[y * this.w + x] : CellT.Wall; }
  passable(x: number, y: number) { return this.at(x, y) !== CellT.Wall; }
  isFinish(x: number, y: number) { return this.at(x, y) === CellT.Finish; }
  distAt(x: number, y: number) { return this.inside(x, y) ? this.dist[y * this.w + x] : -1; }
  clearance(x: number, y: number) { return this.inside(x, y) ? this.clear[y * this.w + x] : 0; }
}

export function supercover(p0: Vec, p1: Vec): Vec[] {
  const dx = p1.x - p0.x, dy = p1.y - p0.y, nx = Math.abs(dx), ny = Math.abs(dy);
  const sx = dx > 0 ? 1 : -1, sy = dy > 0 ? 1 : -1;
  const p = { ...p0 }; const out = [{ ...p }];
  for (let ix = 0, iy = 0; ix < nx || iy < ny;) {
    const l = (1 + 2 * ix) * ny, r = (1 + 2 * iy) * nx;
    if (l === r) { p.x += sx; p.y += sy; ix++; iy++; }
    else if (l < r) { p.x += sx; ix++; } else { p.y += sy; iy++; }
    out.push({ ...p });
  }
  return out;
}

export function trace(t: Track, from: Vec, to: Vec) {
  const cells = supercover(from, to);
  let last = from;
  for (let i = 1; i < cells.length; i++) {
    const c = cells[i];
    if (!t.passable(c.x, c.y)) return { outcome: Outcome.Crash, last, cells };
    last = c;
    if (t.isFinish(c.x, c.y)) return { outcome: Outcome.Finish, last, cells };
  }
  return { outcome: Outcome.Ok, last, cells };
}

export type Car = {
  pos: Vec; vel: Vec; steps: number; crashes: number; finished: boolean;
  vehicle: Vehicle; history: Vec[]; telemetry: { step: number; x: number; y: number; vx: number; vy: number }[];
};

export class RaceState {
  cars: Car[];
  turn = 0;
  constructor(public track: Track, types: number[]) {
    if (!track.starts.length) throw new Error("Траса не має клітинок старту (S)");
    this.cars = types.map((t, i) => {
      const pos = { ...track.starts[i % track.starts.length] };
      return { pos, vel: { x: 0, y: 0 }, steps: 0, crashes: 0, finished: false, vehicle: Vehicle.create(t),
        history: [pos], telemetry: [{ step: 0, x: pos.x, y: pos.y, vx: 0, vy: 0 }] };
    });
  }
  occupied(p: Vec, except: number) {
    return this.cars.some((c, i) => i !== except && !c.finished && c.pos.x === p.x && c.pos.y === p.y);
  }
  options(i: number): number[] {
    const c = this.cars[i]; const m = new Array(9).fill(0);
    for (let ay = -1; ay <= 1; ay++) for (let ax = -1; ax <= 1; ax++) {
      if (!c.vehicle.canApply(c.vel, { x: ax, y: ay })) continue;
      const nv = { x: c.vel.x + ax, y: c.vel.y + ay };
      const tr = trace(this.track, c.pos, { x: c.pos.x + nv.x, y: c.pos.y + nv.y });
      m[(ay + 1) * 3 + ax + 1] = tr.outcome === Outcome.Crash ? 2 : 1;
    }
    return m;
  }
  apply(i: number, a: Vec): number {
    const c = this.cars[i];
    if (c.finished || !c.vehicle.canApply(c.vel, a)) return Outcome.Illegal;
    const nv = { x: c.vel.x + a.x, y: c.vel.y + a.y };
    const target = { x: c.pos.x + nv.x, y: c.pos.y + nv.y };
    const tr = trace(this.track, c.pos, target);
    c.steps++;
    let res: number = tr.outcome;
    if (tr.outcome === Outcome.Crash || (tr.outcome === Outcome.Ok && this.occupied(target, i))) {
      if (tr.outcome === Outcome.Crash) c.pos = tr.last;
      c.vel = { x: 0, y: 0 }; c.crashes++; c.steps++; res = Outcome.Crash;
    } else {
      c.pos = tr.outcome === Outcome.Finish ? tr.last : target; c.vel = nv;
      if (tr.outcome === Outcome.Finish) c.finished = true;
    }
    c.history = [...c.history, { ...c.pos }];
    c.telemetry.push({ step: c.steps, x: c.pos.x, y: c.pos.y, vx: c.vel.x, vy: c.vel.y });
    this.advance();
    return res;
  }
  allFinished() { return this.cars.every((c) => c.finished); }
  private advance() {
    if (this.allFinished()) return;
    do { this.turn = (this.turn + 1) % this.cars.length; } while (this.cars[this.turn].finished);
  }
}

// ---------- AI ----------
export type Strategy = { name: string; weight: number; risk: (t: Track, x: number, y: number, vx: number, vy: number) => number };
export const STRATEGIES: Strategy[] = [
  { name: "Агресивний", weight: 1.4, risk: () => 0 },
  { name: "Обережний", weight: 1.0, risk: (t, x, y, vx, vy) => {
      const e = Math.max(Math.abs(vx), Math.abs(vy)) - t.clearance(x, y);
      return e > 0 ? 0.6 * e * e : 0; } },
];

class Heap<T> {
  a: { k: number; v: T }[] = [];
  get size() { return this.a.length; }
  push(k: number, v: T) {
    const a = this.a; a.push({ k, v }); let i = a.length - 1;
    while (i > 0) { const p = (i - 1) >> 1; if (a[p].k <= a[i].k) break; [a[p], a[i]] = [a[i], a[p]]; i = p; }
  }
  pop(): T {
    const a = this.a; const top = a[0]; const last = a.pop()!;
    if (a.length) { a[0] = last; let i = 0;
      for (;;) { const l = 2 * i + 1, r = l + 1; let m = i;
        if (l < a.length && a[l].k < a[m].k) m = l; if (r < a.length && a[r].k < a[m].k) m = r;
        if (m === i) break; [a[m], a[i]] = [a[i], a[m]]; i = m; } }
    return top.v;
  }
}

type S = { x: number; y: number; vx: number; vy: number; g: number };
const key = (x: number, y: number, vx: number, vy: number) => ((x * 128 + y) * 64 + vx + 32) * 64 + vy + 32;

export function plan(race: RaceState, ci: number, strat: Strategy, maxExp = 200000) {
  const t = race.track, car = race.cars[ci], veh = car.vehicle;
  const h = (x: number, y: number) => { const d = t.distAt(x, y); return d < 0 ? 1e9 : Math.ceil(d / veh.maxSpeed); };
  const start: S = { x: car.pos.x, y: car.pos.y, vx: car.vel.x, vy: car.vel.y, g: 0 };
  const g = new Map<number, number>(), parent = new Map<number, S>();
  const open = new Heap<S>();
  g.set(key(start.x, start.y, start.vx, start.vy), 0);
  open.push(strat.weight * h(start.x, start.y), start);
  let exp = 0; let goal: S | null = null;
  while (open.size && exp < maxExp) {
    const n = open.pop();
    if (n.g > (g.get(key(n.x, n.y, n.vx, n.vy)) ?? Infinity) + 1e-9) continue;
    exp++;
    if (t.isFinish(n.x, n.y)) { goal = n; break; }
    for (let ay = -1; ay <= 1; ay++) for (let ax = -1; ax <= 1; ax++) {
      if (!veh.canApply({ x: n.vx, y: n.vy }, { x: ax, y: ay })) continue;
      const vx = n.vx + ax, vy = n.vy + ay;
      if (!vx && !vy && !n.vx && !n.vy) continue;
      const tr = trace(t, { x: n.x, y: n.y }, { x: n.x + vx, y: n.y + vy });
      if (tr.outcome === Outcome.Crash) continue;
      const np = tr.outcome === Outcome.Finish ? tr.last : { x: n.x + vx, y: n.y + vy };
      if (n.g === 0 && race.occupied(np, ci)) continue;
      const ng = n.g + 1 + strat.risk(t, np.x, np.y, vx, vy);
      const k = key(np.x, np.y, vx, vy);
      if ((g.get(k) ?? Infinity) <= ng) continue;
      g.set(k, ng);
      const s: S = { x: np.x, y: np.y, vx, vy, g: ng };
      parent.set(k, n);
      open.push(ng + strat.weight * h(np.x, np.y), s);
    }
  }
  const path: S[] = [];
  if (goal) { let s: S | undefined = goal; while (s) { path.push(s); s = parent.get(key(s.x, s.y, s.vx, s.vy)); } path.reverse(); }
  return { path, expanded: exp };
}

export function aiMove(race: RaceState, ci: number, strat: Strategy): { a: Vec; expanded: number } {
  const c = race.cars[ci];
  const { path, expanded } = plan(race, ci, strat);
  if (path.length >= 2) return { a: { x: path[1].vx - c.vel.x, y: path[1].vy - c.vel.y }, expanded };
  let best = Infinity; let a: Vec = { x: -Math.sign(c.vel.x), y: -Math.sign(c.vel.y) };
  for (let ay = -1; ay <= 1; ay++) for (let ax = -1; ax <= 1; ax++) {
    if (!c.vehicle.canApply(c.vel, { x: ax, y: ay })) continue;
    const tr = trace(race.track, c.pos, { x: c.pos.x + c.vel.x + ax, y: c.pos.y + c.vel.y + ay });
    if (tr.outcome === Outcome.Crash) continue;
    const d = race.track.distAt(tr.last.x, tr.last.y);
    if (d < best) { best = d; a = { x: ax, y: ay }; }
  }
  return { a, expanded };
}
