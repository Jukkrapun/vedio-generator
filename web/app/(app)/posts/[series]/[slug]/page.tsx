import Link from "next/link";
import { Empty } from "@/components/common";
import { PostDetail } from "@/components/posts";
import { getPost } from "@/lib/posts";

export const metadata = { title: "โพสต์" };
export const dynamic = "force-dynamic";
export default async function PostPage({ params }: { params: Promise<{ series: string; slug: string }> }) {
  const { series, slug } = await params;
  const post = await getPost(series, slug);
  if (!post) return <><Link className="back-link" href="/posts">โพสต์ทั้งหมด</Link><Empty>ไม่พบโพสต์นี้</Empty></>;
  return <PostDetail key={post.id} post={post} />;
}
