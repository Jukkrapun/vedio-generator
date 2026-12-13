import "server-only";
import { promises as fs } from "node:fs";
import path from "node:path";
import { ROOT } from "./repo";

// External services the channel uses. Checks run on the server with the keys from .env;
// keys never leave the server and are never shown. Results cached for 5 minutes.
export type ServiceState = "ok" | "warn" | "off" | "manual";
export type Service = { id: string; group?: string; name: string; use: string; where: string; state: ServiceState; detail: string; facts: { label: string; value: string }[]; link?: string };

const env = (k: string) => (process.env[k] ?? "").trim();
async function getJson(url: string, headers: Record<string, string> = {}) {
  const res = await fetch(url, { headers, cache: "no-store", signal: AbortSignal.timeout(8000) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(String(data?.error?.message ?? data?.detail?.message ?? data?.detail ?? `HTTP ${res.status}`).slice(0, 160));
  return data;
}
const fmt = (n: number) => n.toLocaleString("th-TH");
const thaiDate = (unix: number) => new Date(unix * 1000).toLocaleString("th-TH", { timeZone: "Asia/Bangkok", dateStyle: "medium", timeStyle: "short" });

async function elevenlabs(): Promise<Service> {
  const base = { id: "elevenlabs", name: "ElevenLabs", use: "เสียงพากย์ (TTS) และจับเวลาคำของซับ", where: "tts.py · ขั้นเสียง", link: "https://elevenlabs.io/app/subscription" };
  if (!env("ELEVENLABS_API_KEY")) return { ...base, state: "off", detail: "ยังไม่ได้ใส่ ELEVENLABS_API_KEY", facts: [] };
  try {
    const s = await getJson("https://api.elevenlabs.io/v1/user/subscription", { "xi-api-key": env("ELEVENLABS_API_KEY") });
    const used = s.character_count ?? 0, limit = s.character_limit ?? 0, left = limit - used;
    return { ...base, state: left < limit * 0.1 ? "warn" : "ok", detail: `แผน ${s.tier ?? "?"}`, facts: [
      { label: "ใช้ไป", value: `${fmt(used)} / ${fmt(limit)} ตัวอักษร (${limit ? Math.round(used / limit * 100) : 0}%)` },
      { label: "เหลือ", value: fmt(left) },
      ...(s.next_character_count_reset_unix ? [{ label: "รีเซ็ต", value: thaiDate(s.next_character_count_reset_unix) }] : []),
    ] };
  } catch (e) { return { ...base, state: "warn", detail: "เชื่อมต่อไม่ได้: " + (e as Error).message, facts: [] }; }
}

async function facebook(): Promise<Service> {
  const base = { id: "facebook", name: "Facebook Page", use: "ตั้งเวลาโพสต์ Reels ปก และเช็คว่าโพสต์ขึ้นจริง", where: "publish_fb.py · ปุ่มตั้งเวลา FB", link: "https://business.facebook.com/" };
  if (!env("FB_PAGE_TOKEN") || !env("FB_PAGE_ID")) return { ...base, state: "off", detail: "ยังไม่ได้ใส่ FB_PAGE_ID / FB_PAGE_TOKEN", facts: [] };
  try {
    const page = await getJson(`https://graph.facebook.com/v21.0/${env("FB_PAGE_ID")}?fields=name,followers_count&access_token=${encodeURIComponent(env("FB_PAGE_TOKEN"))}`);
    return { ...base, state: "ok", detail: `เพจ ${page.name}`, facts: [
      ...(page.followers_count !== undefined ? [{ label: "ผู้ติดตาม", value: fmt(page.followers_count) }] : []),
      { label: "ป้าย AI", value: "ใส่อัตโนมัติผ่าน Meta Business Suite (ดูการ์ดถัดไป)" },
    ] };
  } catch (e) { return { ...base, state: "warn", detail: "token ใช้ไม่ได้: " + (e as Error).message, facts: [] }; }
}

async function vast(): Promise<Service> {
  const base = { id: "vast", name: "vast.ai", use: "เช่า GPU ทำ lip-sync (MuseTalk / InfiniteTalk)", where: "musetalk_vast.py · video mode (หยุดใช้แล้ว)", link: "https://cloud.vast.ai/billing/" };
  if (!env("VAST_API_KEY")) return { ...base, state: "off", detail: "ยังไม่ได้ใส่ VAST_API_KEY", facts: [] };
  try {
    const u = await getJson("https://console.vast.ai/api/v0/users/current/", { Authorization: `Bearer ${env("VAST_API_KEY")}` });
    const credit = Number(u.credit ?? u.balance ?? 0);
    return { ...base, state: credit < 1 ? "warn" : "ok", detail: "video mode หยุดไว้ตั้งแต่ 2026-11-27 ไม่มีงานไหนเรียกใช้", facts: [{ label: "เครดิต", value: `$${credit.toFixed(2)}` }] };
  } catch (e) { return { ...base, state: "warn", detail: "เชื่อมต่อไม่ได้: " + (e as Error).message, facts: [] }; }
}

function fal(): Service {
  const on = !!env("FAL_KEY");
  return { id: "fal", name: "fal.ai", use: "lip-sync แบบจ่ายต่อครั้ง (sync-2, LatentSync)", where: "lipsync.py · video mode (หยุดใช้แล้ว)", link: "https://fal.ai/dashboard/billing",
    state: on ? "ok" : "off", detail: on ? "มี FAL_KEY แล้ว (fal ไม่มี API ดูยอดเงิน ดูที่เว็บ)" : "ยังไม่ได้ใส่ FAL_KEY", facts: [] };
}

type WorkerFile = { ts?: number; kind?: string; claude?: boolean; codex?: boolean; accounts?: { dir: string; email: string; plan: string }[]; account?: string };
async function workerServices(): Promise<Service[]> {
  let w: WorkerFile = {};
  try { w = JSON.parse(await fs.readFile(path.join(ROOT, ".ops", "worker.json"), "utf-8")); } catch { /* no worker */ }
  const online = Date.now() / 1000 - (w.ts ?? 0) < 30;
  const where = online ? `worker บน${w.kind === "host" ? "เครื่อง" : " Docker"}` : "worker ไม่ได้เปิด";
  const acc = w.accounts?.find(a => a.dir === (w.account ?? ""));
  return [
    { id: "claude", name: "Claude (Claude Code)", use: "เขียนบท แก้บท แปล prompt และแชท", where: "claude -p ใน worker", link: "https://claude.ai/settings/usage",
      state: !online ? "warn" : w.claude ? "ok" : "off", detail: !online || w.claude ? where : "worker นี้ไม่มี claude CLI (Docker) ต้องเปิด worker บนเครื่อง",
      facts: [...(acc ? [{ label: "บัญชีที่ใช้", value: `${acc.email} (${acc.plan})` }] : []), ...(w.accounts?.length ? [{ label: "ล็อกอินไว้", value: `${w.accounts.length} บัญชี` }] : [])] },
    { id: "codex", name: "Codex (ChatGPT)", use: "สร้างภาพของแต่ละช่วง", where: "images.py ใน worker", link: "https://chatgpt.com/codex/settings/usage",
      state: !online ? "warn" : w.codex ? "ok" : "off", detail: !online ? where : w.codex ? `${where} · ใช้โควตา ChatGPT` : "worker นี้ไม่มี codex CLI ต้องเปิด worker บนเครื่อง", facts: [] },
  ];
}

async function telegram(): Promise<Service> {
  const base = { id: "telegram", name: "Telegram Bot", use: "แจ้งเตือนงานล้มเหลว สรุปโพสต์อัตโนมัติรายวัน คลิปใหม่รอตรวจ และสรุปไอเดียรายสัปดาห์", where: "notify.py · worker" };
  if (!env("TELEGRAM_BOT_TOKEN") || !env("TELEGRAM_CHAT_ID")) return { ...base, state: "off", detail: "ยังไม่ได้ตั้งค่า (รัน notify.py --setup)", facts: [] };
  try {
    const me = await getJson(`https://api.telegram.org/bot${env("TELEGRAM_BOT_TOKEN")}/getMe`);
    return { ...base, state: "ok", detail: `บอท @${me.result?.username ?? "?"}`, facts: [] };
  } catch (e) { return { ...base, state: "warn", detail: "เชื่อมต่อไม่ได้: " + (e as Error).message.replace(env("TELEGRAM_BOT_TOKEN"), "***"), facts: [] }; }
}

async function browserProfile(name: string) {
  try { return (await fs.readdir(path.join(ROOT, ".ops", "browser", name))).length > 0; } catch { return false; }
}
async function browserServices(): Promise<Service[]> {
  const [yt, tt, fb] = await Promise.all([browserProfile("youtube"), browserProfile("tiktok"), browserProfile("facebook")]);
  const st = (on: boolean) => (on ? "ok" : "off") as ServiceState;
  return [
    { id: "youtube", name: "YouTube Studio", use: "อัปโหลด + ตั้งเวลา Shorts และคลิปยาว (ปก, playlist, ป้าย AI)", where: "publish_yt.py · Chrome บนเครื่อง (worker บนเครื่องเท่านั้น)", link: "https://studio.youtube.com/", state: st(yt),
      detail: yt ? "ล็อกอิน Chrome ไว้แล้ว · ใช้ระหว่างรอ API audit" : "ยังไม่ได้ล็อกอิน (publish_yt.py --login)", facts: [] },
    { id: "tiktok", name: "TikTok Studio", use: "อัปโหลด + ตั้งเวลาคลิป ปก และสวิตช์ AI-generated", where: "publish_tt.py · Chrome บนเครื่อง", link: "https://www.tiktok.com/tiktokstudio", state: st(tt),
      detail: tt ? "ล็อกอิน Chrome ไว้แล้ว · ใช้ระหว่างรอ app audit" : "ยังไม่ได้ล็อกอิน", facts: [] },
    { id: "fb_suite", name: "Meta Business Suite", use: "ใส่ป้าย AI ให้ Reels ที่ตั้งเวลาไว้ (API ทำไม่ได้)", where: "fb_suite.py · Chrome บนเครื่อง", link: "https://business.facebook.com/", state: st(fb),
      detail: fb ? "ล็อกอิน Chrome ไว้แล้ว" : "ยังไม่ได้ล็อกอิน", facts: [] },
    { id: "youtube_api", name: "YouTube Data API", use: "ดึงยอดวิว/ไลก์/คอมเมนต์ และหา playlist ของคลิปยาว", where: "scout_sources.py · publish_yt.py --long", link: "https://console.cloud.google.com/apis/dashboard",
      state: env("YOUTUBE_API_KEY") ? "ok" : "off", detail: env("YOUTUBE_API_KEY") ? "มี YOUTUBE_API_KEY แล้ว (อ่านอย่างเดียว)" : "ยังไม่ได้ใส่ YOUTUBE_API_KEY", facts: [] },
  ];
}

const fixed: Service[] = [
  { id: "scout", name: "แหล่งเทรนด์ (Content Scout)", use: "หาไอเดียทุกวัน: Google Trends TH, เทรนด์ X (trends24), Pantip, TikTok Creative Center, ปฏิทินไทย", where: "scout_sources.py · job scout 03:00 ทุกวัน", state: "ok", detail: "เว็บสาธารณะ ไม่ต้องใช้ key · ผลดูที่เมนู \"ไอเดีย\"", facts: [] },
  { id: "hyperframes", name: "HyperFrames", use: "ซับแบบเคลื่อนไหว ฝุ่น vignette และ end card (เลือกเปิดรายตอน)", where: "overlay_hf.py · npx บนเครื่อง (Node + Chrome)", state: "ok", detail: "ฟรี รันในเครื่อง · เปิดด้วย \"overlay\": \"hyperframes\"", facts: [] },
  { id: "edge", name: "Edge TTS (Microsoft)", use: "เสียงพากย์ฟรี และสำรองเมื่อเครดิต ElevenLabs หมด", where: "tts.py", state: "ok", detail: "ฟรี ไม่ต้องใช้ key", facts: [] },
  { id: "whisper", name: "Whisper (faster-whisper)", use: "ถอดเสียงพูดจากคลิปเป็นข้อความ (speech-to-text) เช่นฟังว่าคลิปทดสอบพูดอะไร", where: "transcribe.py บนเครื่อง (CPU)", state: "ok", detail: "รันในเครื่อง ไม่มีค่าใช้จ่าย · โมเดล large-v3-turbo · สั่งจากเทอร์มินัล ยังไม่มีปุ่มในเว็บ", facts: [] },
  { id: "depth", name: "Depth Anything V2", use: "แผนที่ความลึกสำหรับ parallax", where: "parallax.py บนเครื่อง (CPU)", state: "ok", detail: "รันในเครื่อง ไม่มีค่าใช้จ่าย", facts: [] },
];

// category of each service; the page shows the groups top to bottom in GROUPS order
const GROUP: Record<string, string> = {"claude": "ai", "codex": "ai", "elevenlabs": "voice", "edge": "voice", "whisper": "voice", "depth": "motion", "fal": "motion", "vast": "motion", "facebook": "publish", "youtube": "publish", "tiktok": "publish", "fb_suite": "publish", "hyperframes": "motion", "telegram": "notify", "youtube_api": "research", "scout": "research"};

let cache: { at: number; data: Service[] } | null = null;
export async function listServices(force = false): Promise<{ checkedAt: string; services: Service[] }> {
  if (force || !cache || Date.now() - cache.at > 5 * 60_000) {
    const [eleven, fb, vastai, worker, tg, browser] = await Promise.all([elevenlabs(), facebook(), vast(), workerServices(), telegram(), browserServices()]);
    const all = [...worker, eleven, fb, ...browser, tg, fal(), vastai, ...fixed];
    cache = { at: Date.now(), data: all.map(x => ({ ...x, group: GROUP[x.id] ?? "other" })) };
  }
  return { checkedAt: new Date(cache.at).toISOString(), services: cache.data };
}
