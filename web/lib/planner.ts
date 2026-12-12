import { platforms, type Episode, type Platform, type Schedule, type Slot, type Today } from "./types";

export function candidates(episodes: Episode[], platform: Platform) {
  // youtube_long = long-form stories (mode "story") only; the short-form platforms never get them
  const wantStory = platform === "youtube_long";
  return episodes.filter(episode => episode.videoUrl && (episode.mode === "story") === wantStory && !episode.series.startsWith("poc") && (!episode.review || episode.review.stage === "done") && !episode.posts.some(post => post.platform === platform));
}
export function planToday(episodes: Episode[], schedule: Schedule, picks: Record<string, string>, date: string, now: string): Today {
  const slots = platforms.flatMap(platform => {
    const times = [...(schedule.slots[platform] ?? [])].sort();
    const available = candidates(episodes, platform).sort((a, b) => a.slug.localeCompare(b.slug));
    const planned = new Map<string, Slot>();
    const used = new Set<string>();
    for (const time of times) {
      const episode = episodes.find(item => item.posts.some(post => post.platform === platform && post.date === date && post.time === time));
      const override = available.find(item => item.id === picks[platform + "@" + time]);
      if (episode) {
        planned.set(time, { platform, time, state: "posted", episode, post: episode.posts.find(post => post.platform === platform && post.date === date && post.time === time) });
      } else if (override && !used.has(override.id)) {
        planned.set(time, { platform, time, state: time <= now ? "due" : "upcoming", episode: override });
        used.add(override.id);
      }
    }
    const main = schedule.main_slot;
    if (times.includes(main) && !planned.has(main)) {
      const episode = available.find(item => item.tags.includes("strong") && !used.has(item.id)) ?? available.find(item => !used.has(item.id));
      if (episode) {
        planned.set(main, { platform, time: main, state: main <= now ? "due" : "upcoming", episode });
        used.add(episode.id);
      }
    }
    let previousSeries: string | undefined;
    return times.map(time => {
      const reserved = planned.get(time);
      if (reserved) {
        previousSeries = reserved.episode?.series;
        return reserved;
      }
      const episode = available.find(item => !used.has(item.id) && item.series !== previousSeries) ?? available.find(item => !used.has(item.id)) ?? null;
      if (episode) used.add(episode.id);
      previousSeries = episode?.series;
      return { platform, time, state: episode ? time <= now ? "due" : "upcoming" : "empty", episode } satisfies Slot;
    });
  });
  return { date, time: now, slots, summary: platforms.map(platform => {
    const total = (schedule.slots[platform] ?? []).length;
    const left = candidates(episodes, platform).length;
    return { platform, total, left, days: total ? Math.floor(left / total) : 0, posted: slots.filter(slot => slot.platform === platform && slot.state === "posted").length };
  }) };
}


/** Plan several consecutive days; each day reserves the clips planned (not yet posted) on the days before it,
 *  so the week has no repeats. Shared by the today page and the 06:00 auto-scheduler (web/lib/autopost.ts). */
export function planDays(episodes: Episode[], schedule: Schedule, picksByDate: Record<string, Record<string, string>>, dates: string[], now: string): Today[] {
  const plans: Today[] = [];
  let pool = episodes;
  dates.forEach((date, i) => {
    const plan = planToday(pool, schedule, picksByDate[date] ?? {}, date, i === 0 ? now : "00:00");
    plans.push(plan);
    pool = pool.map(episode => {
      const reserved = plan.slots.filter(slot => slot.state !== "posted" && slot.episode?.id === episode.id)
        .map(slot => ({ platform: slot.platform, date, time: slot.time, url: "", views: 0, likes: 0, saves: 0 }));
      return reserved.length ? { ...episode, posts: [...episode.posts, ...reserved] } : episode;
    });
  });
  return plans;
}

/** YYYY-MM-DD dates starting at `start` (Thai calendar days). */
export function nextDates(start: string, count: number) {
  return Array.from({ length: count }, (_, i) => new Date(Date.parse(start + "T12:00:00+07:00") + i * 86_400_000).toISOString().slice(0, 10));
}
