"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertTriangle, ArrowLeft, Sparkles, CalendarDays, Check, Clock, Copy, Download, ImageIcon, Music, Plus, RefreshCw, Save, Send, Trash2, Undo2 } from "lucide-react";
import Markdown from "react-markdown";
import { toast } from "sonner";
import { thaiDate } from "@/lib/time";
import { postPlatforms, type PostPlan, type PostPlatform, type PostSlotPlan, type QuotePost } from "@/lib/types";
import { Empty, JobBadge, PlatformBadge, SeriesChip, seriesLabel } from "./common";
import { useOps } from "./ops-provider";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

const stageText: Record<string, string> = { script: "รอตรวจข้อความ", images: "รอตรวจข้อความ", voice: "รอตรวจข้อความ", render: "รอตรวจภาพ", done: "พร้อมลง", dropped: "ไม่ใช้" };
const stageOf = (p: QuotePost) => p.review?.stage ?? (p.imageUrl ? "done" : "script");
const shortName: Record<PostPlatform, string> = { tiktok: "TikTok", facebook: "Facebook", instagram: "Instagram" };

async function call(url: string, method: string, body: unknown) {
  const res = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error ?? "ไม่สำเร็จ");
  return data;
}
const fail = (error: unknown) => toast.error(error instanceof Error ? error.message : "ไม่สำเร็จ");

function NewPosts({ series }: { series: string[] }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [pick, setPick] = useState(series[0] ?? "");
  const [count, setCount] = useState(3);
  const [topic, setTopic] = useState("");
  const [songs, setSongs] = useState(false);
  const [busy, setBusy] = useState(false);
  async function submit() {
    setBusy(true);
    try {
      const order = await call("/api/posts", "POST", { series: pick, count, topic, songs });
      toast.success("ส่งให้ Claude เขียนโพสต์แล้ว");
      router.push("/orders/" + order.id);
    } catch (error) { fail(error); } finally { setBusy(false); }
  }
  if (!open) return <Button onClick={() => setOpen(true)}><Plus size={16} /> สร้างโพสต์ใหม่</Button>;
  return <Card className="section-card stack">
    <h3>สร้างโพสต์คำคมใหม่</h3>
    <label>ซีรีส์<select value={pick} onChange={e => setPick(e.target.value)}>{series.map(s => <option key={s} value={s}>{seriesLabel(s)}</option>)}</select></label>
    <label>จำนวน<select value={count} onChange={e => setCount(Number(e.target.value))}>{[1, 2, 3, 4, 5].map(n => <option key={n} value={n}>{n} โพสต์</option>)}</select></label>
    <label>หัวข้อ / คำคมที่อยากได้ <span className="small muted">(ว่างไว้ = ให้ Claude คิดเอง)</span>
      <textarea rows={3} value={topic} onChange={e => setTopic(e.target.value)} placeholder="เช่น คิดถึงแต่ไม่ทัก, เหนื่อยงานวันศุกร์" /></label>
    <SongToggle value={songs} onChange={setSongs} />
    <p className="small muted">ใช้พื้นหลังประจำฤดูของช่อง ไม่ต้องสร้างภาพด้วย Codex · Claude เขียนคำคม + เพลงแนะนำ + caption แล้วรอคุณตรวจ</p>
    <div className="row"><Button onClick={submit} disabled={busy || !pick}><Send size={16} /> {busy ? "กำลังส่ง…" : "ให้ Claude เขียน"}</Button>
      <Button variant="ghost" onClick={() => setOpen(false)}>ยกเลิก</Button></div>
  </Card>;
}

const slotState: Record<PostSlotPlan["state"], string> = { posted: "ลงแล้ว", due: "ถึงเวลาแล้ว", upcoming: "รอเวลา", empty: "ไม่มีโพสต์พร้อมลง" };
const platformText: Record<PostPlatform, string> = { tiktok: "TikTok (Photo Mode)", facebook: "Facebook (ภาพ + เพลง)", instagram: "Instagram (ภาพ + เพลง)" };

