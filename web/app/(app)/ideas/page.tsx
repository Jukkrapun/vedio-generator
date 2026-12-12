import { IdeasScreen } from "@/components/ideas";
import { getIdeas } from "@/lib/ideas";

export const metadata = { title: "ไอเดีย" };
export const dynamic = "force-dynamic";
export default async function IdeasPage() {
  return <IdeasScreen initial={await getIdeas()} />;
}
