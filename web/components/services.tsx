"use client";
import { useState } from "react";
import { ExternalLink, RefreshCw } from "lucide-react";
import { api } from "./ops-provider";
import { Button } from "./ui/button";
import { Card } from "./ui/card";

type Service = { id: string; name: string; use: string; where: string; state: "ok" | "warn" | "off" | "manual"; detail: string; facts: { label: string; value: string }[]; link?: string };
type Data = { checkedAt: string; services: Service[] };
const label = { ok: "เชื่อมต่อแล้ว", warn: "มีปัญหา", off: "ไม่ได้ตั้งค่า", manual: "ทำเอง" };

export function ServicesScreen({ initial }: { initial: Data }) {
  const [data, setData] = useState(initial);
  return <>
    <header className="page-heading"><div><h1>การเชื่อมต่อ</h1>
      <p className="muted">บริการภายนอกที่ระบบใช้ · เช็คล่าสุด {new Date(data.checkedAt).toLocaleTimeString("th-TH", { timeZone: "Asia/Bangkok", timeStyle: "short" })}</p></div>
      <Button variant="outline" onClick={async () => setData(await api<Data>("/api/services?refresh=1"))}><RefreshCw size={16} />เช็คใหม่</Button>
    </header>
    <div className="services-grid">{data.services.map(s => <Card key={s.id} className="service-card">
      <div className="service-head"><b>{s.name}</b><span className={`service-state service-${s.state}`}>{label[s.state]}</span></div>
      <p className="small">{s.use}</p>
      <p className="small muted">{s.detail}</p>
      {!!s.facts.length && <dl className="service-facts">{s.facts.map(f => <div key={f.label}><dt>{f.label}</dt><dd>{f.value}</dd></div>)}</dl>}
      <div className="service-foot"><span className="small muted">{s.where}</span>
        {s.link && <a className="small" href={s.link} target="_blank" rel="noreferrer">เปิด<ExternalLink size={12} /></a>}</div>
    </Card>)}</div>
  </>;
}
