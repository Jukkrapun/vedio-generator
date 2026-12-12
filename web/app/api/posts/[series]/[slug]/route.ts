import { handle } from "@/lib/api";
import { getPost, postAction, saveQuote } from "@/lib/posts";

type Params = { params: Promise<{ series: string; slug: string }> };
export const dynamic = "force-dynamic";

export const GET = (_: Request, { params }: Params) => handle(async () => {
  const { series, slug } = await params;
  const post = await getPost(series, slug);
  if (!post) throw new Error("post not found");
  return post;
});

/** Body {quote: string[], signature}: save the text and render the PNG again. */
export const PATCH = (request: Request, { params }: Params) => handle(async () => {
  const { series, slug } = await params;
  const { quote, signature } = await request.json();
  if (!Array.isArray(quote)) throw new Error("bad quote");
  return saveQuote(series, slug, quote.map(String), String(signature ?? ""));
});

/** Body {action: "render" | "approve" | "drop" | "restore"}. */
export const POST = (request: Request, { params }: Params) => handle(async () => {
  const { series, slug } = await params;
  const { action } = await request.json();
  return postAction(series, slug, String(action));
});