function copy(text: string) {
  // navigator.clipboard only exists on https/localhost; the phone opens http://<lan-ip>:3800 -> execCommand fallback
  const fallback = () => {
    const area = document.createElement("textarea");
    area.value = text; area.setAttribute("readonly", ""); area.style.position = "fixed"; area.style.opacity = "0";
    document.body.appendChild(area); area.select(); area.setSelectionRange(0, text.length);
    const ok = document.execCommand("copy");
    area.remove();
    if (ok) toast.success("คัดลอกแล้ว"); else toast.error("คัดลอกไม่ได้");
  };
  if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(() => toast.success("คัดลอกแล้ว"), fallback);
  else fallback();
}

function PostSchedule({ initial, items }: { initial: PostPlan; items: QuotePost[] }) {
  const [plan, setPlan] = useState(initial);
  const [tab, setTab] = useState<PostPlatform>("tiktok");
  const shownSlots = plan.plan.filter(s => s.platform === tab);
  const byId = new Map(items.map(p => [p.id, p]));
  const [editing, setEditing] = useState(false);
  const [times, setTimes] = useState(Object.fromEntries(postPlatforms.map(p => [p, (initial.slots[p] ?? []).join(", ")])) as Record<PostPlatform, string>);
  useEffect(() => setPlan(initial), [initial]);
  async function save() {
    try {
      const split = (s: string) => s.split(/[,\s]+/).filter(Boolean);
      setPlan(await call("/api/posts/slots", "PUT", Object.fromEntries(postPlatforms.map(p => [p, split(times[p])]))));
      setEditing(false); toast.success("บันทึกเวลาแล้ว");
    } catch (error) { fail(error); }
  }
  return <Card className="section-card stack">
    <div className="row"><h3><CalendarDays size={16} /> ตารางลงโพสต์วันนี้ · {thaiDate(plan.date)}</h3>
      <Button variant="ghost"onClick={() => setEditing(!editing)}><Clock size={15} /> ตั้งเวลา</Button></div>
    <p className="small muted">โพสต์พร้อมลง (ยังไม่เคยลง) เหลือ {plan.ready} โพสต์ · เวลาไทย</p>
    {editing && <div className="stack">
      {postPlatforms.map(p => <label key={p}>{platformText[p]} <span className="small muted">(คั่นด้วย , เช่น 12:30, 18:00)</span>
        <input value={times[p]} onChange={e => setTimes({ ...times, [p]: e.target.value })} /></label>)}
      <Button onClick={save}><Save size={16} /> บันทึกเวลา</Button>
    </div>}
    <div className="row" role="tablist">{postPlatforms.map(p => <Button key={p} role="tab" aria-selected={tab === p}
      variant={tab === p ? "default" : "outline"} onClick={() => setTab(p)}>{shortName[p]} ({plan.plan.filter(s => s.platform === p && s.state === "posted").length}/{(plan.slots[p] ?? []).length})</Button>)}</div>
    {!shownSlots.length && <Empty>ยังไม่ได้ตั้งเวลาลงโพสต์ของแพลตฟอร์มนี้</Empty>}
    {shownSlots.map(slot => <SlotCard key={slot.platform + slot.time} slot={slot} choices={(plan.choices[slot.platform] ?? []).map(id => byId.get(id)!).filter(Boolean)} onPlan={setPlan} />)}
  </Card>;
}

