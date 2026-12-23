"use client";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { RaceState, Track, aiMove, plan, STRATEGIES, Outcome, CellT } from "@/lib/engine";

type TrackRow = { id: number; trackName: string; gridWidth: number; gridHeight: number; mapData: string };
type LbRow = { id: number; playerName: string; totalSteps: number; completionTime: number; mode: string };
type Mode = "PvAI" | "PvP" | "AIvAI";
type PlayerCfg = { name: string; kind: "human" | "ai"; vehicle: number; strategy: number };

const CAR_COLORS = ["#ef4444", "#3b82f6", "#22c55e", "#f59e0b"];
const VEHICLES = ["Стандарт (vmax 6)", "Спорт (vmax 8, занос)", "Вантажівка (vmax 4)"];
const CELL_COLORS: Record<number, string> = { 0: "#1f2937", 1: "#f1f5f9", 2: "#bae6fd", 3: "#ffffff" };

function playersFor(mode: Mode, v: number[], s: number[]): PlayerCfg[] {
  if (mode === "PvAI") return [{ name: "Ви", kind: "human", vehicle: v[0], strategy: 0 }, { name: `ШІ-${STRATEGIES[s[1]].name}`, kind: "ai", vehicle: v[1], strategy: s[1] }];
  if (mode === "PvP") return [{ name: "Гравець 1", kind: "human", vehicle: v[0], strategy: 0 }, { name: "Гравець 2", kind: "human", vehicle: v[1], strategy: 0 }];
  return [{ name: `ШІ-${STRATEGIES[s[0]].name}`, kind: "ai", vehicle: v[0], strategy: s[0] }, { name: `ШІ-${STRATEGIES[s[1]].name}`, kind: "ai", vehicle: v[1], strategy: s[1] }];
}

