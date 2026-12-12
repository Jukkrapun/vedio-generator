import { handle } from "@/lib/api";
import { pickPost, planPosts, savePostSlots } from "@/lib/posts";
import type { PostPlatform } from "@/lib/types";

export const dynamic = "force-dynamic";
export const GET = () => handle(planPosts);

/** Body {tiktok: ["18:00"], facebook: [...]}: quote-post times (Thai time). */
export const PUT = (request: Request) => handle(async () => {
  await savePostSlots(await request.json());
  return planPosts();
});

/** Body {platform, time, id|null}: pick which post goes in a slot today (null = automatic). */
export const POST = (request: Request) => handle(async () => {
  const { platform, time, id } = await request.json();
  return pickPost(platform as PostPlatform, String(time), id ? String(id) : null);
});
