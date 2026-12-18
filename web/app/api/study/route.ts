import { handle } from "@/lib/api";
import { addLink, getReportMarkdown, getStudy, removeLink, retryLink, runStudy, saveAuto } from "@/lib/study";

export const dynamic = "force-dynamic";
/** list everything, or ?report=<vid> = the full Thai report.md */
export const GET = (request: Request) => handle(async () => {
  const vid = new URL(request.url).searchParams.get("report");
  return vid ? getReportMarkdown(vid) : getStudy();
});
/** { url, note?, series? } = analyze a link · { retry: id } · { run: "auto"|"summary" } */
export const POST = (request: Request) => handle(async () => {
  const body = await request.json();
  if (body.run) return runStudy(body.run === "summary" ? "summary" : "auto");
  if (body.retry) return retryLink(String(body.retry));
  return addLink(body);
});
/** auto settings: { enabled?, weekday?, at?, days?, series? } */
export const PUT = (request: Request) => handle(async () => saveAuto(await request.json()));
/** { id } = remove a link from the list (the report stays on disk) */
export const DELETE = (request: Request) => handle(async () => removeLink(String((await request.json()).id)));
