import { handle } from "@/lib/api";
import { listServices } from "@/lib/services";
export const dynamic = "force-dynamic";
export const GET = (req: Request) => handle(() => listServices(new URL(req.url).searchParams.has("refresh")));
