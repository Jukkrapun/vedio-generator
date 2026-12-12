import "server-only";
import { existsSync, statSync } from "node:fs";
import fs from "node:fs/promises";
import path from "node:path";
import { createJob, createOrder, episodeDir, getPicks, setPick, listSeries, resolveEpisode, ROOT, seriesPath } from "./repo";
import { bangkokNow } from "./time";
import { postPlatforms } from "./types";
import type { MusicPick, Post, PostPlan, PostPlatform, PostSlotPlan, QuotePost, Review } from "./types";

// Quote posts (episode.json "mode": "post", CLAUDE.md "Production modes"): one PNG, music picked in the app.
// Review flow: script (Claude wrote the quote) -> render (PNG made, owner checks it) -> done.

type RawPost = { mode?: string; title?: string; tags?: string[]; review?: Review; posts?: Post[]; quote?: string[] | string; signature?: string;
  background?: string; music?: { mood?: string; picks?: MusicPick[] } };

const SLUG_RE = /^\d{3}-\d{4}-\d{2}-\d{2}-[a-z0-9]+(-[a-z0-9]+)*$/;
async function readJson<T>(file: string): Promise<T | null> {
  try { return JSON.parse(await fs.readFile(file, "utf-8")) as T; } catch { return null; }
}
async function writeJson(file: string, data: unknown) {
  const tmp = file + "." + process.pid + "." + Date.now() + ".tmp";
  await fs.writeFile(tmp, JSON.stringify(data, null, 2) + "\n", "utf-8");
  await fs.rename(tmp, file);
}

export function postImageFile(series: string, slug: string) {
  return path.join(ROOT, "output", seriesPath(series), slug + "-post.png");
}

async function loadPost(series: string, slug: string, withPublish = false): Promise<QuotePost | null> {
  const dir = episodeDir(series, slug);
  const raw = await readJson<RawPost>(path.join(dir, "episode.json"));
  if (!raw || raw.mode !== "post") return null;
  const png = postImageFile(series, slug);
  const quote = typeof raw.quote === "string" ? raw.quote.split("\n") : raw.quote ?? [];
  const publish = await fs.readFile(path.join(dir, "publish.md"), "utf-8").catch(() => "");
  return {
    id: series + "/" + slug, series, slug, title: raw.title || slug, tags: raw.tags ?? [], review: raw.review ?? null,
    posts: raw.posts ?? [], quote, signature: raw.signature ?? "ตอนตีสอง", background: raw.background ?? "season",
    musicMood: raw.music?.mood ?? "", music: (raw.music?.picks ?? []).filter(p => p.song),
    imageUrl: existsSync(png) ? `/api/post-image/${series}/${slug}?t=${Math.floor(statSync(png).mtimeMs)}` : null,
    publish: withPublish ? publish : "", captions: captionsOf(publish),
  };
}

