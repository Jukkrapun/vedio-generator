import { existsSync, statSync } from "node:fs";
import fs from "node:fs/promises";
import { postImageFile } from "@/lib/posts";
import { resolveEpisode } from "@/lib/repo";

/** The rendered quote post: output/<series>/<slug>-post.png */
export async function GET(_: Request, { params }: { params: Promise<{ series: string; slug: string }> }) {
  const { series, slug } = await params;
  if (!(await resolveEpisode(series, slug))) return new Response("not found", { status: 404 });
  const file = postImageFile(series, slug);
  if (!existsSync(file)) return new Response("not found", { status: 404 });
  return new Response(new Uint8Array(await fs.readFile(file)), {
    headers: { "Content-Type": "image/png", "Cache-Control": "private, max-age=31536000, immutable", "Last-Modified": statSync(file).mtime.toUTCString(),
      "Content-Disposition": `inline; filename="${slug}-post.png"` },
  });
}
