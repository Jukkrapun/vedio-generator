"use client";
import { useState } from "react";
import { ExternalLink, RefreshCw } from "lucide-react";
import { api } from "./ops-provider";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

type Service = { id: string; group?: string; name: string; use: string; where: string; state: "ok" | "warn" | "off" | "manual"; detail: string; facts: { label: string; value: string }[]; link?: string };
type Data = { checkedAt: string; services: Service[] };
const GROUPS = [
  { id: "ai", title: "AI เขียนบทและสร้างภาพ", note: "รันผ่าน worker บนเครื่อง" },
  { id: "voice", title: "เสียงพากย์และถอดเสียง", note: "" },
  { id: "motion", title: "ภาพเคลื่อนไหวและ lip-sync", note: "" },
  { id: "publish", title: "แพลตฟอร์มโพสต์", note: "โพสต์อัตโนมัติผ่าน API และ Chrome บนเครื่อง" },
  { id: "research", title: "หาไอเดียและสถิติ", note: "" },
  { id: "notify", title: "แจ้งเตือน", note: "" },
  { id: "other", title: "อื่นๆ", note: "" },
];
const label = { ok: "เชื่อมต่อแล้ว", warn: "มีปัญหา", off: "ไม่ได้ตั้งค่า", manual: "ทำเอง" };

export function ServicesScreen({ initial }: { initial: Data }) {
  const [data, setData] = useState(initial);
  return <>
    <header className="page-heading"><div><h1>การเชื่อมต่อ</h1>
      <p className="muted">บริการภายนอกที่ระบบใช้ · เช็คล่าสุด {new Date(data.checkedAt).toLocaleTimeString("th-TH", { timeZone: "Asia/Bangkok", timeStyle: "short" })}</p></div>
      <Button variant="outline" onClick={async () => setData(await api<Data>("/api/services?refresh=1"))}><RefreshCw size={16} />เช็คใหม่</Button>
    </header>
    {GROUPS.map(g => ({ ...g, items: data.services.filter(s => (s.group ?? "other") === g.id) })).filter(g => g.items.length).map(g => <section key={g.id} className="services-group">
    <h2>{g.title}{g.note && <span className="small muted"> · {g.note}</span>}</h2>
    <div className="services-grid">{g.items.map(s => <Card key={s.id} className="service-card">
      <div className="service-head"><b>{s.name}</b><span className={`service-state service-${s.state}`}>{label[s.state]}</span></div>
      <p className="small">{s.use}</p>
      <p className="small muted">{s.detail}</p>
      {!!s.facts.length && <dl className="service-facts">{s.facts.map(f => <div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}</dl>}
      <div className="service-foot"><span className="small muted">{s.where}</span>
        {s.link && <a className="small" href={s.link} target="_blank" rel="noreferrer">เปิด<ExternalLink size={12} /></a>}</div>
    </Card>)}</div>
    </section>)}
  </>;
}