function SlotCard({ slot, choices, onPlan }: { slot: PostSlotPlan; choices: QuotePost[]; onPlan: (plan: PostPlan) => void }) {
  const router = useRouter();
  const [picking, setPicking] = useState(false);
  const [url, setUrl] = useState("");
  const post = slot.post;
  const caption = post?.captions[slot.platform];
  const pick = async (id: string | null) => {
    try { onPlan(await call("/api/posts/slots", "POST", { platform: slot.platform, time: slot.time, id })); setPicking(false); } catch (error) { fail(error); }
  };
  async function posted() {
    if (!post) return;
    try {
      await call(`/api/episodes/${post.series}/${post.slug}/posts`, "POST", { op: "add", post: { platform: slot.platform, date: bangkokToday(), time: slot.time, url } });
      toast.success("บันทึกว่าลงแล้ว"); setUrl(""); router.refresh();
    } catch (error) { fail(error); }
  }
  return <div className={"post-slot-card post-slot-" + slot.state}>
    <div className="row"><strong className="post-slot-time">{slot.time}</strong><span>{platformText[slot.platform]}</span><span className={"small post-state-" + slot.state}>{slotState[slot.state]}</span></div>
    {!post ? <p className="small muted">ไม่มีโพสต์ที่อนุมัติแล้วและยังไม่เคยลงใน {shortName[slot.platform]}</p> : <>
      <p className="post-slot-quote">{post.quote.join(" ")}</p>
      <div className="row small"><SeriesChip series={post.series} /><Link href={`/posts/${post.series}/${post.slug}`} className="muted">{post.slug}</Link></div>
      {slot.file && <div className="row"><code className="post-file">{slot.file}</code>
        <Button variant="ghost" size="icon" aria-label="คัดลอกที่อยู่ไฟล์" title="คัดลอกที่อยู่ไฟล์" onClick={() => copy(slot.file!)}><Copy size={15} /></Button>
        {post.imageUrl && <a className="button button-ghost icon-button" href={post.imageUrl} download={post.slug + "-post.png"} aria-label="ดาวน์โหลดภาพ" title="ดาวน์โหลดภาพ"><Download size={15} /></a>}</div>}
      <div className="post-caption">
        <div className="row"><strong className="small">Caption</strong>
          {caption && <Button variant="outline" onClick={() => copy(caption)}><Copy size={15} /> Copy caption</Button>}</div>
        {caption ? <pre>{caption}</pre> : <p className="small muted">ไม่พบ caption ใน publish.md</p>}
      </div>
      {!!post.music.length && <div className="small"><strong><Music size={13} /> เพลง (เลือกในแอป)</strong>
        <ol>{post.music.map((m, i) => <li key={i}>{m.song}{m.part && " · " + m.part}
          <Button variant="ghost" size="icon" aria-label={"คัดลอกชื่อเพลง " + m.song} onClick={() => copy(m.song)}><Copy size={13} /></Button></li>)}</ol></div>}
      <p className="small muted">อย่าลืมเปิดป้าย AI ({slot.platform === "tiktok" ? "AI-generated content" : "AI info ของ Meta"})</p>
      {slot.state !== "posted" && <div className="stack">
        <input value={url} onChange={e => setUrl(e.target.value)} placeholder="ลิงก์โพสต์ https://… (ใส่หลังลงแล้ว)" />
        <div className="row">
          <Button onClick={posted} disabled={!url}><Check size={16} /> ลงแล้ว</Button>
          <Button variant="outline" onClick={() => setPicking(!picking)}><RefreshCw size={15} /> เปลี่ยนโพสต์</Button>
        </div>
      </div>}
    </>}
    {(picking || (!post && choices.length > 0)) && slot.state !== "posted" && <div className="stack">
      {choices.filter(c => c.id !== post?.id).map(c => <button key={c.id} type="button" className="post-choice" onClick={() => pick(c.id)}>
        <strong>{c.quote.join(" ")}</strong><span className="small muted">{seriesLabel(c.series)} · {c.slug}</span></button>)}
      <Button variant="ghost" onClick={() => pick(null)}>ให้ระบบเลือกอัตโนมัติ</Button>
    </div>}
  </div>;
}

function bangkokToday() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Bangkok", dateStyle: "short" }).format(new Date());
}

function SongToggle({ value, onChange }: { value: boolean; onChange: (v: boolean) => void }) {
  return <label className="row small"><input type="checkbox" checked={value} onChange={e => onChange(e.target.checked)} />
    คำคมจากเพลง <span className="muted">(Claude ค้นเพลงไทยที่กำลังดัง แล้วเขียนคำคมใหม่ในธีมเดียวกัน ไม่ก๊อปเนื้อเพลง + ใส่เพลงนั้นเป็นเพลงประกอบ)</span></label>;
}

const LOW = 3;      // warn when a platform has this many queued posts or fewer
const REFILL_DAYS = 3; // "Generate post" writes enough for this many days of the emptiest platform

