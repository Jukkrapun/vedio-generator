import { handle } from "@/lib/api";
import { getAutoprod, saveAutoprod } from "@/lib/autoprod";

export const dynamic = "force-dynamic";
export const GET = () => handle(getAutoprod);
/** settings: { enabled?, at?, per_day?, target_days?, weights? } */
export const PUT = (request: Request) => handle(async () => saveAutoprod(await request.json()));
