"use client";
import { useEffect, useState } from "react";
import { Factory } from "lucide-react";
import { toast } from "sonner";
import { api, fail } from "./ops-provider";
import { seriesLabel } from "./common";
import { Card } from "./ui/card";

// mirrors web/lib/autoprod.ts (server-only)
type Status = {
  enabled: boolean; at: string; target_days: number; per_day: number; weights: Record<string, number>;
  long: { enabled: boolean; target_days: number; per_day: number; series: string; line: string };
  long_queue: { ready: number; in_progress: number; target: number; slots: number };
  last_date?: string; last?: { at: string; ready: number; in_progress: number; ordered: string[]; long?: { ordered?: string[]; error?: string } };
  queue: { ready: number; in_progress: number; target: number; slots: number; per_series: Record<string, { ready: number; in_progress: number }> };
  series: string[];
};
const TIMES = Array.from({ length: 48 }, (_, i) => String(Math.floor(i / 2)).padStart(2, "0") + (i % 2 ? ":30" : ":00"));

/** Auto production settings (ops/worker.py autoprod_tick): keep N days of TikTok slots in approved clips. */
export function AutoprodCard() {
  const [s, setS] = useState<Status | null>(null);
  const load = () => api<Status>("/api/autoprod").then(setS).catch(() => setS(null));
  useEffect(() => { void load(); }, []);
  if (!s) return null;

  const save = async (change: Partial<Status>, msg = "บันทึกแล้ว") => {
    await api("/api/autoprod", { method: "PUT", json: change }).catch(fail);
    await load();
    toast.success(msg);
  };
  const total = s.series.reduce((sum, name) => sum + (s.weights[name] ?? 0), 0) || 1;
  const pct = (name: string) => Math.round(((s.weights[name] ?? 0) / total) * 100);
  const setWeight = (name: string, value: number) => {
    const raw = Object.fromEntries(s.series.map(n => [n, n === name ? value : pct(n)]));
    const sum = Object.values(raw).reduce((a, b) => a + b, 0) || 1;
    void save({ weights: Object.fromEntries(Object.entries(raw).map(([n, v]) => [n, Math.round((v / sum) * 100) / 100])) }, "ปรับสัดส่วนแล้ว");
  };
  const { ready, in_progress, target } = s.queue;
  const need = Math.max(0, Math.min(s.per_day, target - ready - in_progress));

  return <Card className="autopost-card auto-card">
    <div className="auto-head"><h2><Factory size={18} /> ผลิตคลิปอัตโนมัติ</h2>
      <span className={"auto-status" + (s.enabled ? " on" : "")}>{s.enabled ? "เปิดอยู่ · " + s.at + " น." : "ปิดอยู่"}</span></div>
    <p className="small muted">ทุกวันเวลาที่ตั้ง ระบบนับคลิปพร้อมลง TikTok + ที่กำลังผลิต/รอตรวจ ถ้าไม่ถึงเป้า จะสั่ง Claude เขียนบท → สร้างภาพ เสียง เรนเดอร์ → ตรวจด้วย AI → แจ้ง Telegram ให้คุณอนุมัติ</p>
    <div className="auto-stats">
      <div><strong>{ready}</strong><span>พร้อมลง</span></div>
      <div><strong>{in_progress}</strong><span>กำลังผลิต/รอตรวจ</span></div>
      <div><strong>{target}</strong><span>เป้า ({s.target_days} วัน × {s.queue.slots} ช่อง)</span></div>
    </div>
    <p className="small">{need > 0 ? <strong className="low-stock-text">รอบถัดไปจะสั่งผลิต {need} คลิป</strong> : <span className="muted">รอบถัดไปยังไม่ต้องผลิต</span>}</p>
    <div className="auto-fields">
      <label className="auto-field"><span>สถานะ</span><span className="checkbox"><input type="checkbox" checked={s.enabled} onChange={e => void save({ enabled: e.target.checked }, e.target.checked ? "เปิดผลิตอัตโนมัติแล้ว" : "ปิดผลิตอัตโนมัติแล้ว")} /> เปิดใช้งาน</span></label>
      <label className="auto-field"><span>เวลาทำงาน</span><select value={s.at} onChange={e => void save({ at: e.target.value })}>{TIMES.map(t => <option key={t} value={t}>{t} น.</option>)}</select></label>
      <label className="auto-field"><span>สูงสุดต่อวัน</span><select value={s.per_day} onChange={e => void save({ per_day: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6].map(n => <option key={n} value={n}>{n} คลิป</option>)}</select></label>
      <label className="auto-field"><span>เก็บคิวไว้</span><select value={s.target_days} onChange={e => void save({ target_days: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6, 7].map(n => <option key={n} value={n}>{n} วัน</option>)}</select></label>
    </div>
    <h3 className="auto-sub">สัดส่วนซีรีส์</h3>
    <div className="autoprod-weights">{s.series.map(name => {
      const row = s.queue.per_series[name] ?? { ready: 0, in_progress: 0 };
      return <label key={name} className="autoprod-weight"><span>{seriesLabel(name)}</span>
        <select value={pct(name)} onChange={e => setWeight(name, Number(e.target.value))}>{Array.from({ length: 11 }, (_, i) => i * 10).concat(pct(name) % 10 ? [pct(name)] : []).sort((a, b) => a - b).map(v => <option key={v} value={v}>{v}%</option>)}</select>
        <span className="small muted">พร้อม {row.ready} · ผลิต {row.in_progress}</span></label>;
    })}</div>
    <div className="autoprod-long">
      <h3 className="auto-sub">คลิปยาว YouTube</h3>
      <p className="small"><strong>{s.long.line}:</strong> พร้อมลง {s.long_queue.ready} · กำลังผลิต/รอตรวจ {s.long_queue.in_progress} · เป้า {s.long_queue.target} ({s.long.target_days} วัน × {s.long_queue.slots} ช่อง)
        {" · "}{s.long.enabled && s.long_queue.target - s.long_queue.ready - s.long_queue.in_progress > 0 ? <strong className="low-stock-text">รอบถัดไปจะสั่งเขียนบท {Math.min(s.long.per_day, s.long_queue.target - s.long_queue.ready - s.long_queue.in_progress)} ตอน</strong> : "รอบถัดไปยังไม่ต้องผลิต"}</p>
      <p className="small muted">คลิปยาว: ระบบเขียนบทให้แล้วแจ้ง Telegram → คุณอ่านบท แล้วกด "ทำทุกขั้นที่เหลือ" → ภาพ เสียง เรนเดอร์ → ตรวจด้วย AI → อนุมัติคลิป</p>
      <div className="autopost-row">
        <label className="checkbox"><input type="checkbox" checked={s.long.enabled} onChange={e => void save({ long: { ...s.long, enabled: e.target.checked } }, e.target.checked ? "เปิดผลิตคลิปยาวแล้ว" : "ปิดผลิตคลิปยาวแล้ว")} /> ผลิตคลิปยาวอัตโนมัติ</label>
        <label className="checkbox">สูงสุด <select value={s.long.per_day} onChange={e => void save({ long: { ...s.long, per_day: Number(e.target.value) } })}>{[1, 2].map(n => <option key={n} value={n}>{n}</option>)}</select> ตอน/วัน</label>
        <label className="checkbox">เก็บคิว <select value={s.long.target_days} onChange={e => void save({ long: { ...s.long, target_days: Number(e.target.value) } })}>{[1, 2, 3, 4, 5, 6, 7].map(n => <option key={n} value={n}>{n}</option>)}</select> วัน</label>
      </div>
    </div>
    {s.last && <p className="small muted">รอบล่าสุด {s.last_date}: พร้อม {s.last.ready} · กำลังผลิต {s.last.in_progress} · สั่งผลิต {s.last.ordered.length}{s.last.ordered.length ? " — " + s.last.ordered.join(", ") : ""}{s.last.long?.ordered?.length ? " · คลิปยาว: " + s.last.long.ordered.join(", ") : ""}</p>}
  </Card>;
}
