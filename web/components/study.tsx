"use client";
import { useEffect, useState } from "react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { BookOpen, CalendarClock, ExternalLink, Flame, Lightbulb, Link2, RotateCcw, Send, Sparkles, Trash2 } from "lucide-react";
import Link from "next/link";
import { toast } from "sonner";
import type { StudyAuto, StudyItem, StudyReport, StudyState } from "@/lib/study";
import { thaiShortDate } from "@/lib/time";
import { api, fail } from "./ops-provider";
import { Empty, SeriesChip, seriesLabel } from "./common";
import { Button } from "./ui/button";
import { Badge, Card } from "./ui/card";

const DAYS = ["จันทร์", "อังคาร", "พุธ", "พฤหัส", "ศุกร์", "เสาร์", "อาทิตย์"];  // 0 = Monday (Python weekday)
const TIMES = Array.from({ length: 24 }, (_, h) => String(h).padStart(2, "0") + ":00");
const statusText: Record<StudyItem["status"], string> = { queued: "รอคิว", running: "กำลังวิเคราะห์", done: "เสร็จแล้ว", failed: "ไม่สำเร็จ" };

/** "ศึกษาคลิป": paste links of clips/threads you liked -> tools/competitor.py analyzes them -> ideas go to ไอเดีย. */
export function StudyScreen({ initial, series }: { initial: StudyState; series: string[] }) {
  const [s, setS] = useState(initial);
  const [url, setUrl] = useState("");
  const [note, setNote] = useState("");
  const [forSeries, setForSeries] = useState("");
  const [sending, setSending] = useState(false);
  const reload = () => api<StudyState>("/api/study").then(setS).catch(() => undefined);
  const busy = s.links.some(l => l.status === "queued" || l.status === "running") || s.autoJob?.status === "queued" || s.autoJob?.status === "running";
  useEffect(() => {
    if (!busy) return;
    const t = setInterval(() => void reload(), 15_000);
    return () => clearInterval(t);
  }, [busy]);

  async function send() {
    if (!url.trim()) return;
    setSending(true);
    try {
      await api("/api/study", { method: "POST", json: { url, note, series: forSeries } });
      setUrl(""); setNote("");
      toast.success("ส่งแล้ว · วิเคราะห์ราว 3-6 นาที (Pantip ~1 นาที) ไอเดียจะเข้าเมนูไอเดียเอง");
      await reload();
    } catch (e) { fail(e); } finally { setSending(false); }
  }
  async function post(json: object, msg: string) {
    await api("/api/study", { method: "POST", json }).catch(fail);
    toast.success(msg);
    await reload();
  }
  async function remove(id: string) {
    await api("/api/study", { method: "DELETE", json: { id } }).catch(fail);
    await reload();
  }

  return <>
    <header className="page-heading"><div><p className="date-label"><Flame size={16} />ดูว่าทำไมคลิปคนอื่นถึงปัง</p><h1>คลิปปัง</h1>
      <p className="small muted">เจอคลิปที่โดนใจหรือตลก (YouTube, TikTok, Facebook, IG) หรือกระทู้ Pantip ที่คนอินกันเยอะ → วางลิงก์ที่นี่ · ระบบดูทุกเฟรม ฟังเสียง อ่านคอมเมนต์ แล้วสรุปว่าทำไมถึงปัง และเราเอาไปใช้ยังไง · ไอเดียที่ได้จะเข้าเมนู <Link href="/ideas" className="text-link">ไอเดีย</Link> ให้กด 👍/👎</p></div>
    </header>

    <Card className="autopost-card study-form">
      <h2><Link2 size={18} /> ส่งลิงก์</h2>
      <input inputMode="url" placeholder="วางลิงก์ หรือข้อความแชร์จากแอปทั้งก้อนก็ได้" value={url} onChange={e => setUrl(e.target.value)} onKeyDown={e => { if (e.key === "Enter") void send(); }} />
      <input placeholder="ชอบตรงไหน / อยากให้ดูอะไร (ไม่บังคับ) เช่น มุกตอนจบ, hook 2 วิแรก" value={note} onChange={e => setNote(e.target.value)} />
      <div className="autopost-row">
        <label className="checkbox">อยากใช้กับ <select value={forSeries} onChange={e => setForSeries(e.target.value)}><option value="">ให้ระบบเลือก</option>{series.map(x => <option key={x} value={x}>{seriesLabel(x)}</option>)}</select></label>
        <Button pending={sending} disabled={!url.trim()} onClick={() => void send()}><Send size={15} /> วิเคราะห์</Button>
      </div>
    </Card>

    {s.links.length > 0 && <section className="schedule-section"><h2>ลิงก์ที่คุณส่ง</h2>
      <div className="idea-list">{s.links.map(l => <LinkCard key={l.id} item={l} retry={() => void post({ retry: l.id }, "สั่งวิเคราะห์ใหม่แล้ว")} remove={() => void remove(l.id)} />)}</div></section>}

    <AutoCard s={s} reload={reload} run={mode => void post({ run: mode }, mode === "auto" ? "สั่งหาคลิปไวรัลแล้ว · ใช้เวลาราว 20-40 นาที" : "สั่งสรุปรูปแบบแล้ว · ราว 3-5 นาที")} />

    {s.patterns && <Card className="autopost-card"><details><summary><strong><Sparkles size={15} /> สรุปรูปแบบที่เจอซ้ำ ({thaiShortDate(s.patterns.date)})</strong></summary>
      <div className="markdown study-md"><Markdown remarkPlugins={[remarkGfm]}>{s.patterns.markdown}</Markdown></div></details></Card>}

    <section className="schedule-section"><h2>คลิปไวรัลที่ระบบหาเอง</h2>
      {s.reports.length ? <div className="idea-list">{s.reports.map(r => <ReportCard key={r.vid} r={r} />)}</div>
        : <Empty>ยังไม่มี · รอบอัตโนมัติจะหาให้ตามวันเวลาที่ตั้ง หรือกด หาคลิปไวรัลตอนนี้</Empty>}</section>
  </>;
}

