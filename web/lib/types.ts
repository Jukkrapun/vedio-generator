export const platforms = ["tiktok", "youtube", "facebook", "youtube_long"] as const;
export type Platform = typeof platforms[number];
export type Mode = "image" | "video" | "story" | "post";
export type EpisodeStatus = "draft" | "rendered" | "posted";
/** where a post can be logged: the clip platforms + instagram (quote posts only) */
export type PostedOn = Platform | "instagram";
export type Post = { platform: PostedOn; date: string; time: string; url: string; views: number; likes: number; saves: number; video_id?: string; source?: "web" | "publish_fb" | "publish_yt" | "publish_tt"; version?: string; verified?: "live" | "missing"; checked_at?: string };
export type Version = { id: string; number: number; mode: Mode; variant: string; source: string; rendered_at: string; duration: number | null; lines: string[]; videoUrl: string; posterUrl: string };
export const stages = ["script", "images", "voice", "render"] as const;
export type Stage = typeof stages[number] | "done" | "dropped";
export type Review = { stage: Stage; order?: string; /** Claude session that wrote/revised the script (ops/worker.py resumes it) */ session?: string };
export type Episode = { review: Review | null; id: string; series: string; slug: string; title: string; tags: string[]; mode: Mode; status: EpisodeStatus; videoUrl: string | null; posterUrl: string | null; posts: Post[]; versions: Version[]; selectedVersion: string | null; pinnedVersion: string | null };
export type Segment = { id: string; text: string; cards: string[]; image: string; image_prompt: string; image_prompt_th: string; audio: string | null; skip?: boolean };
export type SubtitlePosition = "center" | "lower";
export type QaRow = { area: string; rule: string; status: "ok" | "warn" | "bad"; detail: string; segment?: string; fix?: string; source?: string };
export type QaResult = { at: string; video: string; score: number | null; summary: string; bad: number; warn: number; verdict: "ok" | "warn" | "bad"; rows: QaRow[]; regen: { segment: string; reason: string; prompt_hint: string }[]; error?: string };
export type Precheck = { at: string; stage: "script" | "images"; rows: QaRow[]; bad: number; warn: number };
export type EpisodeDetail = Episode & { qa?: QaResult | null; precheck?: { script: Precheck | null; images: Precheck | null }; segments: Segment[]; script: string; publish: string;
  /** "subtitles" in episode.json (null = renderer default: lower for host video, center otherwise) */
  subtitles: SubtitlePosition | null; subtitlesDefault: SubtitlePosition;
  /** story mode: languages written in episode.json, and the subset to voice + render (episode.json "render_languages") */
  languages: string[]; renderLanguages: string[] };
export type Order = { id: string; template: string; title: string; series: string; prompt: string; created_at: string; job_id: string; episodes: string[] };
export type Schedule = { timezone: "Asia/Bangkok"; slots: Record<Platform, string[]>; main_slot: string; test_until: string };
export type Slot = { platform: Platform; time: string; state: "posted" | "due" | "upcoming" | "empty"; episode: Episode | null; post?: Post };
export type Summary = { platform: Platform; posted: number; total: number; left: number; days: number };
export type Today = { date: string; time: string; slots: Slot[]; summary: Summary[] };
export type JobType = "new_episode" | "produce" | "catalog" | "publish_fb" | "publish_yt" | "publish_tt" | "verify_posts" | "doctor" | "scout" | "competitor" | "qa" | "precheck" | "poster" | "claude" | "revise" | "images" | "regen_image" | "voice" | "regen_voice" | "render" | "voice_samples";
export type ClaudeAccount = { dir: string; email: string; plan: string };
export type WorkerInfo = { kind: "host" | "docker"; claude: boolean; codex: boolean; online: boolean; accounts: ClaudeAccount[]; account: string | null } | null;
/** mode "post": single quote image output/<series>/<slug>-post.png (tools/render_post.py) */
export type MusicPick = { song: string; part: string; why: string };
export type QuotePost = { id: string; series: string; slug: string; title: string; tags: string[]; review: Review | null; posts: Post[];
  quote: string[]; signature: string; background: string; musicMood: string; music: MusicPick[]; imageUrl: string | null; publish: string;
  /** ready-to-paste captions = the first code block under the TikTok / Facebook headings of publish.md */
  captions: Partial<Record<"tiktok" | "facebook" | "instagram", string>> };
/** Quote-post slots (schedule.json "post_slots") and today's plan for them */
export type PostPlatform = "tiktok" | "facebook" | "instagram";
export const postPlatforms: PostPlatform[] = ["tiktok", "facebook", "instagram"];
export type PostSlotPlan = { platform: PostPlatform; time: string; state: "posted" | "due" | "upcoming" | "empty"; post: QuotePost | null; file: string | null };
export type PostPlan = { date: string; time: string; slots: Record<PostPlatform, string[]>; plan: PostSlotPlan[]; ready: number;
  /** ids of approved posts not yet on each platform (for "เปลี่ยนโพสต์") */
  choices: Record<PostPlatform, string[]> };
export type Job = { id: string; type: JobType; args: Record<string, string | boolean>; status: "queued" | "running" | "done" | "failed"; created_at: string; started_at: string | null; finished_at: string | null; exit_code: number | null; episodeId?: string; log: string[] };
