import { NextResponse } from "next/server";
import { db } from "@/db";
import { tracks } from "@/db/schema";
import { asc } from "drizzle-orm";
import { DEFAULT_TRACKS } from "@/lib/defaultTracks";

export const dynamic = "force-dynamic";

export async function GET() {
  let rows = await db.select().from(tracks).orderBy(asc(tracks.id));
  if (rows.length === 0) {
    await db.insert(tracks).values(DEFAULT_TRACKS).onConflictDoNothing();
    rows = await db.select().from(tracks).orderBy(asc(tracks.id));
  }
  return NextResponse.json(rows);
}

export async function POST(req: Request) {
  const b = await req.json();
  const name = String(b.trackName ?? "").trim().slice(0, 60);
  const w = Number(b.gridWidth), h = Number(b.gridHeight);
  const map = String(b.mapData ?? "");
  if (!name || !(w > 4 && w <= 80) || !(h > 4 && h <= 60) || map.replace(/\n/g, "").length !== w * h)
    return NextResponse.json({ error: "Некоректні дані траси" }, { status: 400 });
  if (!map.includes("S") || !map.includes("F"))
    return NextResponse.json({ error: "Траса повинна містити старт (S) і фініш (F)" }, { status: 400 });
  const [row] = await db.insert(tracks).values({ trackName: name, gridWidth: w, gridHeight: h, mapData: map })
    .onConflictDoUpdate({ target: tracks.trackName, set: { gridWidth: w, gridHeight: h, mapData: map } }).returning();
  return NextResponse.json(row);
}
