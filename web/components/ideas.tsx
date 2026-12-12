"use client";
import { useState } from "react";
import { ExternalLink, Lightbulb, RotateCcw, Search, Sparkles, ThumbsDown, ThumbsUp } from "lucide-react";
import { toast } from "sonner";
import type { Idea, IdeasStore, IdeaStatus, SeriesProposal } from "@/lib/ideas";
import { thaiShortDate } from "@/lib/time";
import { api, fail } from "./ops-provider";
import { Empty, SeriesChip } from "./common";
import { Button } from "./ui/button";
import { Badge, Card } from "./ui/card";

type Tab = "new" | "approved" | "rejected";
const tabs: { id: Tab; text: string }[] = [{ id: "new", text: "รอตัดสินใจ" }, { id: "approved", text: "อนุมัติแล้ว" }, { id: "rejected", text: "ทิ้งแล้ว" }];

/** Content Scout backlog: approve 👍 (goes to the series' ideas.md) or drop 👎; the scout learns from both. */
export function IdeasScreen({ initial }: { initial: IdeasStore }) {
  const [store, setStore] = useState(initial);
  const [tab, setTab] = useState<Tab>("new");
  const [series, setSeries] = useState("");
  const [running, setRunning] = useState(false);
  const all = store.ideas.filter(i => (tab === "approved" ? i.status === "approved" || i.status === "used" : i.status === tab));
  const shown = all.filter(i => !series || i.series === series).sort((a, b) => tab === "new" ? b.score - a.score : (b.decided ?? "").localeCompare(a.decided ?? ""));
  const seriesList = [...new Set(store.ideas.map(i => i.series))].sort();
  const proposals = store.series_proposals.filter(p => p.status === "new");
  const last = store.runs.at(-1);

  async function decide(id: string, status: IdeaStatus, note?: string) {
    await api("/api/ideas", { method: "PATCH", json: { id, status, note } }).catch(fail);
    setStore(s => ({ ...s, ideas: s.ideas.map(i => i.id === id ? { ...i, status, note: note || i.note, decided: new Date().toISOString() } : i),
      series_proposals: s.series_proposals.map(p => p.id === id ? { ...p, status, note: note || p.note } : p) }));
    toast.success(status === "approved" ? "อนุมัติแล้ว · เพิ่มลง ideas.md ของซีรีส์" : status === "rejected" ? "ทิ้งแล้ว · Scout จะจำไว้" : "ย้ายกลับไปรอตัดสินใจ");
  }
  async function run(mode: "daily" | "weekly") {
    setRunning(true);
    try {
      await api("/api/ideas", { method: "POST", json: { mode } }).catch(fail);
      toast.success("สั่ง Scout แล้ว · ดูความคืบหน้าที่หน้างาน (" + (mode === "weekly" ? "10-20" : "3-8") + " นาที) แล้วรีเฟรชหน้านี้");
    } finally { setRunning(false); }
  }

  return <>
    <header className="page-heading"><div><p className="date-label"><Lightbulb size={16} />Content Scout</p><h1>ไอเดีย</h1>
      <p className="small muted">Scout หาเรื่องใหม่ทุกคืน 03:00 (วันจันทร์ = รอบใหญ่ + สรุปเข้า Telegram) จาก Pantip เทรนด์ ปฏิทิน และยอด/คอมเมนต์ของช่องเรา · 👍 = เข้า ideas.md ของซีรีส์ · 👎 = Scout เรียนรู้ว่าไม่ชอบ</p></div>
      <div className="autopost-row"><Button variant="outline" pending={running} onClick={() => void run("daily")}><Search size={15} /> หาไอเดียตอนนี้</Button>
        <Button variant="ghost" pending={running} onClick={() => void run("weekly")}><Sparkles size={15} /> รอบใหญ่</Button></div>
    </header>
    {last && <Card className="autopost-card"><p className="small muted">รอบล่าสุด {thaiShortDate(last.at.slice(0, 10))} {last.at.slice(11, 16)} · {last.mode === "weekly" ? "รอบใหญ่" : "รายวัน"} · ไอเดียใหม่ {last.added} ข้อ</p>{last.summary && <p>{last.summary}</p>}</Card>}

    {proposals.length > 0 && <section className="schedule-section"><h2>ข้อเสนอซีรีส์ใหม่</h2>
      {proposals.map(p => <ProposalCard key={p.id} proposal={p} decide={decide} />)}</section>}

    <div className="segmented platform-tabs" role="tablist">{tabs.map(t => <button key={t.id} role="tab" aria-pressed={tab === t.id} onClick={() => setTab(t.id)}>
      {t.text} <span className="tab-count">{store.ideas.filter(i => t.id === "approved" ? i.status === "approved" || i.status === "used" : i.status === t.id).length}</span></button>)}</div>
    <div className="segmented" role="tablist"><button aria-pressed={!series} onClick={() => setSeries("")}>ทุกซีรีส์</button>
      {seriesList.map(s => <button key={s} aria-pressed={series === s} onClick={() => setSeries(s)}><SeriesChip series={s} /></button>)}</div>
    <section className="idea-list">{shown.length ? shown.map(i => <IdeaCard key={i.id} idea={i} decide={decide} />)
      : <Empty>{tab === "new" ? "ยังไม่มีไอเดียรอตัดสินใจ · กด หาไอเดียตอนนี้" : "ยังไม่มีรายการ"}</Empty>}</section>
  </>;
}

