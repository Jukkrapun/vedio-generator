import { handle } from "@/lib/api";
import { decideIdea, getIdeas, runScout } from "@/lib/ideas";

export const dynamic = "force-dynamic";
export const GET = () => handle(getIdeas);
/** decide: { id, status: "approved"|"rejected"|"new", note? } */
export const PATCH = (request: Request) => handle(async () => {
  const { id, status, note } = await request.json();
  return decideIdea(String(id), status, typeof note === "string" ? note : undefined);
});
/** run the scout now: { mode: "daily"|"weekly" } */
export const POST = (request: Request) => handle(async () => {
  const { mode } = await request.json();
  return runScout(mode === "weekly" ? "weekly" : "daily");
});
