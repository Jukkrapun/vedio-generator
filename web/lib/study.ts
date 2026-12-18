import "server-only";
import { existsSync } from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { ROOT, createJob, getJob, readJson, withLock, writeJson } from "./repo";

// "ศึกษาคลิป" (user, 2026-12-18): the owner pastes links of clips/threads he liked; tools/competitor.py analyzes
// them (frames + transcript + Claude, or a Pantip thread) and puts its ideas into the Scout backlog (page ไอเดีย).
// The same tool runs weekly on its own (auto.json, queued by ops/worker.py queue_competitor).
const DIR = path.join(ROOT, ".ops", "competitors");
const VIDEOS = path.join(DIR, "videos");
const LINKS = path.join(DIR, "links.json");
const AUTO = path.join(DIR, "auto.json");
const STATE = path.join(DIR, "auto-state.json");

export type StudyLink = { id: string; url: string; note: string; series: string; added: string; job: string };
export type StudyAuto = { enabled: boolean; every_day: boolean; max_per_run: number; weekday: number; at: string; days: number; min_outlier: number; series: Record<string, number> };
export type StudyReport = {
  vid: string; url: string; kind: "video" | "pantip"; title: string; verdict: string; format: string; note: string;
  hook?: { first_frame?: string; on_screen_text?: string; first_line?: string; why?: string };
  why_it_works: { reason: string; evidence?: string; transferable?: boolean }[];
  for_us: { series: string; idea: string; how?: string }[]; ideas_added: number; analyzed_at: string;
  views?: number; channel?: string; source: "link" | "auto";
};
export type StudyItem = StudyLink & { status: "queued" | "running" | "done" | "failed"; vid: string; report: StudyReport | null };
export type StudyState = {
  links: StudyItem[]; reports: StudyReport[]; auto: StudyAuto; autoLast?: { at: string; analyzed: { series: string; id: string; title: string; outlier: number; per_hour?: number }[]; errors: string[]; scanned?: number; summary?: string };
  autoJob?: { id: string; status: string } | null;
  patterns?: { date: string; markdown: string } | null;
};

// keep in sync with tools/competitor.py AUTO_DEFAULT
const AUTO_DEFAULT: StudyAuto = { enabled: true, every_day: true, max_per_run: 3, weekday: 6, at: "02:00", days: 7, min_outlier: 3, series: { "my-friend": 3, "love-quotes": 1, "living-life": 1, "work-talk": 0 } };

/** Same rules as tools/competitor.py video_id(). */
export function studyId(url: string): string {
  const p = url.match(/pantip\.com\/topic\/(\d+)/);
  if (p) return "pantip-" + p[1];
  const m = url.match(/(?:shorts\/|v=|youtu\.be\/|\/video\/|\/reel\/|\/reels\/)([\w-]{6,})/);
  if (m) return m[1];
  return url.replace(/\W+/g, "-").slice(-40);
}

async function readReport(vid: string, source: "link" | "auto"): Promise<StudyReport | null> {
  if (!/^[\w-]+$/.test(vid)) return null;
  const r = await readJson<Record<string, unknown> | null>(path.join(VIDEOS, vid, "report.json"), null);
  if (!r) return null;
  const meta = await readJson<Record<string, any>>(path.join(VIDEOS, vid, "meta.json"), {});
  return {
    vid, source, url: String(r.url ?? meta.url ?? ""), kind: r.kind === "pantip" || meta.kind === "pantip" ? "pantip" : "video",
    title: String(r.title || meta.title || vid), verdict: String(r.verdict ?? ""), format: String(r.format ?? ""), note: String(r.note ?? ""),
    hook: (r.hook as StudyReport["hook"]) ?? undefined, why_it_works: (r.why_it_works as StudyReport["why_it_works"]) ?? [],
    for_us: (r.for_us as StudyReport["for_us"]) ?? [], ideas_added: Number(r.ideas_added ?? 0), analyzed_at: String(r.analyzed_at ?? meta.prepared_at ?? ""),
    views: meta.api?.views ?? meta.view_count ?? undefined, channel: meta.api?.channel ?? meta.channel ?? meta.uploader ?? undefined,
  };
}

export async function getAuto(): Promise<StudyAuto> {
  const cfg = await readJson<Partial<StudyAuto>>(AUTO, {});
  return { ...AUTO_DEFAULT, ...cfg, series: { ...AUTO_DEFAULT.series, ...(cfg.series ?? {}) } };
}