/** Queue left per platform + alert at <= 3, and one button that orders posts for the emptiest queue. */
function QueueAlert({ plan, items, series }: { plan: PostPlan; items: QuotePost[]; series: string[] }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [songs, setSongs] = useState(true);
  const left = postPlatforms.map(p => ({ p, left: (plan.choices[p] ?? []).length, perDay: (plan.slots[p] ?? []).length }))
    .filter(x => x.perDay > 0);
  if (!left.length) return null;
  const low = left.filter(x => x.left <= LOW);
  // emptiest = fewest days of posts left
  const worst = [...left].sort((a, b) => a.left / a.perDay - b.left / b.perDay)[0];
  const count = Math.min(5, Math.max(1, worst.perDay * REFILL_DAYS - worst.left));
  // series with the fewest posts waiting for that platform, so the queue stays mixed
  const waiting = (s: string) => items.filter(i => i.series === s && (plan.choices[worst.p] ?? []).includes(i.id)).length;
  const target = [...series].sort((a, b) => waiting(a) - waiting(b))[0];
  async function generate() {
    if (!target || !window.confirm(`ให้ Claude เขียนโพสต์ใหม่ ${count} โพสต์ (${seriesLabel(target)}) สำหรับคิว ${shortName[worst.p]} ที่เหลือ ${worst.left} โพสต์?`)) return;
    setBusy(true);
    try {
      const order = await call("/api/posts", "POST", { series: target, count, topic: "", songs });
      toast.success("ส่งให้ Claude เขียนโพสต์แล้ว");
      router.push("/orders/" + order.id);
    } catch (error) { fail(error); } finally { setBusy(false); }
  }
  return <Card className={"section-card stack" + (low.length ? " queue-low" : "")}>
    {low.length > 0 && <p className="queue-low-text"><AlertTriangle size={16} /> งานในคิวใกล้หมด: {low.map(x => `${shortName[x.p]} เหลือ ${x.left}`).join(" · ")}</p>}
    <div className="row small">{left.map(x => <span key={x.p} className={x.left <= LOW ? "post-state-due" : "muted"}>{shortName[x.p]} เหลือ {x.left} โพสต์ (~{Math.floor(x.left / x.perDay)} วัน)</span>)}</div>
    <SongToggle value={songs} onChange={setSongs} />
    <Button onClick={generate} disabled={busy || !target}><Sparkles size={16} /> {busy ? "กำลังส่ง…" : `Generate post (${count} โพสต์ เติมคิว ${shortName[worst.p]})`}</Button>
  </Card>;
}

export function PostList({ items, series, plan }: { items: QuotePost[]; series: string[]; plan: PostPlan }) {
  const [filter, setFilter] = useState("");
  const [all, setAll] = useState(false);
  // approved posts with an image are in the queue above -> the list only shows posts still being worked on
  const inQueue = (p: QuotePost) => stageOf(p) === "done" && !!p.imageUrl;
  // dropped ("ไม่ใช้") posts disappear from the list; files are kept (only "ดูทั้งหมด" shows them, to restore)
  const shown = items.filter(p => (!filter || p.series === filter) && (all || (!inQueue(p) && stageOf(p) !== "dropped")));
  const queued = items.filter(inQueue).length;
  return <section className="stack">
    <div className="section-heading"><div><h1><ImageIcon size={20} /> โพสต์คำคม</h1><p className="muted">ภาพเดียว + เพลงที่เลือกในแอป · TikTok Photo Mode / Facebook</p></div></div>
    <QueueAlert plan={plan} items={items} series={series} />
    <NewPosts series={series} />
    <PostSchedule initial={plan} items={items} />
    <label>ซีรีส์<select value={filter} onChange={e => setFilter(e.target.value)}><option value="">ทุกซีรีส์</option>{[...new Set(items.map(p => p.series))].map(s => <option key={s} value={s}>{seriesLabel(s)}</option>)}</select></label>
    <div className="row small"><span className="muted">{all ? "แสดงทุกโพสต์" : `แสดงเฉพาะที่ยังไม่เสร็จ · อยู่ในคิวแล้ว ${queued} โพสต์`}</span>
      <Button variant="ghost" onClick={() => setAll(!all)}>{all ? "ซ่อนที่อยู่ในคิว" : "ดูทั้งหมด"}</Button></div>
    {!shown.length && <Empty>{all ? "ยังไม่มีโพสต์" : "ไม่มีโพสต์ที่รอตรวจ"}</Empty>}
    <Card className="section-card"><ul className="post-list">{shown.map(p => <li key={p.id}>
      <Link href={`/posts/${p.series}/${p.slug}`}><strong>{p.quote.join(" ") || p.title}</strong></Link>
      <div className="row small"><SeriesChip series={p.series} /><span className="muted">{p.slug}</span><span>{stageText[stageOf(p)]}</span>{p.posts.map((x, i) => <PlatformBadge key={i} platform={x.platform} compact />)}</div>
    </li>)}</ul></Card>
  </section>;
}

