import { PostList } from "@/components/posts";
import { listPosts, planPosts } from "@/lib/posts";
import { listSeries } from "@/lib/repo";

export const metadata = { title: "โพสต์" };
export const dynamic = "force-dynamic";
export default async function PostsPage() {
  const [items, series, plan] = await Promise.all([listPosts(), listSeries(), planPosts()]);
  // quote posts fit the short-form series (not the long-form stories or tests)
  return <PostList items={items} plan={plan} series={series.filter(s => !s.startsWith("poc") && s !== "night-stories")} />;
}