export async function getStudy(): Promise<StudyState> {
  const { links = [] } = await readJson<{ links?: StudyLink[] }>(LINKS, {});
  const items: StudyItem[] = await Promise.all(links.slice().reverse().map(async l => {
    const vid = studyId(l.url);
    const job = await getJob(l.job, 0);
    const report = await readReport(vid, "link");
    const status = report && (!job || job.status === "done") ? "done" : (job?.status ?? (report ? "done" : "failed"));
    return { ...l, vid, status, report };
  }));
  const linked = new Set(items.map(i => i.vid));
  const dirs = existsSync(VIDEOS) ? await fs.readdir(VIDEOS) : [];
  const reports = (await Promise.all(dirs.filter(d => !linked.has(d)).map(d => readReport(d, "auto"))))
    .filter((r): r is StudyReport => !!r).sort((a, b) => b.analyzed_at.localeCompare(a.analyzed_at));
  const state = await readJson<{ last?: StudyState["autoLast"] }>(STATE, {});
  const files = existsSync(DIR) ? (await fs.readdir(DIR)).filter(f => /^patterns-\d{4}-\d{2}-\d{2}\.md$/.test(f)).sort() : [];
  const latest = files.at(-1);
  const patterns = latest ? { date: latest.slice(9, 19), markdown: await fs.readFile(path.join(DIR, latest), "utf-8") } : null;
  const { auto_job } = await readJson<{ auto_job?: string }>(LINKS, {});
  const job = auto_job ? await getJob(auto_job, 0) : null;
  return { links: items, reports, auto: await getAuto(), autoLast: state.last, patterns, autoJob: job ? { id: job.id, status: job.status } : null };
}

export async function getReportMarkdown(vid: string): Promise<{ markdown: string }> {
  if (!/^[\w-]+$/.test(vid)) throw new Error("not found");
  const file = path.join(VIDEOS, vid, "report.md");
  if (!existsSync(file)) throw new Error("report not found");
  return { markdown: await fs.readFile(file, "utf-8") };
}

export async function addLink(input: { url: string; note?: string; series?: string }) {
  const url = String(input.url ?? "").trim().match(/https?:\/\/\S+/)?.[0];  // share text from apps often wraps the link
  if (!url) throw new Error("ไม่พบลิงก์");
  const job = await createJob("competitor", { url, note: input.note ?? "", series: input.series ?? "" });
  return withLock(LINKS, async () => {
    const store = await readJson<{ links?: StudyLink[]; auto_job?: string }>(LINKS, {});
    const link: StudyLink = { id: job.id, url, note: String(job.args.note ?? ""), series: String(job.args.series ?? ""), added: job.created_at, job: job.id };
    await writeJson(LINKS, { ...store, links: [...(store.links ?? []), link] });
    return link;
  });
}

export async function retryLink(id: string) {
  return withLock(LINKS, async () => {
    const store = await readJson<{ links?: StudyLink[]; auto_job?: string }>(LINKS, {});
    const link = store.links?.find(l => l.id === id);
    if (!link) throw new Error("link not found");
    link.job = (await createJob("competitor", { url: link.url, note: link.note, series: link.series })).id;
    await writeJson(LINKS, store);
    return link;
  });
}

export async function removeLink(id: string) {
  return withLock(LINKS, async () => {
    const store = await readJson<{ links?: StudyLink[]; auto_job?: string }>(LINKS, {});
    await writeJson(LINKS, { ...store, links: (store.links ?? []).filter(l => l.id !== id) });
    return { ok: true };
  });
}

export async function runStudy(mode: "auto" | "summary") {
  const job = await createJob("competitor", { mode });
  await withLock(LINKS, async () => writeJson(LINKS, { ...(await readJson<object>(LINKS, {})), auto_job: job.id }));
  return job;
}

export async function saveAuto(change: Partial<StudyAuto>) {
  return withLock(AUTO, async () => {
    const cfg = await getAuto();
    if (typeof change.enabled === "boolean") cfg.enabled = change.enabled;
    if (typeof change.every_day === "boolean") cfg.every_day = change.every_day;
    if (Number.isInteger(change.max_per_run) && change.max_per_run! >= 1 && change.max_per_run! <= 10) cfg.max_per_run = change.max_per_run!;
    if (Number.isInteger(change.weekday) && change.weekday! >= 0 && change.weekday! <= 6) cfg.weekday = change.weekday!;
    if (typeof change.at === "string" && /^\d{2}:\d{2}$/.test(change.at)) cfg.at = change.at;
    if (Number.isInteger(change.days) && change.days! >= 2 && change.days! <= 60) cfg.days = change.days!;
    if (change.series && typeof change.series === "object")
      for (const [name, n] of Object.entries(change.series)) if (name in cfg.series && Number.isInteger(n) && n >= 0 && n <= 5) cfg.series[name] = n;
    await writeJson(AUTO, cfg);
    return cfg;
  });
}
