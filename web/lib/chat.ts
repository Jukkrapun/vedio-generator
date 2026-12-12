import "server-only";
import { promises as fs } from "node:fs";
import path from "node:path";
import { randomUUID } from "node:crypto";
import { ROOT } from "./repo";

// Files shared with ops/worker.py (chat_loop): chat.json + NNN-user.json are written here,
// NNN-reply.json by the worker, NNN-cancel asks the worker to stop that reply.
const CHATS = path.join(ROOT, ".ops", "chats");

export type ChatPart = { kind: "text" | "tool"; text: string };
export type ChatTurn = { n: number; text: string; at: string; reply: { status: "queued" | "running" | "done" | "failed"; parts: ChatPart[] } };
export type ChatSummary = { id: string; title: string; created: string; updated: string; busy: boolean };

const safe = (id: string) => { if (!/^[a-z0-9-]{8,64}$/.test(id)) throw new Error("chat not found"); return path.join(CHATS, id); };
const pad = (n: number) => String(n).padStart(3, "0");
async function readJson<T>(file: string): Promise<T | null> { try { return JSON.parse(await fs.readFile(file, "utf-8")) as T; } catch { return null; } }
async function writeJson(file: string, data: unknown) {
  await fs.mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.${Date.now()}.tmp`;
  await fs.writeFile(tmp, JSON.stringify(data, null, 2) + "\n", "utf-8");
  await fs.rename(tmp, file);
}

export async function getChat(id: string) {
  const dir = safe(id);
  const meta = await readJson<{ title: string; created: string }>(path.join(dir, "chat.json"));
  if (!meta) throw new Error("chat not found");
  const files = (await fs.readdir(dir)).filter(f => /^\d{3}-user\.json$/.test(f)).sort();
  const turns: ChatTurn[] = await Promise.all(files.map(async f => {
    const n = Number(f.slice(0, 3));
    const [user, reply] = await Promise.all([
      readJson<{ text: string; at: string }>(path.join(dir, f)),
      readJson<ChatTurn["reply"]>(path.join(dir, `${pad(n)}-reply.json`)),
    ]);
    return { n, text: user?.text ?? "", at: user?.at ?? "", reply: reply ?? { status: "queued", parts: [] } };
  }));
  return { id, ...meta, turns };
}

export async function listChats(): Promise<ChatSummary[]> {
  let ids: string[] = [];
  try { ids = await fs.readdir(CHATS); } catch { return []; }
  const all = await Promise.all(ids.map(async (id): Promise<ChatSummary | null> => {
    try {
      const [chat, stat] = await Promise.all([getChat(id), fs.stat(path.join(CHATS, id))]);
      const last = chat.turns.at(-1);
      return { id, title: chat.title, created: chat.created, updated: stat.mtime.toISOString(), busy: !!last && (last.reply.status === "queued" || last.reply.status === "running") };
    } catch { return null; /* skip broken */ }
  }));
  const out = all.filter((c): c is ChatSummary => !!c);
  return out.sort((a, b) => b.updated.localeCompare(a.updated));
}

export async function sendMessage(id: string | null, text: string) {
  text = text.trim();
  if (!text) throw new Error("พิมพ์ข้อความก่อน");
  if (text.length > 20000) throw new Error("ข้อความยาวเกินไป");
  if (!id) {
    id = randomUUID();
    await writeJson(path.join(safe(id), "chat.json"), { title: text.replace(/\s+/g, " ").slice(0, 60), created: new Date().toISOString() });
  }
  const chat = await getChat(id);
  const last = chat.turns.at(-1);
  if (last && (last.reply.status === "queued" || last.reply.status === "running")) throw new Error("รอคำตอบก่อนหน้าให้เสร็จก่อน");
  await writeJson(path.join(safe(id), `${pad((last?.n ?? 0) + 1)}-user.json`), { text, at: new Date().toISOString() });
  return { id };
}

export async function cancelChat(id: string) {
  const chat = await getChat(id);
  const last = chat.turns.at(-1);
  if (last) await fs.writeFile(path.join(safe(id), `${pad(last.n)}-cancel`), "");
  if (last && last.reply.status === "queued") await writeJson(path.join(safe(id), `${pad(last.n)}-reply.json`), { status: "failed", parts: [{ kind: "tool", text: "[ยกเลิกแล้ว]" }] });
  return { ok: true };
}

export async function deleteChat(id: string) {
  await fs.rm(safe(id), { recursive: true, force: true });
  return { ok: true };
}
