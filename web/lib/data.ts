import "server-only";
import { cache } from "react";
import * as repo from "./repo";
import { planToday } from "./planner";
import { parsePublish } from "./publish";
import { bangkokNow } from "./time";

// one scan of all episodes per request, shared by getToday + getPublishFields
const listEpisodesOnce = cache(() => repo.listEpisodes());

export async function getEpisodes() { return listEpisodesOnce(); }
export async function getEpisode(id: string) {
  const [series, slug] = id.split("/");
  return repo.getEpisodeDetail(series, slug);
}
export async function getToday() {
  const { date, time } = bangkokNow();
  const [episodes, schedule, picks] = await Promise.all([listEpisodesOnce(), repo.getSchedule(), repo.getPicks(date)]);
  return { ...planToday(episodes, schedule, picks, date, time), picks };
}
export async function getSchedule() { return repo.getSchedule(); }
export async function getJobs() { return repo.listJobs(); }
export async function getJob(id: string) { return repo.getJob(id); }
export async function getSeries() { return repo.listSeries(); }
export async function getPublishFields() {
  const episodes = (await listEpisodesOnce()).filter(e => e.videoUrl);
  const texts = await Promise.all(episodes.map(e => repo.readPublish(e.series, e.slug)));
  return Object.fromEntries(episodes.map((e, i) => [e.id, parsePublish(texts[i])]));
}
