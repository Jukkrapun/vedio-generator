"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { CalendarDays, Clapperboard, Flame, FlaskConical, ImageIcon, Lightbulb, MessageCircle, PlugZap, Settings2, Workflow, UsersRound } from "lucide-react";
import { Brand } from "./common";
import { api, useOps } from "./ops-provider";
import { reviewQueue } from "./pipeline";
import { ThemeToggle } from "./theme";
import { Button } from "./ui/button";

const links = [{ href: "/", text: "วันนี้", icon: CalendarDays }, { href: "/episodes", text: "คลิป", icon: Clapperboard }, { href: "/posts", text: "โพสต์", icon: ImageIcon }, { href: "/ideas", text: "ไอเดีย", icon: Lightbulb }, { href: "/study", text: "คลิปปัง", icon: Flame }, { href: "/jobs", text: "งาน", icon: Workflow }, { href: "/characters", text: "ตัวละคร", icon: UsersRound }, { href: "/poc", text: "ทดสอบ", icon: FlaskConical }, { href: "/chat", text: "แชท", icon: MessageCircle }];

function Nav({ className }: { className: string }) {
  const pathname = usePathname();
  const { episodes } = useOps();
  const [ideas, setIdeas] = useState(0);
  useEffect(() => {  // new Scout ideas waiting for 👍/👎, refreshed every 2 min
    const load = () => api<{ ideas: { status: string; expires: string | null }[] }>("/api/ideas")
      .then(d => setIdeas(d.ideas.filter(i => i.status === "new" && (!i.expires || i.expires >= new Date().toISOString().slice(0, 10))).length)).catch(() => {});
    void load(); const t = setInterval(load, 120_000); return () => clearInterval(t);
  }, []);
  // menus with something waiting for the owner's confirm -> count badge
  const counts: Record<string, [number, string]> = {
    "/jobs": [reviewQueue(episodes).length, "รอตรวจ"],
    "/posts": [episodes.filter(e => e.mode === "post" && e.review && e.review.stage !== "done" && e.review.stage !== "dropped").length, "โพสต์รอตรวจ"],
    "/ideas": [ideas, "ไอเดียรอตัดสิน"],
  };
  return <nav className={className} aria-label="เมนูหลัก">{links.map(({ href, text, icon: Icon }) => {
    const poc = /^\/(episodes|review)\/poc[./]/.test(pathname);  // poc, poc.sound, poc.cat-2am …
    const active = href === "/poc" ? pathname === "/poc" || poc
      : !poc && (pathname === href || (href !== "/" && pathname.startsWith(href + "/")) || (href === "/jobs" && (pathname.startsWith("/orders/") || pathname.startsWith("/review/"))));
    return <Link key={href} href={href} aria-current={active ? "page" : undefined}><Icon size={20} />{text}{(counts[href]?.[0] ?? 0) > 0 && <span className="nav-count" aria-label={`${counts[href][1]} ${counts[href][0]}`}>{counts[href][0] > 99 ? "99+" : counts[href][0]}</span>}</Link>;
  })}</nav>;
}

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return <div className="shell">
    <aside className="sidebar"><Link href="/" aria-label="ตอนตีสอง"><Brand /></Link><Nav className="side-nav" /><div className="sidebar-bottom"><span className="online-dot" />เชื่อมต่อแล้ว</div></aside>
    <div className="workspace">
      <header className="topbar"><Link className="mobile-brand" href="/"><Brand /></Link><span className="desktop-context"><span className="online-dot" />จัดการช่อง</span>
        <div className="top-actions"><ThemeToggle /><Button asChild variant="ghost" size="icon"><Link href="/services" aria-label="การเชื่อมต่อ" aria-current={pathname === "/services" ? "page" : undefined} title="การเชื่อมต่อ"><PlugZap size={20} /></Link></Button><Button asChild variant="ghost" size="icon"><Link href="/settings" aria-label="ตั้งค่า" aria-current={pathname === "/settings" ? "page" : undefined} title="ตั้งค่า"><Settings2 size={20} /></Link></Button></div>
      </header>
      <main className="main">{children}</main>
    </div><Nav className="bottom-nav" />
  </div>;
}
