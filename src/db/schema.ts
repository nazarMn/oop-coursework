import { pgTable, serial, text, integer, real, timestamp } from "drizzle-orm/pg-core";

export const tracks = pgTable("tracks", {
  id: serial("id").primaryKey(),
  trackName: text("track_name").notNull().unique(),
  gridWidth: integer("grid_width").notNull(),
  gridHeight: integer("grid_height").notNull(),
  mapData: text("map_data").notNull(),
});

export const leaderboard = pgTable("leaderboard", {
  id: serial("id").primaryKey(),
  trackId: integer("track_id").notNull().references(() => tracks.id, { onDelete: "cascade" }),
  playerName: text("player_name").notNull(),
  laps: integer("laps").notNull().default(1),
  totalSteps: integer("total_steps").notNull(),
  completionTime: real("completion_time").notNull(),
  mode: text("mode").notNull().default("PvAI"),
  createdAt: timestamp("created_at").defaultNow().notNull(),
});

export const telemetryLog = pgTable("telemetry_log", {
  id: serial("id").primaryKey(),
  matchId: integer("match_id").notNull().references(() => leaderboard.id, { onDelete: "cascade" }),
  stepNumber: integer("step_number").notNull(),
  x: integer("x").notNull(),
  y: integer("y").notNull(),
  vx: integer("vx").notNull(),
  vy: integer("vy").notNull(),
});
