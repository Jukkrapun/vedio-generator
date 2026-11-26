import { handle } from "@/lib/api";
import { setClaudeAccount, workerInfo } from "@/lib/repo";
export const dynamic = "force-dynamic";
export const GET = () => handle(workerInfo);
export const PUT = (req: Request) => handle(async () => setClaudeAccount(String((await req.json()).dir ?? "")));
