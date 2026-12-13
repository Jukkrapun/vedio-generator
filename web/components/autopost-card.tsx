"use client";
import { useEffect, useState } from "react";
import { Bot, FileClock, FlaskConical } from "lucide-react";
import { toast } from "sonner";
import { thaiDate } from "@/lib/time";
import { api, fail } from "./ops-provider";
import { platformNames } from "./common";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

// mirrors web/lib/autopost.ts (server-only)
type AutoPlatform = "youtube" | "facebook" | "tiktok" | "youtube_long";
type AutoItem = { platform: AutoPlatform; time: string; episode?: string; title?: string; reason?: string };
type AutoResult = { date: string; at: string; dry_run: boolean; draft?: boolean; auto: boolean; queued: AutoItem[]; skipped: AutoItem[]; empty: AutoItem[] };
type AutoSettings = { enabled: boolean; time: string; platforms: AutoPlatform[]; last?: AutoResult };
const TIMES = Array.from({ length: 48 }, (_, i) => String(Math.floor(i / 2)).padStart(2, "0") + (i % 2 ? ":30" : ":00"));
const ALL: { id: AutoPlatform; ready: boolean }[] = [{ id: "youtube", ready: true }, { id: "facebook", ready: true }, { id: "tiktok", ready: true }, { id: "youtube_long", ready: true }];

/** Daily auto-scheduler: switch, time, platforms, dry-run test for the selected day, last result. */
export function AutopostCard({ date, dayLabel }: { date: string; dayLabel: string }) {
  const [settings, setSettings] = useState<AutoSettings | null>(null);
  const [busy, setBusy] = useState<"dry" | "draft" | null>(null);
  useEffect(() => { void api<AutoSettings>("/api/autopost").then(setSettings).catch(() => setSettings(null)); }, []);
  if (!settings) return null;

  const save = async (change: Partial<AutoSettings>) => {
    const next = await api<AutoSettings>("/api/autopost", { method: "PUT", json: change }).catch(fail);
    setSettings(next);
    toast.success(next.enabled ? "โพสต์อัตโนมัติเปิดอยู่ · ทุกวัน " + next.time : "ปิดโพสต์อัตโนมัติแล้ว");
  };
  const test = async (kind: "dry" | "draft") => {
    if (kind === "draft" && !window.confirm("อัปโหลดจริงแต่เก็บเป็น draft (ไม่เผยแพร่) ทุกช่องของ" + dayLabel + "?\n\nYouTube: เปิด Chrome กรอกทุกอย่างรวมวันเวลา แต่ไม่กด Schedule\nFacebook: อัปโหลดเป็น draft\nTikTok: กรอกทุกอย่างแล้วกด Save draft\n\nไม่บันทึกเป็นโพสต์ · ตรวจแล้วลบ draft เองใน Studio / Business Suite")) return;
    setBusy(kind);
    try {
      const last = await api<AutoResult>("/api/autopost", { method: "POST", json: { date, ...(kind === "draft" ? { draft: true } : { dry_run: true }) } }).catch(fail);
      setSettings(current => current && { ...current, last });
      toast.success((kind === "draft" ? "draft" : "dry-run") + ": เพิ่มงานทดสอบ " + last.queued.length + " งาน · ดู log ที่หน้างาน");
    } finally { setBusy(null); }
  };
  const last = settings.last;
  const line = (item: AutoItem) => <li key={item.platform + item.time}><strong>{platformNames[item.platform]} {item.time}</strong> {item.title ?? ""}{item.reason ? " · " + item.reason : ""}</li>;

  return <Card className="autopost-card auto-card">
    <div className="auto-head"><h2><Bot size={18} /> โพสต์อัตโนมัติ</h2>
      <span className={"auto-status" + (settings.enabled ? " on" : "")}>{settings.enabled ? "เปิดอยู่ · " + settings.time + " น." : "ปิดอยู่"}</span></div>
    <p className="small muted">ทุกวันเวลาที่ตั้งไว้ ระบบจะตั้งเวลาโพสต์ทุกช่องของวันนั้นตามคิวในหน้า "วันนี้" · ต้องการเปลี่ยนคลิปให้กด "เปลี่ยนคลิป" ก่อนเวลานี้ · คอมและ worker บนเครื่องต้องเปิดอยู่</p>
    <div className="auto-fields">
      <label className="auto-field"><span>สถานะ</span><span className="checkbox"><input type="checkbox" checked={settings.enabled} onChange={e => void save({ enabled: e.target.checked })} /> เปิดใช้งาน (โพสต์จริง)</span></label>
      <label className="auto-field"><span>เวลาทำงาน</span><select value={settings.time} onChange={e => void save({ time: e.target.value })} aria-label="เวลาตั้งเวลาโพสต์อัตโนมัติ">
        {TIMES.includes(settings.time) ? null : <option value={settings.time}>{settings.time}</option>}
        {TIMES.map(t => <option key={t} value={t}>{t} น.</option>)}</select></label>
    </div>
    <div className="auto-field"><span>แพลตฟอร์ม</span><div className="auto-chips">
      {ALL.map(p => <label key={p.id} className={"auto-chip" + (settings.platforms.includes(p.id) ? " on" : "")}><input type="checkbox" disabled={!p.ready} checked={settings.platforms.includes(p.id)}
        onChange={e => void save({ platforms: e.target.checked ? [...settings.platforms, p.id] : settings.platforms.filter(x => x !== p.id) })} />
        {platformNames[p.id]}{!p.ready && " (เร็วๆ นี้)"}</label>)}
    </div></div>
    <details className="autopost-tools">
      <summary className="small muted">เครื่องมือทดสอบ</summary>
      <div className="autopost-row">
        <Button variant="outline" pending={busy === "dry"} disabled={!!busy} onClick={() => void test("dry")}><FlaskConical size={15} /> ทดสอบ dry-run ({dayLabel})</Button>
        <Button variant="outline" pending={busy === "draft"} disabled={!!busy} onClick={() => void test("draft")}><FileClock size={15} /> ทดสอบจริงแบบ draft ({dayLabel})</Button>
      </div>
    </details>
    {last && <div className="small autopost-last">
      <p className="muted">ล่าสุด: {thaiDate(last.date)} · {last.auto ? "รอบอัตโนมัติ" : "สั่งจากเว็บ"}{last.dry_run ? " · dry-run" : last.draft ? " · draft (ไม่เผยแพร่)" : ""} · ตั้งเวลา {last.queued.length} · ข้าม {last.skipped.length} · ช่องว่าง {last.empty.length}</p>
      {last.queued.length > 0 && <ul className="fb-all-list">{last.queued.map(line)}</ul>}
      {last.skipped.length > 0 && <ul className="fb-all-list muted">{last.skipped.map(line)}</ul>}
      {last.empty.length > 0 && <p className="low-stock-text">⚠️ คลิปในคิวไม่พอ: {last.empty.map(i => platformNames[i.platform] + " " + i.time).join(", ")} — สั่งผลิตคลิปเพิ่ม</p>}
    </div>}
  </Card>;
}