/** "## TikTok ..." / "## Facebook ..." sections of publish.md -> their first ``` block. */
function captionsOf(md: string): QuotePost["captions"] {
  const out: QuotePost["captions"] = {};
  for (const section of md.split(/^## /m).slice(1)) {
    const heading = section.split("\n")[0].toLowerCase();
    const block = /```[^\n]*\n([\s\S]*?)```/.exec(section)?.[1]?.trim();
    if (!block) continue;
    if (heading.includes("tiktok") && !out.tiktok) out.tiktok = block;
    if (heading.includes("facebook") && !out.facebook) out.facebook = block;
    if (heading.includes("instagram") && !out.instagram) out.instagram = block;  // "Facebook / Instagram" = shared caption
  }
  return out;
}

export async function listPosts(): Promise<QuotePost[]> {
  const all = await Promise.all((await listSeries()).filter(s => !s.startsWith("poc")).map(async series => {
    const dir = path.join(ROOT, "content", seriesPath(series), "episodes");
    const slugs = existsSync(dir) ? (await fs.readdir(dir)).filter(s => SLUG_RE.test(s)) : [];
    return Promise.all(slugs.map(slug => loadPost(series, slug)));
  }));
  return all.flat().filter((p): p is QuotePost => !!p).sort((a, b) => b.slug.localeCompare(a.slug));
}

export async function getPost(series: string, slug: string) {
  return (await resolveEpisode(series, slug)) ? loadPost(series, slug, true) : null;
}

async function edit(series: string, slug: string, change: (raw: Record<string, unknown>) => void) {
  const dir = await resolveEpisode(series, slug);
  if (!dir) throw new Error("episode not found");
  const file = path.join(dir, "episode.json");
  const raw = await readJson<Record<string, unknown>>(file);
  if (!raw || raw.mode !== "post") throw new Error("not a post");
  change(raw);
  await writeJson(file, raw);
}

/** Owner edits the quote in the web -> save + render again. */
export async function saveQuote(series: string, slug: string, quote: string[], signature: string) {
  const lines = quote.map(l => l.trim()).filter(Boolean);
  if (!lines.length || lines.length > 8 || lines.some(l => l.length > 80)) throw new Error("คำคมต้องมี 1-8 บรรทัด บรรทัดละไม่เกิน 80 ตัวอักษร");
  await edit(series, slug, raw => {
    raw.quote = lines;
    raw.signature = signature.trim().slice(0, 40);
    raw.review = { ...(raw.review as object ?? {}), stage: "render" };
  });
  return createJob("render", { episode: series + "/" + slug });
}

/** render = (re)make the PNG and move to the image check; approve = done (ready to post); drop / restore. */
export async function postAction(series: string, slug: string, action: string) {
  const id = series + "/" + slug;
  if (action === "render") {
    await edit(series, slug, raw => { raw.review = { ...(raw.review as object ?? {}), stage: "render" }; });
    return createJob("render", { episode: id });
  }
  const stage = action === "approve" ? "done" : action === "drop" ? "dropped" : action === "restore" ? "script" : null;
  if (!stage) throw new Error("bad action");
  if (stage === "done" && !existsSync(postImageFile(series, slug))) throw new Error("ยังไม่มีภาพโพสต์ — สร้างภาพก่อนอนุมัติ");
  await edit(series, slug, raw => { raw.review = { ...(raw.review as object ?? {}), stage }; });
  return { ok: true };
}

// ---- posting schedule for quote posts (.ops/schedule.json "post_slots", next to the clip slots) ----
// research 2026-11-28 (TimeToPost TH, Sprout, Hootsuite): FB also daytime, IG peaks 19-21; TikTok 18:00 avoids the 19/22 clip slots
export const defaultPostSlots: Record<PostPlatform, string[]> = { tiktok: ["18:00"], facebook: ["12:00", "20:00"], instagram: ["21:00"] };
const scheduleFile = () => path.join(ROOT, ".ops", "schedule.json");
const TIME_RE = /^([01]\d|2[0-3]):[0-5]\d$/;

export async function getPostSlots(): Promise<Record<PostPlatform, string[]>> {
  const saved = (await readJson<{ post_slots?: Partial<Record<PostPlatform, string[]>> }>(scheduleFile()))?.post_slots ?? {};
  return { ...defaultPostSlots, ...saved };
}
export async function savePostSlots(input: Record<string, unknown>) {
  const slots = {} as Record<PostPlatform, string[]>;
  for (const platform of postPlatforms) {
    const times = Array.isArray(input[platform]) ? (input[platform] as unknown[]).map(String) : [];
    if (times.some(t => !TIME_RE.test(t)) || times.length > 6) throw new Error("เวลาต้องเป็น HH:MM ไม่เกิน 6 รอบ");
    slots[platform] = [...new Set(times)].sort();
  }
  const all = (await readJson<Record<string, unknown>>(scheduleFile())) ?? {};
  await writeJson(scheduleFile(), { ...all, post_slots: slots });
  return slots;
}

/** Ready = approved (or made outside the web) with a rendered PNG and not dropped. */
const isReady = (p: QuotePost) => !!p.imageUrl && (!p.review || p.review.stage === "done");

/** Today's quote-post plan: posted entries first, then the oldest ready posts not yet on that platform. */
export async function planPosts(): Promise<PostPlan> {
  const { date, time } = bangkokNow();
  const [posts, slots, picks] = await Promise.all([listPosts(), getPostSlots(), getPicks(date)]);
  const oldestFirst = [...posts].sort((a, b) => a.slug.localeCompare(b.slug));
  const plan: PostSlotPlan[] = [];
  for (const platform of postPlatforms) {
    const open = (p: QuotePost) => isReady(p) && !p.posts.some(x => x.platform === platform);
    const done = new Map(slots[platform].map(t => [t, posts.find(p => p.posts.some(x => x.platform === platform && x.date === date && x.time === t))]));
    // owner's picks ("เปลี่ยนโพสต์") first, then fill the rest oldest-first
    const used = new Set<string>([...done.values()].filter(Boolean).map(p => p!.id));
    const picked = new Map<string, QuotePost>();
    for (const t of slots[platform]) {
      const pick = posts.find(p => p.id === picks[pickKey(platform, t)]);
      if (!done.get(t) && pick && open(pick) && !used.has(pick.id)) { picked.set(t, pick); used.add(pick.id); }
    }
    for (const t of slots[platform]) {
      const posted = done.get(t);
      let post = posted ?? picked.get(t) ?? null;
      if (!post) { post = oldestFirst.find(p => open(p) && !used.has(p.id)) ?? null; if (post) used.add(post.id); }
      plan.push({ platform, time: t, post, state: posted ? "posted" : !post ? "empty" : t <= time ? "due" : "upcoming",
        file: post ? path.join("output", seriesPath(post.series), post.slug + "-post.png").replace(/\//g, "\\") : null });
    }
  }
  return { date, time, slots, plan, ready: posts.filter(isReady).length,
    choices: Object.fromEntries(postPlatforms.map(pf => [pf, oldestFirst.filter(p => isReady(p) && !p.posts.some(x => x.platform === pf)).map(p => p.id)])) as Record<PostPlatform, string[]> };
}

/** picks.json keys of quote-post slots ("post-tiktok@18:00"), kept apart from the clip slots */
export const pickKey = (platform: PostPlatform, time: string) => `post-${platform}@${time}`;
export async function pickPost(platform: PostPlatform, time: string, id: string | null) {
  if (!postPlatforms.includes(platform) || !TIME_RE.test(time)) throw new Error("bad slot");
  if (id && !(await listPosts()).some(p => p.id === id)) throw new Error("post not found");
  await setPick(bangkokNow().date, pickKey(platform, time), id);
  return planPosts();
}

/** New posts from the web: Claude writes them (scripts only), the worker tags them with review stage "script". */
// Song lyrics are copyrighted: never copy them. Quotes are original lines on the song's theme; the song itself is
// added as background music in the app (licensed library) and named in the caption.
const SONG_RULES = `SONG-INSPIRED MODE: first use WebSearch to find Thai songs trending now (TikTok Thailand / Spotify Thailand / `
  + `YouTube Thailand charts, last 1-3 months) that fit the series' tone. For each post pick ONE song, then write an ORIGINAL `
  + `quote about the same feeling/situation in the channel's own words. NEVER copy or closely paraphrase the song's lyrics `
  + `(not even one line) - lyrics are copyrighted. Put that song as music.picks[0] (with the part to use, likely the hook) `
  + `and add a line "🎧 <song> - <artist>" to every caption in publish.md. Add tags "song-inspired" and the song's theme. `
  + `Use different songs across the posts.\n`;

export async function orderPosts(series: string, count: number, topic: string, fromSongs = false) {
  if (!(await listSeries()).includes(series) || series.startsWith("poc")) throw new Error("unknown series");
  const n = Math.min(5, Math.max(1, Math.floor(count) || 1));
  const about = topic.trim().slice(0, 1000);
  const prompt = `Write ${n} new quote post(s) (mode "post") for the series ${series}.\n`
    + `Create each with: python tools/new_episode.py ${seriesPath(series)} <slug> --mode post\n`
    + `Then fill episode.json (title, tags, "quote" = 2-4 short Thai lines that read well as one image, "signature": "ตอนตีสอง", `
    + `"music" mood + 3 picks: 2 real Thai songs likely in the TikTok/Facebook music library with the part to use, 1 instrumental fallback), `
    + `script.md and publish.md (TikTok Photo Mode caption, Facebook/Instagram photo caption ending in a question, 2-3 hashtags, AI label reminder). `
    + `Keep "background": "season" (channel background, no image generation) and leave "segments" empty. `
    + `Follow the series' series.md tone; read its catalog.md and ideas.md and the other posts so quotes don't repeat.\n`
    + (fromSongs ? SONG_RULES : "")
    + (about ? `Topic / idea from the owner: ${about}\n` : "Pick the topics yourself.\n");
  return createOrder({ template: "post", title: `โพสต์คำคม${fromSongs ? "จากเพลง" : ""} ${n} โพสต์ · ${series}` + (about ? ` · ${about.slice(0, 40)}` : ""),
    series, prompt, web: fromSongs });
}
