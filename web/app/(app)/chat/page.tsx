import { ChatScreen } from "@/components/chat";
import { listChats } from "@/lib/chat";
export const metadata = { title: "แชท" };
export const dynamic = "force-dynamic";
export default async function ChatPage() { return <ChatScreen initial={await listChats()} />; }
