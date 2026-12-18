"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { CalendarDays, Clapperboard, Flame, FlaskConical, ImageIcon, Lightbulb, MessageCircle, PlugZap, Settings2, Workflow, UsersRound } from "lucide-react";
import { Brand } from "./common";
import { useOps } from "./ops-provider";
import { reviewQueue } from "./pipeline";
import { ThemeToggle } from "./theme";
import { Button } from "./ui/button";

const links = [{ href: "/", text: "วันนี้", icon: CalendarDays }, { href: "/episodes", text: "คลิป", icon: Clapperboard }, { href: "/posts", text: "โพสต์", icon: ImageIcon }, { href: "/ideas", text: "ไอเดีย", icon: Lightbulb }, { href: "/study", text: "คลิปปัง", icon: Flame }, { href: "/jobs", text: "งาน", icon: Workflow }, { href: "/characters", text: "ตัวละคร", icon: UsersRound }, { href: "/poc", text: "ทดสอบ", icon: FlaskConical }, { href: "/chat", text: "แชท", icon: MessageCircle }];

function Nav({ className }: { className: string }) {
  const pathname = usePathname();
  const waiting = reviewQueue(useOps().episodes).length;  // episodes waiting for review -> badge on งาน
  return <nav className={className} aria-label="เมนูหลัก">{links.map(({ href, text, icon: Icon }) => {
    const poc = /^\/(episodes|review)\/poc[./]/.test(pathname);  // poc, poc.sound, poc.cat-2am …
    const active = href === "/poc" ? pathname === "/poc" || poc
      : !poc && (pathname === href || (href !== "/" && pathname.startsWith(href + "/")) || (href === "/jobs" && (pathname.startsWith("/orders/") || pathname.startsWith("/review/"))));
    return <Link key={href} href={href} aria-current={active ? "page" : undefined}><Icon size={20} />{text}{href === "/jobs" && waiting > 0 && <span className="nav-count" aria-label={`รอตรวจ ${waiting}`}>{waiting}</span>}</Link>;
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
