import { handle } from "@/lib/api";
import { cancelChat, deleteChat, getChat, sendMessage } from "@/lib/chat";
type Params = { params: Promise<{ id: string }> };
export const dynamic = "force-dynamic";
export const GET = (_: Request, { params }: Params) => handle(async () => getChat((await params).id));
export const POST = (req: Request, { params }: Params) => handle(async () => {
  const b = await req.json(), id = (await params).id;
  return b.cancel ? cancelChat(id) : sendMessage(id, String(b.text ?? ""));
});
export const DELETE = (_: Request, { params }: Params) => handle(async () => deleteChat((await params).id));