function LinkCard({ item, retry, remove }: { item: StudyItem; retry: () => void; remove: () => void }) {
  return <Card className="idea-card">
    <div className="slot-top"><Badge className={item.status === "done" ? "done" : item.status === "failed" ? "failed" : "scheduled"}>{statusText[item.status]}</Badge>
      {item.series && <SeriesChip series={item.series} />}<span className="small muted">{thaiShortDate(item.added.slice(0, 10))}</span>
      <a className="small study-url" href={item.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> {item.url.replace(/^https?:\/\/(www\.)?/, "").slice(0, 50)}</a></div>
    {item.note && <p className="small">โน้ตของคุณ: {item.note}</p>}
    {item.report ? <ReportBody r={item.report} /> : item.status === "failed"
      ? <p className="small low-stock-text">วิเคราะห์ไม่สำเร็จ (ลิงก์ส่วนตัว/ถูกลบ หรือ worker ไม่ได้รันบนเครื่องหลัก) · ดู log ที่หน้า <Link className="text-link" href={"/jobs/" + item.job}>งาน</Link></p>
      : <p className="small muted">{item.status === "running" ? "กำลังดาวน์โหลด ตัดเฟรม ถอดเสียง และให้ Claude ดู…" : "รอคิว worker"}</p>}
    <div className="slot-actions">
      {item.status === "failed" && <Button variant="outline" onClick={retry}><RotateCcw size={15} /> ลองใหม่</Button>}
      {item.status !== "running" && <Button variant="ghost" onClick={remove}><Trash2 size={15} /> เอาออกจากรายการ</Button>}
    </div>
  </Card>;
}

function ReportCard({ r }: { r: StudyReport }) {
  return <Card className="idea-card">
    <div className="slot-top">{r.kind === "pantip" ? <Badge>Pantip</Badge> : <Badge>คลิป</Badge>}
      {r.views != null && <span className="small">{r.views.toLocaleString()} วิว</span>}{r.channel && <span className="small muted">{r.channel}</span>}
      <span className="small muted">{r.analyzed_at && thaiShortDate(r.analyzed_at.slice(0, 10))}</span>
      {r.url && <a className="small study-url" href={r.url} target="_blank" rel="noreferrer"><ExternalLink size={12} /> เปิด</a>}</div>
    <ReportBody r={r} />
  </Card>;
}

function ReportBody({ r }: { r: StudyReport }) {
  const [md, setMd] = useState<string | null>(null);
  const open = () => md === null && api<{ markdown: string }>("/api/study?report=" + encodeURIComponent(r.vid)).then(x => setMd(x.markdown)).catch(fail);
  return <>
    <h3>{r.title}</h3>
    {r.format && <p className="small muted">รูปแบบ: {r.format}</p>}
    <p><strong>{r.verdict}</strong></p>
    {r.hook?.first_frame && <p className="small">⏱ 2 วิแรก: {r.hook.first_frame}{r.hook.on_screen_text ? ` · ข้อความ "${r.hook.on_screen_text}"` : ""}{r.hook.first_line ? ` · พูดว่า "${r.hook.first_line}"` : ""}</p>}
    {r.why_it_works.length > 0 && <ul className="idea-hooks study-why">{r.why_it_works.slice(0, 4).map((w, n) => <li key={n}>{w.reason}{w.transferable === false ? " (ลอกไม่ได้ — โชค/ช่องใหญ่)" : ""}</li>)}</ul>}
    {r.for_us.length > 0 && <div className="study-for-us">{r.for_us.map((f, n) => <p key={n} className="small"><SeriesChip series={f.series} /> {f.idea}{f.how ? " — " + f.how : ""}</p>)}</div>}
    {r.ideas_added > 0 && <p className="small"><Lightbulb size={13} /> เพิ่ม {r.ideas_added} ไอเดียเข้า <Link className="text-link" href="/ideas">ไอเดีย</Link> แล้ว</p>}
    <details onToggle={e => { if ((e.target as HTMLDetailsElement).open) void open(); }}><summary className="small"><BookOpen size={13} /> อ่านรายงานเต็ม</summary>
      {md === null ? <p className="small muted">กำลังโหลด…</p> : <div className="markdown study-md"><Markdown remarkPlugins={[remarkGfm]}>{md}</Markdown></div>}</details>
  </>;
}

function AutoCard({ s, reload, run }: { s: StudyState; reload: () => Promise<void>; run: (mode: "auto" | "summary") => void }) {
  const a = s.auto;
  const save = async (change: Partial<StudyAuto>, msg = "บันทึกแล้ว") => {
    await api("/api/study", { method: "PUT", json: change }).catch(fail);
    await reload();
    toast.success(msg);
  };
  const active = Object.entries(a.series).filter(([, n]) => n > 0);
  const quota = active.length * 560;  // ~5 searches x 100 units + videos/channels per series (YouTube API: 10,000/day)
  const running = s.autoJob?.status === "queued" || s.autoJob?.status === "running";
  const when = a.every_day ? `ทุกวัน ${a.at} น.` : `ทุกวัน${DAYS[a.weekday]} ${a.at} น.`;
  return <Card className="autopost-card auto-card">
    <div className="auto-head"><h2><CalendarClock size={18} /> หาคลิปไวรัลอัตโนมัติ</h2>
      <span className={"auto-status" + (a.enabled ? " on" : "")}>{a.enabled ? "เปิดอยู่ · " + when : "ปิดอยู่"}</span></div>
    <p className="small muted">{a.every_day ? "ทุกวัน" : "สัปดาห์ละครั้ง"} ระบบค้น Shorts ไทยของ {a.days} วันล่าสุดตามคีย์เวิร์ดของแต่ละซีรีส์ เลือกคลิปใหม่ที่ปังเกินช่องตัวเอง (≥ {a.min_outlier} เท่าของยอดปกติ) โดยเอาคลิปที่ยอดวิวต่อชั่วโมงพุ่งที่สุดก่อน (จับกระแสข้ามคืน) วิเคราะห์ไม่เกิน {a.max_per_run} คลิปต่อรอบ เทียบกับคลิปเงียบของช่องเดียวกัน → ไอเดียเข้าเมนูไอเดีย · สรุปรูปแบบรวมทุกวัน{DAYS[a.weekday]}</p>
    <div className="auto-fields">
      <label className="auto-field"><span>สถานะ</span><span className="checkbox"><input type="checkbox" checked={a.enabled} onChange={e => void save({ enabled: e.target.checked }, e.target.checked ? "เปิดอัตโนมัติแล้ว" : "ปิดอัตโนมัติแล้ว")} /> เปิดใช้งาน</span></label>
      <label className="auto-field"><span>ความถี่</span><select value={a.every_day ? "daily" : "weekly"} onChange={e => void save({ every_day: e.target.value === "daily" })}><option value="daily">ทุกวัน</option><option value="weekly">สัปดาห์ละครั้ง</option></select></label>
      <label className="auto-field"><span>{a.every_day ? "วันสรุปรูปแบบ" : "วัน"}</span><select value={a.weekday} onChange={e => void save({ weekday: Number(e.target.value) })}>{DAYS.map((d, i) => <option key={d} value={i}>{d}</option>)}</select></label>
      <label className="auto-field"><span>เวลา</span><select value={a.at} onChange={e => void save({ at: e.target.value })}>{TIMES.map(t => <option key={t} value={t}>{t} น.</option>)}</select></label>
      <label className="auto-field"><span>ย้อนหลัง</span><select value={a.days} onChange={e => void save({ days: Number(e.target.value) })}>{[2, 3, 7, 14, 30].map(n => <option key={n} value={n}>{n} วัน</option>)}</select></label>
      <label className="auto-field"><span>วิเคราะห์สูงสุด</span><select value={a.max_per_run} onChange={e => void save({ max_per_run: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6, 8, 10].map(n => <option key={n} value={n}>{n} คลิป/รอบ</option>)}</select></label>
    </div>
    <h3 className="auto-sub">สูงสุดต่อซีรีส์ (0 = ไม่ค้น)</h3>
    <div className="autoprod-weights">{Object.entries(a.series).map(([name, n]) => <label key={name} className="autoprod-weight"><span>{seriesLabel(name)}</span>
      <select value={n} onChange={e => void save({ series: { [name]: Number(e.target.value) } })}>{[0, 1, 2, 3, 4, 5].map(v => <option key={v} value={v}>{v} คลิป</option>)}</select></label>)}</div>
    <p className="small muted">ต่อรอบ: ค้น {active.length} ซีรีส์ ≈ {quota.toLocaleString()} หน่วย YouTube API (โควตา 10,000/วัน) · วิเคราะห์ ≤ {a.max_per_run} คลิป ≈ {a.max_per_run * 5} นาที (ใช้โควตา Claude)</p>
    <div className="autopost-row">
      <Button variant="outline" pending={running} disabled={running} onClick={() => run("auto")}><Flame size={15} /> หาคลิปไวรัลตอนนี้</Button>
      <Button variant="ghost" disabled={running} onClick={() => run("summary")}><Sparkles size={15} /> สรุปรูปแบบใหม่</Button>
      {running && <span className="small muted">กำลังทำงาน…</span>}
    </div>
    {s.autoLast && <p className="small muted">รอบล่าสุด {thaiShortDate(s.autoLast.at.slice(0, 10))} {s.autoLast.at.slice(11, 16)}: {s.autoLast.scanned != null ? `ค้นเจอ ${s.autoLast.scanned} คลิป · ` : ""}วิเคราะห์ {s.autoLast.analyzed.length} คลิป{s.autoLast.errors.length ? ` · ผิดพลาด ${s.autoLast.errors.length}` : ""}</p>}
  </Card>;
}
