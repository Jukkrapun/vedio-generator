import "server-only";
import { appendFile } from "node:fs/promises";
import { existsSync } from "node:fs";
import path from "node:path";
import { ROOT, createJob, readJson, withLock, writeJson } from "./repo";

// Content Scout backlog (.ops/scout/ideas.json, written by tools/scout.py). The page "ไอเดีย" approves / rejects.
// Approving appends the idea to content/<series>/ideas.md, where script orders and Claude read the backlog.
export type IdeaStatus = "new" | "approved" | "rejected" | "used";
export type Idea = {
  id: string; series: string; kind: "new" | "remake"; title: string; angle: string; hooks: string[]; why: string;
  sources: { label: string; url: string }[]; scores: { fit: number; trend: number; fresh: number }; score: number;
  expires: string | null; status: IdeaStatus; created: string; mode: "daily" | "weekly" | "study"; note?: string; decided?: string;
};
export type SeriesProposal = { id: string; name: string; slug: string; concept: string; why: string; sample_episode: string; status: IdeaStatus; created: string; note?: string };
export type IdeasStore = { ideas: Idea[]; series_proposals: SeriesProposal[]; runs: { at: string; mode: string; added: number; summary: string }[] };

const FILE = path.join(ROOT, ".ops", "scout", "ideas.json");

export async function getIdeas(): Promise<IdeasStore> {
  return { ideas: [], series_proposals: [], runs: [], ...(await readJson<Partial<IdeasStore>>(FILE, {})) };
}

export async function decideIdea(id: string, status: IdeaStatus, note?: string) {
  if (!["approved", "rejected", "new"].includes(status)) throw new Error("bad status");
  return withLock(FILE, async () => {
    const store = await getIdeas();
    const idea = store.ideas.find(i => i.id === id);
    const proposal = store.series_proposals.find(p => p.id === id);
    const item = idea ?? proposal;
    if (!item) throw new Error("idea not found");
    const firstApproval = status === "approved" && item.status !== "approved";
    Object.assign(item, { status, note: note?.trim() || item.note, decided: new Date().toISOString() });
    await writeJson(FILE, store);
    if (idea && firstApproval) {
      const file = path.join(ROOT, "content", idea.series, "ideas.md");
      if (existsSync(path.dirname(file))) {
        const line = `\n- [scout ${idea.created.slice(0, 10)}] **${idea.title}** (${idea.kind === "remake" ? "ภาค 2 / remake" : "ใหม่"}) — ${idea.angle}`
          + (idea.hooks?.length ? ` · hook: "${idea.hooks[0]}"` : "") + (idea.note ? ` · โน้ต: ${idea.note}` : "") + "\n";
        await appendFile(file, line, "utf-8");
      }
    }
    return item;
  });
}

export async function runScout(mode: "daily" | "weekly") {
  return createJob("scout", { mode });
}