function MarkPosted({ post }: { post: QuotePost }) {
  const router = useRouter();
  const [platform, setPlatform] = useState<PostPlatform>("tiktok");
  const [url, setUrl] = useState("");
  const now = new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Bangkok", dateStyle: "short", timeStyle: "short" }).format(new Date()).split(" ");
  const [date, setDate] = useState(now[0]);
  const [time, setTime] = useState(now[1]);
  async function add() {
    try {
      await call(`/api/episodes/${post.series}/${post.slug}/posts`, "POST", { op: "add", post: { platform, date, time, url } });
      toast.success("บันทึกแล้ว"); setUrl(""); router.refresh();
    } catch (error) { fail(error); }
  }
  async function remove(index: number) {
    if (!window.confirm("ลบรายการนี้?")) return;
    try { await call(`/api/episodes/${post.series}/${post.slug}/posts`, "POST", { op: "remove", index }); router.refresh(); } catch (error) { fail(error); }
  }
  return <Card className="section-card stack">
    <h3>ลงแล้ว</h3>
    {post.posts.map((x, i) => <div key={i} className="row"><PlatformBadge platform={x.platform} /><span className="small">{x.date} {x.time}</span>
      {x.url && <a href={x.url} target="_blank" rel="noreferrer" className="small">ลิงก์</a>}
      <Button variant="ghost" size="icon" aria-label="ลบ" onClick={() => remove(i)}><Trash2 size={15} /></Button></div>)}
    <div className="row">
      <select value={platform} onChange={e => setPlatform(e.target.value as PostPlatform)}>{postPlatforms.map(p => <option key={p} value={p}>{shortName[p]}</option>)}</select>
      <input type="date" value={date} onChange={e => setDate(e.target.value)} /><input type="time" value={time} onChange={e => setTime(e.target.value)} />
    </div>
    <input value={url} onChange={e => setUrl(e.target.value)} placeholder="ลิงก์โพสต์ https://…" />
    <Button variant="outline" onClick={add} disabled={!url}><Check size={16} /> บันทึกว่าลงแล้ว</Button>
  </Card>;
}

