import { StudyScreen } from "@/components/study";
import { getStudy } from "@/lib/study";
import { listSeries } from "@/lib/repo";

export const metadata = { title: "คลิปปัง" };
export const dynamic = "force-dynamic";
export default async function StudyPage() {
  const series = (await listSeries()).filter(s => !s.startsWith("poc") && s !== "night-stories");
  return <StudyScreen initial={await getStudy()} series={series} />;
}
