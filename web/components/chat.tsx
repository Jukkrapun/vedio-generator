"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { Bot, Loader2, Plus, Send, Square, Trash2, Wrench } from "lucide-react";
import { toast } from "sonner";
import { api } from "./ops-provider";
import { WorkerBanner } from "./pipeline";
import { Button } from "./ui/button";
import { Card } from "./ui/card";
import { Confirm } from "./ui/dialog";

type Part = { kind: "text" | "tool"; text: string };
type Turn = { n: number; text: string; at: string; reply: { status: "queued" | "running" | "done" | "failed"; parts: Part[] } };
type Chat = { id: string; title: string; turns: Turn[] };
type Summary = { id: string; title: string; updated: string; busy: boolean };

const hints = ["หน้า วันนี้ ปุ่ม ... กดแล้วไม่ทำงาน ช่วยแก้หน่อย", "หาไอเดีย content living-life 5 เรื่อง จากเทรนด์ช่วงนี้", "ใช้สกิล analytics-review ดูผลโพสต์สัปดาห์นี้"];

export function ChatScreen({ initial }: { initial: Summary[] }) {
  const router = useRouter();
  const id = useSearchParams().get("c");
  const [chats, setChats] = useState(initial);
  const [chat, setChat] = useState<Chat | null>(null);
  const [text, setText] = useState("");
  const [confirm, setConfirm] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  const busy = !!chat?.turns.length && ["queued", "running"].includes(chat.turns.at(-1)!.reply.status);

  const refreshList = useCallback(() => api<Summary[]>("/api/chats").then(setChats).catch(() => undefined), []);
  const load = useCallback(() => id ? api<Chat>(`/api/chats/${id}`).then(setChat).catch(() => setChat(null)) : Promise.resolve(setChat(null)), [id]);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    if (!busy) return;
    const timer = window.setInterval(load, 1500);
    return () => { window.clearInterval(timer); refreshList(); };
  }, [busy, load, refreshList]);
  const parts = chat?.turns.reduce((sum, t) => sum + t.reply.parts.length, 0);
  // scroll only the message list (not the page) to the newest message
  useEffect(() => { const log = end.current?.parentElement; if (log) log.scrollTo({ top: log.scrollHeight, behavior: "smooth" }); }, [chat?.turns.length, parts]);

  async function send() {
    if (!text.trim()) return;
    try {
      const res = await api<{ id: string }>(id ? `/api/chats/${id}` : "/api/chats", { method: "POST", json: { text } });
      setText("");
      if (res.id !== id) { router.replace(`/chat?c=${res.id}`); refreshList(); } else await load();
    } catch (error) { toast.error(error instanceof Error ? error.message : String(error)); }
  }

  return <div className="chat-page">
    <div className="chat-head">
      <select value={id ?? ""} onChange={e => router.replace(e.target.value ? `/chat?c=${e.target.value}` : "/chat")} aria-label="เลือกแชท">
        <option value="">— แชทใหม่ —</option>
        {chats.map(c => <option key={c.id} value={c.id}>{c.busy ? "⏳ " : ""}{c.title}</option>)}
      </select>
      <Button variant="outline" onClick={() => router.replace("/chat")}><Plus size={16} />ใหม่</Button>
      {id && <Button variant="ghost" size="icon" aria-label="ลบแชท" onClick={() => setConfirm(true)}><Trash2 size={18} /></Button>}
    </div>
    <WorkerBanner need="claude" />
    <div className="chat-log">
      {!chat && <Card className="chat-empty"><Bot size={22} /><div>
        <b>คุยกับ Claude</b>
        <p className="small muted">แจ้งปัญหา/ขอฟีเจอร์เว็บ ให้ค้นหาไอเดีย content หรือใช้สกิลของโปรเจกต์ได้ Claude แก้ไฟล์ในโปรเจกต์ได้ แต่ไม่โพสต์ ไม่ commit และไม่รันงานที่เสียเงิน</p>
        <div className="chat-hints">{hints.map(h => <button key={h} type="button" onClick={() => setText(h)}>{h}</button>)}</div>
      </div></Card>}
      {chat?.turns.map(turn => <div key={turn.n} className="chat-turn">
        <div className="chat-msg chat-user">{turn.text}</div>
        <div className="chat-msg chat-bot">
          {turn.reply.parts.map((p, i) => p.kind === "tool"
            ? <div key={i} className="chat-tool"><Wrench size={12} />{p.text}</div>
            : <div key={i} className="chat-text">{p.text}</div>)}
          {turn.reply.status === "queued" && <div className="chat-tool">รอ worker รับงาน…</div>}
          {turn.reply.status === "running" && <div className="chat-tool"><Loader2 size={12} className="spin" />กำลังทำงาน…</div>}
          {turn.reply.status === "failed" && !turn.reply.parts.length && <div className="chat-tool">ล้มเหลว</div>}
        </div>
      </div>)}
      <div ref={end} />
    </div>
    <form className="chat-compose" onSubmit={e => { e.preventDefault(); void send(); }}>
      <textarea rows={2} value={text} placeholder={busy ? "รอคำตอบก่อน…" : "พิมพ์ข้อความ (Ctrl+Enter ส่ง)"} onChange={e => setText(e.target.value)}
        onKeyDown={e => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void send(); } }} />
      {busy ? <Button type="button" variant="danger" onClick={() => api(`/api/chats/${id}`, { method: "POST", json: { cancel: true } }).then(load)}><Square size={16} />หยุด</Button>
        : <Button type="button" onClick={send} disabled={!text.trim()}><Send size={16} />ส่ง</Button>}
    </form>
    <Confirm open={confirm} close={() => setConfirm(false)} title="ลบแชทนี้?" description="ลบประวัติข้อความของแชทนี้ (ไฟล์ที่ Claude แก้ไปแล้วไม่ถูกย้อนกลับ)" confirmLabel="ลบ" destructive
      action={async () => { await api(`/api/chats/${id}`, { method: "DELETE" }); setConfirm(false); router.replace("/chat"); refreshList(); }} />
  </div>;
}
