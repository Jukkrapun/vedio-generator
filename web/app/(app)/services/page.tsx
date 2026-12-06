import { ServicesScreen } from "@/components/services";
import { listServices } from "@/lib/services";
export const metadata = { title: "การเชื่อมต่อ" };
export const dynamic = "force-dynamic";
export default async function ServicesPage() { return <ServicesScreen initial={await listServices()} />; }