export function PostDetail({ post }: { post: QuotePost }) {
  const router = useRouter();
  const { jobs } = useOps();
  const [quote, setQuote] = useState(post.quote.join("\n"));
  const [signature, setSignature] = useState(post.signature);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const stage = stageOf(post);
  const job = jobs.find(j => j.episodeId === post.id && (j.type === "render" || j.type === "revise"));
  const running = job?.status === "queued" || job?.status === "running";
  const doneId = job?.status === "done" ? job.id : "";
  useEffect(() => { if (doneId) router.refresh(); }, [doneId, router]);
  useEffect(() => { setQuote(post.quote.join("\n")); setSignature(post.signature); }, [post.quote, post.signature]);
  const dirty = quote !== post.quote.join("\n") || signature !== post.signature;

  async function run(fn: () => Promise<unknown>, ok: string) {
    setBusy(true);
    try { await fn(); toast.success(ok); router.refresh(); } catch (error) { fail(error); } finally { setBusy(false); }
  }
  const base = `/api/posts/${post.series}/${post.slug}`;
  const action = (a: string, ok: string) => run(() => call(base, "POST", { action: a }), ok);

  return <section className="stack">
    <Link href="/posts" className="link-button"><ArrowLeft size={15} /> โพสต์ทั้งหมด</Link>
    <div className="section-heading"><div><h1>{post.title}</h1><p className="muted"><SeriesChip series={post.series} /> {post.slug} · {stageText[stage]}</p></div></div>
    {job && <Link href={"/jobs/" + job.id} className="row small">งานล่าสุด ({job.type === "revise" ? "Claude แก้ข้อความ" : "สร้างภาพ"}) <JobBadge status={job.status} /></Link>}

    <Card className="section-card stack">
      {post.imageUrl ? <><img src={post.imageUrl} alt={post.quote.join(" ")} className="post-image" />
        <a className="link-button" href={post.imageUrl} download={post.slug + "-post.png"}><Download size={15} /> ดาวน์โหลดภาพ</a></>
        : <Empty>ยังไม่มีภาพ — ตรวจข้อความแล้วกด &quot;สร้างภาพ&quot;</Empty>}
      <div className="row">
        {stage !== "done" && stage !== "dropped" && (post.imageUrl && stage === "render"
          ? <Button onClick={() => action("approve", "อนุมัติแล้ว พร้อมลง")} disabled={busy || running}><Check size={16} /> ภาพโอเค พร้อมลง</Button>
          : <Button onClick={() => action("render", "ส่งงานสร้างภาพแล้ว")} disabled={busy || running || dirty}><ImageIcon size={16} /> ข้อความโอเค สร้างภาพ</Button>)}
        {post.imageUrl && <Button variant="outline" onClick={() => action("render", "ส่งงานสร้างภาพใหม่แล้ว")} disabled={busy || running || dirty}><RefreshCw size={16} /> สร้างภาพใหม่</Button>}
        {stage === "dropped"
          ? <Button variant="ghost" onClick={() => action("restore", "เอากลับมาแล้ว")} disabled={busy}><Undo2 size={16} /> เอากลับมา</Button>
          : <Button variant="ghost" onClick={async () => { if (window.confirm("ไม่ใช้โพสต์นี้? (จะหายจากรายการและคิว)")) { await action("drop", "ตั้งเป็นไม่ใช้แล้ว"); router.push("/posts"); } }} disabled={busy}><Trash2 size={15} /> ไม่ใช้</Button>}
      </div>
    </Card>

    <Card className="section-card stack">
      <h3>ข้อความบนภาพ</h3>
      <label>คำคม <span className="small muted">(1 บรรทัด = 1 บรรทัดบนภาพ)</span><textarea rows={5} value={quote} onChange={e => setQuote(e.target.value)} /></label>
      <label>ลายเซ็น<input value={signature} onChange={e => setSignature(e.target.value)} /></label>
      <Button onClick={() => run(() => call(base, "PATCH", { quote: quote.split("\n"), signature }), "บันทึกแล้ว กำลังสร้างภาพใหม่")} disabled={busy || running || !dirty}><Save size={16} /> บันทึก + สร้างภาพใหม่</Button>
      <label>หรือให้ Claude แก้ <span className="small muted">(คำคม เพลง caption)</span><textarea rows={2} value={note} onChange={e => setNote(e.target.value)} placeholder="เช่น ขอสั้นลง / เปลี่ยนเพลงให้เศร้ากว่านี้" /></label>
      <Button variant="outline" disabled={busy || running || !note.trim()} onClick={() => run(async () => { await call("/api/jobs", "POST", { type: "revise", args: { episode: post.id, note } }); setNote(""); }, "ส่งให้ Claude แก้แล้ว")}><Send size={16} /> ส่งให้ Claude</Button>
    </Card>

    <Card className="section-card stack">
      <h3><Music size={16} /> เพลงแนะนำ</h3>
      {post.musicMood && <p className="small muted">อารมณ์: {post.musicMood}</p>}
      {!post.music.length ? <Empty>ยังไม่มีเพลงแนะนำ</Empty> : <ol className="stack">{post.music.map((m, i) => <li key={i}><strong>{m.song}</strong>{m.part && <span className="small muted"> · {m.part}</span>}{m.why && <p className="small muted">{m.why}</p>}</li>)}</ol>}
    </Card>

    <MarkPosted post={post} />

    {post.publish && <Card className="section-card"><h3>Caption (publish.md)</h3><div className="markdown"><Markdown>{post.publish}</Markdown></div></Card>}
  </section>;
}
