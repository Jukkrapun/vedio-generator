import { handle } from "@/lib/api";
import { listPosts, orderPosts } from "@/lib/posts";

export const dynamic = "force-dynamic";
export const GET = () => handle(listPosts);

/** Body {series, count, topic}: queue a Claude order that writes new quote posts. */
export const POST = (request: Request) => handle(async () => {
  const { series, count, topic, songs } = await request.json();
  return orderPosts(String(series ?? ""), Number(count ?? 1), String(topic ?? ""), songs === true);
});
