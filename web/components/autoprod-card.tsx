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
  last_date?: string; last?: { at: string; ready: number; in_progress: number; ordered: string[] };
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

  return <Card className="autopost-card">
    <div className="section-heading"><div><h2><Factory size={18} /> ผลิตคลิปอัตโนมัติ</h2>
      <p className="small muted">ทุกวันเวลาที่ตั้ง ระบบนับคลิปพร้อมลง TikTok + ที่กำลังผลิต/รอตรวจ ถ้าไม่ถึงเป้า จะสั่ง Claude เขียนบท → สร้างภาพ เสียง เรนเดอร์ → ตรวจด้วย AI → แจ้ง Telegram ให้คุณอนุมัติ</p></div></div>
    <p className="small"><strong>คิวตอนนี้:</strong> พร้อมลง {ready} · กำลังผลิต/รอตรวจ {in_progress} · เป้า {target} ({s.target_days} วัน × {s.queue.slots} ช่อง TikTok)
      {" · "}{need > 0 ? <strong className="low-stock-text">รอบถัดไปจะสั่งผลิต {need} คลิป</strong> : "รอบถัดไปยังไม่ต้องผลิต"}</p>
    <div className="autopost-row">
      <label className="checkbox"><input type="checkbox" checked={s.enabled} onChange={e => void save({ enabled: e.target.checked }, e.target.checked ? "เปิดผลิตอัตโนมัติแล้ว" : "ปิดผลิตอัตโนมัติแล้ว")} /> เปิดใช้งาน</label>
      <label className="checkbox">เวลา <select value={s.at} onChange={e => void save({ at: e.target.value })}>{TIMES.map(t => <option key={t} value={t}>{t} น.</option>)}</select></label>
      <label className="checkbox">สูงสุด <select value={s.per_day} onChange={e => void save({ per_day: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6].map(n => <option key={n} value={n}>{n}</option>)}</select> คลิป/วัน</label>
      <label className="checkbox">เก็บคิว <select value={s.target_days} onChange={e => void save({ target_days: Number(e.target.value) })}>{[1, 2, 3, 4, 5, 6, 7].map(n => <option key={n} value={n}>{n}</option>)}</select> วัน</label>
    </div>
    <div className="autoprod-weights">{s.series.map(name => {
      const row = s.queue.per_series[name] ?? { ready: 0, in_progress: 0 };
      return <label key={name} className="autoprod-weight"><span>{seriesLabel(name)}</span>
        <select value={pct(name)} onChange={e => setWeight(name, Number(e.target.value))}>{Array.from({ length: 11 }, (_, i) => i * 10).concat(pct(name) % 10 ? [pct(name)] : []).sort((a, b) => a - b).map(v => <option key={v} value={v}>{v}%</option>)}</select>
        <span className="small muted">พร้อม {row.ready} · ผลิต {row.in_progress}</span></label>;
    })}</div>
    {s.last && <p className="small muted">รอบล่าสุด {s.last_date}: พร้อม {s.last.ready} · กำลังผลิต {s.last.in_progress} · สั่งผลิต {s.last.ordered.length}{s.last.ordered.length ? " — " + s.last.ordered.join(", ") : ""}</p>}
  </Card>;
}