function IdeaCard({ idea, decide }: { idea: Idea; decide: (id: string, s: IdeaStatus, note?: string) => Promise<void> }) {
  const [note, setNote] = useState(idea.note ?? "");
  const expired = idea.expires && idea.expires < new Date().toISOString().slice(0, 10);
  return <Card className="idea-card">
    <div className="slot-top"><SeriesChip series={idea.series} />{idea.kind === "remake" && <Badge className="scheduled">ภาค 2</Badge>}
      {idea.expires && <Badge className={expired ? "missing" : ""}>ใช้ก่อน {thaiShortDate(idea.expires)}</Badge>}
      <span className="idea-score" title={`ตรงช่อง ${idea.scores.fit} · กระแส ${idea.scores.trend} · สด ${idea.scores.fresh}`}>{idea.score}</span></div>
    <h3>{idea.title}</h3>
    <p>{idea.angle}</p>
    {idea.hooks?.length > 0 && <ul className="idea-hooks">{idea.hooks.map(h => <li key={h}>“{h}”</li>)}</ul>}
    <p className="small muted">{idea.why}</p>
    {idea.sources?.length > 0 && <p className="small idea-sources">{idea.sources.map((s, n) => s.url
      ? <a key={n} href={s.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> {s.label}</a> : <span key={n}>{s.label}</span>)}</p>}
    <div className="slot-actions">
      {idea.status === "new" ? <>
        <input className="idea-note" placeholder="โน้ต / มุมที่อยากปรับ (ไม่บังคับ)" value={note} onChange={e => setNote(e.target.value)} />
        <Button onClick={() => void decide(idea.id, "approved", note)}><ThumbsUp size={15} /> ใช้</Button>
        <Button variant="outline" onClick={() => void decide(idea.id, "rejected", note)}><ThumbsDown size={15} /> ทิ้ง</Button>
      </> : <>
        {idea.note && <span className="small muted">โน้ต: {idea.note}</span>}
        {idea.status !== "used" && <Button variant="ghost" onClick={() => void decide(idea.id, "new")}><RotateCcw size={15} /> ย้ายกลับ</Button>}
      </>}
    </div>
  </Card>;
}

function ProposalCard({ proposal, decide }: { proposal: SeriesProposal; decide: (id: string, s: IdeaStatus, note?: string) => Promise<void> }) {
  return <Card className="idea-card">
    <h3><Sparkles size={16} /> {proposal.name} <span className="small muted">({proposal.slug})</span></h3>
    <p>{proposal.concept}</p><p className="small muted">{proposal.why}</p>
    <pre className="idea-sample">{proposal.sample_episode}</pre>
    <div className="slot-actions"><Button onClick={() => void decide(proposal.id, "approved")}><ThumbsUp size={15} /> น่าลอง (คุยต่อในแชท)</Button>
      <Button variant="outline" onClick={() => void decide(proposal.id, "rejected")}><ThumbsDown size={15} /> ไม่เอา</Button></div>
  </Card>;
}
