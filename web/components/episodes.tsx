"use client";
import Link from "next/link";
import { Check, Search } from "lucide-react";
import { useEffect, useState } from "react";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { candidates } from "@/lib/planner";
import { thaiShortDate } from "@/lib/time";
import { platforms, type Episode, type EpisodeStatus, type Mode, type Platform } from "@/lib/types";
import { Empty, FileName, isTestSeries, rememberListUrl, EpisodeStatusBadge, ModeBadge, VersionBadge, takeMode, PlatformBadge, PostLink, Poster, SeriesChip, episodeHref, modeLabels, platformNames, seriesLabel, statusLabels } from "./common";
import { useOps } from "./ops-provider";
import { Card } from "./ui/card";

const statuses: EpisodeStatus[] = ["draft", "rendered", "posted"];
const numberFormat = new Intl.NumberFormat("th-TH");
function views(episode: Episode) { return numberFormat.format(episode.posts.reduce((sum, post) => sum + post.views, 0)); }

function PostCell({ episode, platform }: { episode: Episode; platform: Platform }) {
  const post = episode.posts.filter(item => item.platform === platform).sort((a, b) => (b.date + b.time).localeCompare(a.date + a.time))[0];
  return post ? <PostLink url={post.url}><span className="post-date"><Check size={14} />{thaiShortDate(post.date)}</span></PostLink> : <span className="muted">—</span>;
}

export function EpisodesScreen({ series: allSeries, test = false }: { series: string[]; test?: boolean }) {
  const { episodes: everything } = useOps();
  // quote posts (mode "post") live on their own page (/posts)
  const episodes = everything.filter(episode => isTestSeries(episode.series) === test && episode.mode !== "post");
  const series = allSeries.filter(key => isTestSeries(key) === test);
  // mode choices = modes that actually exist in this list (POC has story clips too)
  const modes = (Object.keys(modeLabels) as Mode[]).filter(key => episodes.some(episode => episode.mode === key || episode.versions.some(v => v.mode === key)));
  // filters live in the URL (?series=&status=&platform=&mode=&q=) so Back from a clip restores them
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const [selectedSeries, status, platform, search, mode] = ["series", "status", "platform", "q", "mode"].map(key => params.get(key) ?? "");
  const setParam = (key: string) => (value: string) => {
    const next = new URLSearchParams(params.toString());
    if (value) next.set(key, value); else next.delete(key);
    const query = next.toString();
    router.replace(pathname + (query ? "?" + query : ""), { scroll: false });
  };
  const [setSeries, setStatus, setPlatform, setQuery, setMode] = ["series", "status", "platform", "q", "mode"].map(setParam);
  useEffect(() => { rememberListUrl(); }, [params]);
  // typing stays local (Thai IME friendly); the URL is updated after a short pause
  const [typed, setSearch] = useState(search);
  useEffect(() => { const timer = window.setTimeout(() => { if (typed !== search) setQuery(typed); }, 300); return () => window.clearTimeout(timer); });
  const results = episodes.filter(episode =>
    (!selectedSeries || episode.series === selectedSeries) && (!status || episode.status === status) && (!mode || episode.versions.some(v => v.mode === mode) || (!episode.versions.length && episode.mode === mode)) &&
    (!platform || Boolean(episode.videoUrl) && !episode.posts.some(post => post.platform === platform)) &&
    episode.title.toLocaleLowerCase().includes(typed.trim().toLocaleLowerCase())
  );
  return <>
    <header className="page-heading"><div><h1>{test ? "ทดสอบ (POC)" : "คลิปทั้งหมด"}</h1><p className="muted">{test ? "งานทดลองจาก content/poc ไม่เข้าคิวลงคลิป" : "ค้นหาคลิปและดูประวัติการลงแต่ละแพลตฟอร์ม"}</p></div></header>
    <section className="stats-grid clip-stats" aria-label="สรุปจำนวนคลิป">
      <Card className="stat-card"><span className="muted">คลิปทั้งหมด</span><div className="stat-count"><strong>{episodes.length}</strong><span>คลิป</span></div><p className="small muted">เรนเดอร์แล้ว {episodes.filter(episode => episode.videoUrl).length} คลิป</p></Card>
      {platforms.map(key => <Card key={key} className="stat-card"><PlatformBadge platform={key} /><div className="stat-count"><strong>{candidates(episodes, key).length}</strong><span>คลิปที่ยังไม่ลง</span></div></Card>)}
    </section>
    <section className="clip-list">
      <div className="segmented" aria-label="กรองตามซีรีส์">{["", ...series].map(key => <button key={key} aria-pressed={selectedSeries === key} onClick={() => setSeries(key)}>{key ? seriesLabel(key) : "ทั้งหมด"}</button>)}</div>
      <div className="filters">
        <label className="search-field">ค้นหา<div className="input-icon"><Search size={17} /><input type="search" placeholder="ค้นหาชื่อคลิป" value={typed} onChange={event => setSearch(event.target.value)} /></div></label>
        <label>สถานะ<select value={status} onChange={event => setStatus(event.target.value)}><option value="">ทุกสถานะ</option>{statuses.map(key => <option key={key} value={key}>{statusLabels[key]}</option>)}</select></label>
        <label>รูปแบบ<select value={mode} onChange={event => setMode(event.target.value)}><option value="">ทุกรูปแบบ</option>{modes.map(key => <option key={key} value={key}>{modeLabels[key]}</option>)}</select></label>
        <label>ยังไม่ลงใน<select value={platform} onChange={event => setPlatform(event.target.value)}><option value="">ทุกแพลตฟอร์ม</option>{platforms.map(key => <option key={key} value={key}>{platformNames[key]}</option>)}</select></label>
      </div>
      <p className="small muted result-count">พบ {results.length} คลิป</p>
      {!results.length ? <Empty>ไม่พบคลิปที่ตรงกับตัวกรอง</Empty> : <>
        <div className="desktop-clips card"><table><thead><tr><th scope="col">#</th><th scope="col">ชื่อคลิป</th><th scope="col">ซีรีส์</th><th scope="col">รูปแบบ</th><th scope="col">สถานะ</th>{platforms.map(key => <th key={key} scope="col"><PlatformBadge platform={key} compact /></th>)}<th scope="col">ยอดดูรวม</th></tr></thead><tbody>{results.map(episode => <tr key={episode.id}>
          <td className="muted">{episode.slug.split("-")[0]}</td><td><Link href={episodeHref(episode)}>{episode.title}</Link><FileName episode={episode} /></td><td><SeriesChip series={episode.series} /></td><td><ModeBadge mode={takeMode(episode)} /><VersionBadge episode={episode} /></td><td><EpisodeStatusBadge status={episode.status} /></td>{platforms.map(key => <td key={key}><PostCell episode={episode} platform={key} /></td>)}<td>{views(episode)}</td>
        </tr>)}</tbody></table></div>
        <div className="mobile-clips">{results.map(episode => <Card key={episode.id} className="clip-card">
          <div className="slot-episode"><Poster episode={episode} linked /><div className="slot-text"><Link href={episodeHref(episode)}>{episode.title}</Link><FileName episode={episode} /><div className="tag-row"><SeriesChip series={episode.series} /><ModeBadge mode={takeMode(episode)} /><VersionBadge episode={episode} /><EpisodeStatusBadge status={episode.status} /></div><p className="small muted">ยอดดูรวม {views(episode)}</p></div></div>
          <div className="clip-platforms">{platforms.map(key => <div key={key}><PlatformBadge platform={key} compact /><PostCell episode={episode} platform={key} /></div>)}</div>
        </Card>)}</div>
      </>}
    </section>
  </>;
}
