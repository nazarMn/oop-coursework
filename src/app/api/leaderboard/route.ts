import { NextResponse } from "next/server";
import { db } from "@/db";
import { leaderboard, telemetryLog } from "@/db/schema";
import { asc, eq } from "drizzle-orm";

export const dynamic = "force-dynamic";

export async function GET(req: Request) {
  const trackId = Number(new URL(req.url).searchParams.get("trackId"));
  if (!trackId) return NextResponse.json([]);
  const rows = await db.select().from(leaderboard).where(eq(leaderboard.trackId, trackId))
    .orderBy(asc(leaderboard.totalSteps), asc(leaderboard.completionTime)).limit(15);
  return NextResponse.json(rows);
}

type Tel = { step: number; x: number; y: number; vx: number; vy: number };

export async function POST(req: Request) {
  const b = await req.json();
  const trackId = Number(b.trackId), steps = Number(b.totalSteps);
  if (!trackId || !Number.isFinite(steps)) return NextResponse.json({ error: "bad request" }, { status: 400 });
  const [row] = await db.insert(leaderboard).values({
    trackId, playerName: String(b.playerName ?? "Гравець").slice(0, 40), laps: 1,
    totalSteps: steps, completionTime: Number(b.completionTime) || 0, mode: String(b.mode ?? "PvAI").slice(0, 20),
  }).returning();
  const tel: Tel[] = Array.isArray(b.telemetry) ? b.telemetry.slice(0, 500) : [];
  if (tel.length)
    await db.insert(telemetryLog).values(tel.map((t) => ({
      matchId: row.id, stepNumber: t.step | 0, x: t.x | 0, y: t.y | 0, vx: t.vx | 0, vy: t.vy | 0 })));
  return NextResponse.json(row);
}
