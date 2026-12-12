import "server-only";
import path from "node:path";
import { nextDates, planDays } from "./planner";
import * as repo from "./repo";
import { bangkokNow } from "./time";
import type { Episode, JobType, Platform } from "./types";

// Auto-scheduler (user, 2026-12-12): every day at `time` (default 06:00 Thai) queue the publish jobs for every
// slot of that day, so clips go out without the owner pressing anything. Also used by the "ตั้งเวลาทั้งวัน"
// buttons (any day of the week view) and the dry-run test. Settings + last result in .ops/autopost.json.

export const AUTO_PLATFORMS = ["youtube", "facebook", "tiktok", "youtube_long"] as const;
export type AutoPlatform = typeof AUTO_PLATFORMS[number];
/** publish job per platform */
const JOB_OF: Partial<Record<AutoPlatform, JobType>> = { youtube: "publish_yt", facebook: "publish_fb", tiktok: "publish_tt", youtube_long: "publish_yt" };
const EXTRA: Partial<Record<AutoPlatform, Record<string, boolean>>> = { youtube_long: { long: true } };
/** minimum minutes between queueing and the slot (YouTube needs >= 30, Meta ~20) + time for the job itself */
const LEAD_MIN: Record<AutoPlatform, number> = { youtube: 40, facebook: 25, tiktok: 40, youtube_long: 60 };

export type AutoItem = { platform: AutoPlatform; time: string; episode?: string; title?: string; reason?: string };
export type AutoResult = { date: string; at: string; dry_run: boolean; draft?: boolean; auto: boolean; queued: AutoItem[]; skipped: AutoItem[]; empty: AutoItem[] };
export type AutoSettings = { enabled: boolean; time: string; platforms: AutoPlatform[]; last?: AutoResult; last_auto_date?: string };

const FILE = path.join(repo.ROOT, ".ops", "autopost.json");
const DEFAULTS: AutoSettings = { enabled: false, time: "06:00", platforms: ["youtube", "facebook"] };

export async function getAutopost(): Promise<AutoSettings> {
  return { ...DEFAULTS, ...(await repo.readJson<Partial<AutoSettings>>(FILE, {})) };
}
export async function saveAutopost(change: Partial<Pick<AutoSettings, "enabled" | "time" | "platforms">>) {
  if (change.time !== undefined && !/^\d{2}:\d{2}$/.test(change.time)) throw new Error("bad time");
  if (change.platforms && change.platforms.some(p => !AUTO_PLATFORMS.includes(p))) throw new Error("bad platform");
  return repo.withLock(FILE, async () => {
    const next = { ...(await getAutopost()), ...change };
    await repo.writeJson(FILE, next);
    return next;
  });
}

/** Clips with a publish job still queued/running count as posted, so nothing is queued twice. */
async function withPendingJobs(episodes: Episode[]): Promise<Episode[]> {
  const pending = (await repo.listJobs(300)).filter(job => (job.status === "queued" || job.status === "running") && !job.args.dry_run && !job.args.draft);
  return episodes.map(episode => {
    const extra = pending.filter(job => job.episodeId === episode.id).flatMap(job => {
      const platform = (job.type === "publish_yt" && job.args.long ? "youtube_long" : Object.entries(JOB_OF).find(([, type]) => type === job.type)?.[0]) as Platform | undefined;
      const [date, time] = String(job.args.when ?? "").split(" ");
      return platform && date ? [{ platform, date, time, url: "", views: 0, likes: 0, saves: 0 }] : [];
    });
    return extra.length ? { ...episode, posts: [...episode.posts, ...extra] } : episode;
  });
}

/** Queue publish jobs for every open slot of `date` (today .. +6 days) on the given platforms. */
export async function runAutopost(date: string, opts: { dryRun: boolean; draft?: boolean; platforms?: AutoPlatform[]; auto?: boolean }): Promise<AutoResult> {
  const settings = await getAutopost();
  const wanted = opts.platforms ?? settings.platforms;
  const { date: today, time: now } = bangkokNow();
  const dates = nextDates(today, 7);
  const index = dates.indexOf(date);
  if (index < 0) throw new Error("date must be today or within the next 6 days");
  const [episodes, schedule] = await Promise.all([repo.listEpisodes().then(withPendingJobs), repo.getSchedule()]);
  const picks = Object.fromEntries(await Promise.all(dates.slice(0, index + 1).map(async d => [d, await repo.getPicks(d)] as const)));
  const plan = planDays(episodes, schedule, picks, dates.slice(0, index + 1), now)[index];

  const result: AutoResult = { date, at: new Date().toISOString(), dry_run: opts.dryRun, draft: !!opts.draft, auto: !!opts.auto, queued: [], skipped: [], empty: [] };
  for (const platform of wanted) {
    for (const slot of plan.slots.filter(s => s.platform === platform).sort((a, b) => a.time.localeCompare(b.time))) {
      const item: AutoItem = { platform, time: slot.time, episode: slot.episode?.id, title: slot.episode?.title };
      if (slot.state === "posted") continue;
      if (!slot.episode) { result.empty.push(item); continue; }
      const type = JOB_OF[platform];
      if (!type) { result.skipped.push({ ...item, reason: "ยังโพสต์อัตโนมัติไม่ได้" }); continue; }
      const lead = bangkokNow(new Date(Date.now() + LEAD_MIN[platform] * 60_000));
      if (date + " " + slot.time < lead.date + " " + lead.time) { result.skipped.push({ ...item, reason: "ใกล้เวลาเกินไป" }); continue; }
      await repo.createJob(type, { episode: slot.episode.id, when: date + " " + slot.time, dry_run: opts.dryRun, draft: !!opts.draft && !opts.dryRun, source: opts.auto ? "autopost" : "web", ...EXTRA[platform] });
      result.queued.push(item);
    }
  }
  await repo.withLock(FILE, async () => {
    const current = await getAutopost();
    await repo.writeJson(FILE, { ...current, last: result, ...(opts.auto ? { last_auto_date: date } : {}) });
  });
  return result;
}

/** Called every minute from instrumentation.ts: run once per day at/after the set time (catches up after downtime). */
export async function autopostTick() {
  const settings = await getAutopost();
  const { date, time } = bangkokNow();
  if (!settings.enabled || time < settings.time || settings.last_auto_date === date) return;
  const result = await runAutopost(date, { dryRun: false, auto: true });
  console.log(`[autopost] ${date}: queued ${result.queued.length}, skipped ${result.skipped.length}, empty ${result.empty.length}`);
}
