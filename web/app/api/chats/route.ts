import { handle } from "@/lib/api";
import { listChats, sendMessage } from "@/lib/chat";
export const dynamic = "force-dynamic";
export const GET = () => handle(listChats);
export const POST = (req: Request) => handle(async () => { const b = await req.json(); return sendMessage(null, String(b.text ?? "")); });