export default function Game() {
  const [tracks, setTracks] = useState<TrackRow[]>([]);
  const [trackId, setTrackId] = useState<number | null>(null);
  const [mode, setMode] = useState<Mode>("PvAI");
  const [vehicles, setVehicles] = useState([0, 0]);
  const [strats, setStrats] = useState([0, 1]);
  const [playerName, setPlayerName] = useState("Гравець");
  const [showPlan, setShowPlan] = useState(true);
  const [aiDelay, setAiDelay] = useState(350);
  const [, setTick] = useState(0);
  const [log, setLog] = useState<string[]>([]);
  const [lb, setLb] = useState<LbRow[]>([]);
  const [editing, setEditing] = useState(false);
  const [editGrid, setEditGrid] = useState<string[][]>([]);
  const [brush, setBrush] = useState(".");
  const [editName, setEditName] = useState("my_track");
  const [msg, setMsg] = useState("");

  const raceRef = useRef<RaceState | null>(null);
  const playersRef = useRef<PlayerCfg[]>([]);
  const startRef = useRef(0);
  const savedRef = useRef<Set<number>>(new Set());
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const painting = useRef(false);

  const track = useMemo(() => tracks.find((t) => t.id === trackId) ?? null, [tracks, trackId]);
  const cell = track ? Math.max(12, Math.min(26, Math.floor(880 / track.gridWidth))) : 20;
  const rerender = () => setTick((t) => t + 1);

  const loadTracks = useCallback(async (select?: number) => {
    const r: TrackRow[] = await fetch("/api/tracks").then((r) => r.json());
    setTracks(r);
    setTrackId((cur) => select ?? cur ?? r[0]?.id ?? null);
  }, []);
  const loadLb = useCallback(async (id: number) => {
    setLb(await fetch(`/api/leaderboard?trackId=${id}`).then((r) => r.json()));
  }, []);

  useEffect(() => { loadTracks(); }, [loadTracks]);

  const newRace = useCallback(() => {
    if (!track) return;
    try {
      const t = new Track(track.gridWidth, track.gridHeight, track.mapData);
      const ps = playersFor(mode, vehicles, strats);
      playersRef.current = ps;
      raceRef.current = new RaceState(t, ps.map((p) => p.vehicle));
      startRef.current = performance.now();
      savedRef.current = new Set();
      setLog([`Старт: ${track.trackName}, режим ${mode}`]);
      rerender();
    } catch (e) { setLog([String(e)]); raceRef.current = null; rerender(); }
  }, [track, mode, vehicles, strats]);

  useEffect(() => { if (track) { newRace(); loadLb(track.id); } }, [track, newRace, loadLb]);

  const doMove = useCallback((i: number, ax: number, ay: number) => {
    const race = raceRef.current; if (!race || !track) return;
    const p = playersRef.current[i];
    const res = race.apply(i, { x: ax, y: ay });
    const c = race.cars[i];
    if (res === Outcome.Crash) setLog((l) => [`${p.name}: АВАРІЯ! штраф +1 хід`, ...l].slice(0, 30));
    if (res === Outcome.Finish && !savedRef.current.has(i)) {
      savedRef.current.add(i);
      const secs = (performance.now() - startRef.current) / 1000;
      setLog((l) => [`🏁 ${p.name} фінішував за ${c.steps} ходів`, ...l].slice(0, 30));
      fetch("/api/leaderboard", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ trackId: track.id, playerName: p.kind === "human" ? (mode === "PvP" ? `${playerName} (${p.name})` : playerName) : p.name,
          totalSteps: c.steps, completionTime: secs, mode, telemetry: c.telemetry }) }).then(() => loadLb(track.id));
    }
    rerender();
  }, [track, mode, playerName, loadLb]);

  // AI loop
  const race = raceRef.current;
  const turn = race?.turn ?? 0;
  const totalSteps = race?.cars.reduce((a, c) => a + c.steps, 0) ?? 0;
  useEffect(() => {
    const r = raceRef.current;
    if (!r || editing || r.allFinished() || totalSteps > 600) return;
    const p = playersRef.current[r.turn];
    if (p?.kind !== "ai") return;
    const id = setTimeout(() => {
      const { a, expanded } = aiMove(r, r.turn, STRATEGIES[p.strategy]);
      if (expanded > 0 && totalSteps < 4) setLog((l) => [`${p.name}: A* розкрив ${expanded} станів`, ...l].slice(0, 30));
      doMove(r.turn, a.x, a.y);
    }, aiDelay);
    return () => clearTimeout(id);
  }, [turn, totalSteps, editing, aiDelay, doMove]);

  const planPath = useMemo(() => {
    const r = raceRef.current;
    if (!r || !showPlan || r.allFinished() || playersRef.current[r.turn]?.kind !== "human") return [];
    return plan(r, r.turn, STRATEGIES[1], 60000).path;
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [turn, totalSteps, showPlan]);

  // drawing
  useEffect(() => {
    const cv = canvasRef.current; if (!cv || !track) return;
    const ctx = cv.getContext("2d")!;
    const W = track.gridWidth, H = track.gridHeight;
    cv.width = W * cell; cv.height = H * cell;
    const ctr = (x: number) => x * cell + cell / 2;
    const cellAt = (x: number, y: number): number => {
      if (editing) { const ch = editGrid[y]?.[x]; return ch === "." ? 1 : ch === "S" ? 2 : ch === "F" ? 3 : 0; }
      return raceRef.current ? raceRef.current.track.at(x, y) : 0;
    };
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const c = cellAt(x, y);
      ctx.fillStyle = c === CellT.Finish ? ((x + y) % 2 ? "#111827" : "#fff") : CELL_COLORS[c];
      ctx.fillRect(x * cell, y * cell, cell, cell);
    }
    ctx.strokeStyle = "rgba(100,116,139,0.25)"; ctx.lineWidth = 1;
    for (let x = 0; x <= W; x++) { ctx.beginPath(); ctx.moveTo(x * cell, 0); ctx.lineTo(x * cell, H * cell); ctx.stroke(); }
    for (let y = 0; y <= H; y++) { ctx.beginPath(); ctx.moveTo(0, y * cell); ctx.lineTo(W * cell, y * cell); ctx.stroke(); }
    const r = raceRef.current;
    if (editing || !r) return;
    if (planPath.length > 1) {
      ctx.setLineDash([4, 4]); ctx.strokeStyle = "#a855f7"; ctx.lineWidth = 2; ctx.beginPath();
      planPath.forEach((s, k) => (k ? ctx.lineTo(ctr(s.x), ctr(s.y)) : ctx.moveTo(ctr(s.x), ctr(s.y)))); ctx.stroke(); ctx.setLineDash([]);
    }
    r.cars.forEach((c, i) => {
      ctx.strokeStyle = CAR_COLORS[i]; ctx.fillStyle = CAR_COLORS[i]; ctx.lineWidth = 2; ctx.beginPath();
      c.history.forEach((p, k) => (k ? ctx.lineTo(ctr(p.x), ctr(p.y)) : ctx.moveTo(ctr(p.x), ctr(p.y)))); ctx.stroke();
      c.history.forEach((p) => { ctx.beginPath(); ctx.arc(ctr(p.x), ctr(p.y), 2.5, 0, 7); ctx.fill(); });
    });
    if (!r.allFinished()) {
      const i = r.turn, c = r.cars[i];
      const px = c.pos.x + c.vel.x, py = c.pos.y + c.vel.y;
      // inertia vector
      ctx.strokeStyle = "#eab308"; ctx.lineWidth = 3; ctx.beginPath();
      ctx.moveTo(ctr(c.pos.x), ctr(c.pos.y)); ctx.lineTo(ctr(px), ctr(py)); ctx.stroke();
      const opts = r.options(i);
      opts.forEach((v, k) => {
        if (!v) return;
        const ox = px + (k % 3) - 1, oy = py + Math.floor(k / 3) - 1;
        ctx.strokeStyle = v === 1 ? "#16a34a" : "#dc2626"; ctx.lineWidth = 2;
        ctx.fillStyle = v === 1 ? "rgba(22,163,74,0.25)" : "rgba(220,38,38,0.2)";
        ctx.beginPath(); ctx.arc(ctr(ox), ctr(oy), cell * 0.32, 0, 7); ctx.fill(); ctx.stroke();
      });
    }
    r.cars.forEach((c, i) => {
      ctx.fillStyle = CAR_COLORS[i]; ctx.strokeStyle = "#000"; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.arc(ctr(c.pos.x), ctr(c.pos.y), cell * 0.4, 0, 7); ctx.fill(); ctx.stroke();
    });
  });

  const gridPos = (e: React.MouseEvent) => {
    const rect = canvasRef.current!.getBoundingClientRect();
    const sx = canvasRef.current!.width / rect.width;
    return { gx: Math.floor(((e.clientX - rect.left) * sx) / cell), gy: Math.floor(((e.clientY - rect.top) * sx) / cell) };
  };
  const paint = (e: React.MouseEvent) => {
    const { gx, gy } = gridPos(e);
    if (!track || gx <= 0 || gy <= 0 || gx >= track.gridWidth - 1 || gy >= track.gridHeight - 1) return;
    const b = e.buttons === 2 ? "#" : brush;
    setEditGrid((g) => { if (g[gy][gx] === b) return g; const n = g.map((r) => [...r]); n[gy][gx] = b; return n; });
  };
  const onClick = (e: React.MouseEvent) => {
    const r = raceRef.current;
    if (editing || !r || r.allFinished()) return;
    const i = r.turn; if (playersRef.current[i].kind !== "human") return;
    const { gx, gy } = gridPos(e); const c = r.cars[i];
    const ax = gx - (c.pos.x + c.vel.x), ay = gy - (c.pos.y + c.vel.y);
    if (Math.abs(ax) <= 1 && Math.abs(ay) <= 1 && r.options(i)[(ay + 1) * 3 + ax + 1]) doMove(i, ax, ay);
  };

  // keyboard: numpad-style 1-9 / QWEASDZXC
  useEffect(() => {
    const keys = "qweasdzxc";
    const h = (e: KeyboardEvent) => {
      const r = raceRef.current;
      if (editing || !r || r.allFinished() || (e.target as HTMLElement).tagName === "INPUT") return;
      const k = keys.indexOf(e.key.toLowerCase());
      if (k < 0 || playersRef.current[r.turn].kind !== "human") return;
      if (r.options(r.turn)[k]) doMove(r.turn, (k % 3) - 1, Math.floor(k / 3) - 1);
    };
    window.addEventListener("keydown", h); return () => window.removeEventListener("keydown", h);
  }, [editing, doMove]);

  const startEdit = (blank: boolean) => {
    if (!track) return;
    const W = blank ? 40 : track.gridWidth, H = blank ? 20 : track.gridHeight;
    const rows = blank ? Array.from({ length: H }, (_, y) => Array.from({ length: W }, (_, x) => (x === 0 || y === 0 || x === W - 1 || y === H - 1 ? "#" : ".")))
      : track.mapData.split("\n").map((r) => r.split(""));
    if (blank) setTracks((ts) => ts); // keep
    setEditGrid(rows); setEditName(blank ? "new_track" : `${track.trackName}_v2`); setEditing(true); setMsg("");
  };
  const saveEdit = async () => {
    const H = editGrid.length, W = editGrid[0].length;
    const mapData = editGrid.map((r) => r.join("")).join("\n");
    try { new Track(W, H, mapData); } catch (e) { setMsg(String(e)); return; }
    const res = await fetch("/api/tracks", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ trackName: editName, gridWidth: W, gridHeight: H, mapData }) });
    const j = await res.json();
    if (!res.ok) { setMsg(j.error); return; }
    setEditing(false); setMsg(`Збережено «${j.trackName}»`); await loadTracks(j.id);
  };
  const importFile = async (f: File) => {
    const txt = await f.text(); const lines = txt.replace(/\r/g, "").split("\n");
    const [w, h] = lines[0].split(/\s+/).map(Number);
    if (!(w > 0 && h > 0)) { setMsg("Формат: перший рядок 'W H', далі рядки карти"); return; }
    setEditGrid(lines.slice(1, h + 1).map((r) => r.padEnd(w, "#").slice(0, w).split("")));
    setEditName(f.name.replace(/\.\w+$/, "")); setEditing(true);
  };

  const editTrackW = editing && editGrid.length ? editGrid[0].length : track?.gridWidth;
  // speed chart
  const chart = race ? race.cars.map((c) => c.telemetry.map((t) => Math.max(Math.abs(t.vx), Math.abs(t.vy)))) : [];
  const maxLen = Math.max(2, ...chart.map((a) => a.length));

  return (
    <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
      <div className="space-y-3">
        <div className="flex flex-wrap items-end gap-3 rounded-xl bg-white p-3 shadow-sm">
          <label className="text-xs">Траса<br />
            <select className="rounded border px-2 py-1 text-sm" value={trackId ?? ""} onChange={(e) => setTrackId(Number(e.target.value))}>
              {tracks.map((t) => <option key={t.id} value={t.id}>{t.trackName} ({t.gridWidth}×{t.gridHeight})</option>)}
            </select></label>
          <label className="text-xs">Режим<br />
            <select className="rounded border px-2 py-1 text-sm" value={mode} onChange={(e) => setMode(e.target.value as Mode)}>
              <option value="PvAI">Гравець vs ШІ</option><option value="PvP">Гравець vs Гравець</option><option value="AIvAI">ШІ vs ШІ (бенчмарк)</option>
            </select></label>
          {[0, 1].map((i) => (
            <div key={i} className="text-xs" style={{ color: CAR_COLORS[i] }}>Болід {i + 1}<br />
              <select className="rounded border px-1 py-1 text-sm text-slate-900" value={vehicles[i]} onChange={(e) => setVehicles((v) => v.map((x, k) => (k === i ? +e.target.value : x)))}>
                {VEHICLES.map((n, k) => <option key={k} value={k}>{n}</option>)}
              </select>
              {(mode === "AIvAI" || (mode === "PvAI" && i === 1)) && (
                <select className="ml-1 rounded border px-1 py-1 text-sm text-slate-900" value={strats[i]} onChange={(e) => setStrats((v) => v.map((x, k) => (k === i ? +e.target.value : x)))}>
                  {STRATEGIES.map((s, k) => <option key={k} value={k}>{s.name}</option>)}
                </select>)}
            </div>))}
          <label className="text-xs">Ім&apos;я<br /><input className="w-28 rounded border px-2 py-1 text-sm" value={playerName} onChange={(e) => setPlayerName(e.target.value)} /></label>
          <button onClick={newRace} className="rounded bg-slate-900 px-3 py-1.5 text-sm font-medium text-white hover:bg-slate-700">↻ Новий заїзд</button>
        </div>

        <div className="overflow-auto rounded-xl bg-white p-2 shadow-sm">
          <canvas ref={canvasRef} className="mx-auto block max-w-full cursor-crosshair" style={{ width: (editTrackW ?? 40) * cell }}
            onClick={onClick} onContextMenu={(e) => e.preventDefault()}
            onMouseDown={(e) => { if (editing) { painting.current = true; paint(e); } }}
            onMouseMove={(e) => { if (editing && painting.current) paint(e); }}
            onMouseUp={() => (painting.current = false)} onMouseLeave={() => (painting.current = false)} />
        </div>

        {race && !editing && (
          <div className="grid gap-2 sm:grid-cols-2">
            {race.cars.map((c, i) => (
              <div key={i} className={`rounded-xl bg-white p-3 text-sm shadow-sm ${race.turn === i && !race.allFinished() ? "ring-2" : ""}`} style={{ borderLeft: `6px solid ${CAR_COLORS[i]}` }}>
                <div className="font-semibold">{playersRef.current[i]?.name} · {c.vehicle.name}</div>
                <div className="font-mono text-xs text-slate-600">pos=({c.pos.x},{c.pos.y}) v=({c.vel.x},{c.vel.y}) |v|∞={Math.max(Math.abs(c.vel.x), Math.abs(c.vel.y))}/{c.vehicle.maxSpeed}</div>
                <div className="text-xs">Ходи: <b>{c.steps}</b> · Аварії: <b>{c.crashes}</b> {c.finished && "· 🏁 ФІНІШ"}</div>
              </div>))}
          </div>)}
      </div>

      <aside className="space-y-3">
        <div className="rounded-xl bg-white p-3 text-sm shadow-sm">
          <h3 className="mb-1 font-semibold">Керування</h3>
          <p className="text-xs text-slate-600">Клікніть по зеленій клітинці (одна з 9 точок прискорення навколо кінця жовтого вектора інерції). Червона — призведе до аварії. Клавіші Q W E / A S D / Z X C.</p>
          <label className="mt-2 flex items-center gap-2 text-xs"><input type="checkbox" checked={showPlan} onChange={(e) => setShowPlan(e.target.checked)} /> Підказка A* (фіолетова лінія)</label>
          <label className="mt-1 flex items-center gap-2 text-xs">Затримка ШІ <input type="range" min={0} max={1000} step={50} value={aiDelay} onChange={(e) => setAiDelay(+e.target.value)} /> {aiDelay}мс</label>
        </div>

        <div className="rounded-xl bg-white p-3 text-sm shadow-sm">
          <h3 className="mb-1 font-semibold">Редактор трас</h3>
          {!editing ? (
            <div className="flex flex-wrap gap-2">
              <button onClick={() => startEdit(false)} className="rounded border px-2 py-1 text-xs hover:bg-slate-100">Редагувати поточну</button>
              <button onClick={() => startEdit(true)} className="rounded border px-2 py-1 text-xs hover:bg-slate-100">Нова 40×20</button>
              <label className="cursor-pointer rounded border px-2 py-1 text-xs hover:bg-slate-100">Імпорт .txt<input type="file" accept=".txt" className="hidden" onChange={(e) => e.target.files?.[0] && importFile(e.target.files[0])} /></label>
            </div>
          ) : (
            <div className="space-y-2">
              <div className="flex gap-1">
                {[["#", "Стіна"], [".", "Дорога"], ["S", "Старт"], ["F", "Фініш"]].map(([b, n]) => (
                  <button key={b} onClick={() => setBrush(b)} className={`rounded px-2 py-1 text-xs ${brush === b ? "bg-slate-900 text-white" : "border"}`}>{n}</button>))}
              </div>
              <p className="text-xs text-slate-500">ЛКМ — малювати, ПКМ — стіна.</p>
              <input className="w-full rounded border px-2 py-1 text-xs" value={editName} onChange={(e) => setEditName(e.target.value)} />
              <div className="flex gap-2">
                <button onClick={saveEdit} className="rounded bg-green-600 px-2 py-1 text-xs text-white">Зберегти в БД</button>
                <button onClick={() => { const t = `${editGrid[0].length} ${editGrid.length}\n${editGrid.map((r) => r.join("")).join("\n")}\n`;
                  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([t])); a.download = `${editName}.txt`; a.click(); }} className="rounded border px-2 py-1 text-xs">Експорт .txt</button>
                <button onClick={() => setEditing(false)} className="rounded border px-2 py-1 text-xs">Скасувати</button>
              </div>
            </div>)}
          {msg && <p className="mt-1 text-xs text-amber-700">{msg}</p>}
        </div>

        {race && (
          <div className="rounded-xl bg-white p-3 shadow-sm">
            <h3 className="mb-1 text-sm font-semibold">Профіль швидкості (телеметрія)</h3>
            <svg viewBox="0 0 300 120" className="w-full">
              {[0, 2, 4, 6, 8].map((v) => <g key={v}><line x1={20} x2={300} y1={110 - v * 12} y2={110 - v * 12} stroke="#e2e8f0" /><text x={2} y={114 - v * 12} fontSize={9} fill="#64748b">{v}</text></g>)}
              {chart.map((d, i) => <polyline key={i} fill="none" stroke={CAR_COLORS[i]} strokeWidth={2}
                points={d.map((v, k) => `${20 + (k * 278) / (maxLen - 1)},${110 - v * 12}`).join(" ")} />)}
            </svg>
          </div>)}

        <div className="rounded-xl bg-white p-3 text-sm shadow-sm">
          <h3 className="mb-1 font-semibold">Таблиця лідерів</h3>
          <table className="w-full text-xs"><tbody>
            {lb.map((r, k) => <tr key={r.id} className="border-t"><td>{k + 1}.</td><td>{r.playerName}</td><td className="text-slate-500">{r.mode}</td><td className="text-right font-mono">{r.totalSteps} х.</td><td className="text-right font-mono">{r.completionTime.toFixed(1)}с</td></tr>)}
            {!lb.length && <tr><td className="text-slate-400">Поки немає результатів</td></tr>}
          </tbody></table>
        </div>

        <div className="max-h-48 overflow-auto rounded-xl bg-slate-900 p-3 font-mono text-xs text-green-300 shadow-sm">
          {log.map((l, k) => <div key={k}>{l}</div>)}
        </div>
      </aside>
    </div>
  );
}
