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
/** run now: { date, dry_run } - same as the 06:00 run, for testing or for a day ahead */
export const POST = (request: Request) => handle(async () => {
  const { date, dry_run } = await request.json();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(date))) throw new Error("bad date");
  return runAutopost(String(date), { dryRun: dry_run !== false });
});
