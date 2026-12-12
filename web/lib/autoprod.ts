import "server-only";
import path from "node:path";
import { ROOT, getSchedule, listEpisodes, readJson, withLock, writeJson } from "./repo";

// Settings of the worker's auto production (ops/worker.py autoprod_tick) in .ops/autoprod.json + the live queue.
export type AutoprodSettings = {
  enabled: boolean; at: string; target_days: number; per_day: number; weights: Record<string, number>;
  last_date?: string; last?: { at: string; ready: number; in_progress: number; ordered: string[] };
};
export type AutoprodStatus = AutoprodSettings & {
  queue: { ready: number; in_progress: number; target: number; slots: number; per_series: Record<string, { ready: number; in_progress: number }> };
  series: string[];
};

const FILE = path.join(ROOT, ".ops", "autoprod.json");
// same defaults as AUTOPROD_DEFAULT in ops/worker.py
const DEFAULTS: AutoprodSettings = { enabled: true, at: "01:00", target_days: 3, per_day: 3,
  weights: { "my-friend": 0.4, "living-life": 0.2, "work-talk": 0.2, "love-quotes": 0.2 } };
const SHORT_SERIES = (s: string) => !s.startsWith("poc") && s !== "night-stories";

async function settings(): Promise<AutoprodSettings> {
  const saved = await readJson<Partial<AutoprodSettings>>(FILE, {});
  return { ...DEFAULTS, ...saved, weights: saved.weights ?? DEFAULTS.weights };
}

export async function getAutoprod(): Promise<AutoprodStatus> {
  const [cfg, episodes, schedule] = await Promise.all([settings(), listEpisodes(), getSchedule()]);
  const slots = (schedule.slots.tiktok ?? []).length || 3;
  const per_series: AutoprodStatus["queue"]["per_series"] = {};
  let ready = 0, in_progress = 0;
  for (const e of episodes) {
    if (!SHORT_SERIES(e.series) || e.mode === "story" || e.mode === "post") continue;
    const stage = e.review?.stage ?? "done";
    const row = per_series[e.series] ??= { ready: 0, in_progress: 0 };
    if (["script", "images", "voice", "render"].includes(stage)) { in_progress++; row.in_progress++; }
    else if (stage === "done" && e.videoUrl && !e.posts.some(p => p.platform === "tiktok")) { ready++; row.ready++; }
  }
  const series = [...new Set(episodes.map(e => e.series).filter(SHORT_SERIES))].sort();
  return { ...cfg, series, queue: { ready, in_progress, slots, target: cfg.target_days * slots, per_series } };
}

export async function saveAutoprod(change: Partial<AutoprodSettings>) {
  const clean: Partial<AutoprodSettings> = {};
  if (typeof change.enabled === "boolean") clean.enabled = change.enabled;
  if (typeof change.at === "string" && /^\d{2}:\d{2}$/.test(change.at)) clean.at = change.at;
  if (Number.isInteger(change.per_day) && change.per_day! >= 1 && change.per_day! <= 6) clean.per_day = change.per_day;
  if (Number.isInteger(change.target_days) && change.target_days! >= 1 && change.target_days! <= 7) clean.target_days = change.target_days;
  if (change.weights && typeof change.weights === "object") {
    const w = Object.fromEntries(Object.entries(change.weights).filter(([s, v]) => SHORT_SERIES(s) && typeof v === "number" && v >= 0 && v <= 1));
    if (Object.values(w).some(v => v > 0)) clean.weights = w;
  }
  return withLock(FILE, async () => {
    const next = { ...(await settings()), ...clean };
    await writeJson(FILE, next);
    return next;
  });
}
