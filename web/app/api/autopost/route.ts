import { handle } from "@/lib/api";
import { AUTO_PLATFORMS, getAutopost, runAutopost, saveAutopost, type AutoPlatform } from "@/lib/autopost";

export const dynamic = "force-dynamic";
export const GET = () => handle(getAutopost);
/** settings: { enabled?, time?, platforms? } */
export const PUT = (request: Request) => handle(async () => {
  const { enabled, time, platforms } = await request.json();
  return saveAutopost({
    ...(typeof enabled === "boolean" ? { enabled } : {}),
    ...(typeof time === "string" ? { time } : {}),
    ...(Array.isArray(platforms) ? { platforms: platforms.filter((p: string): p is AutoPlatform => (AUTO_PLATFORMS as readonly string[]).includes(p)) } : {}),
  });
});
/** run now: { date, dry_run, draft } - same as the 06:00 run; dry_run = print only, draft = real upload kept as a draft */
export const POST = (request: Request) => handle(async () => {
  const { date, dry_run, draft } = await request.json();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date))) throw new Error("bad date");
  if (draft === true) return runAutopost(String(date), { dryRun: false, draft: true });
  return runAutopost(String(date), { dryRun: dry_run !== false });
});
