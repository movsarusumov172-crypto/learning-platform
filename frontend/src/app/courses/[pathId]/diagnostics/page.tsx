import type { Metadata } from "next";
import { DiagnosticScreen } from "@/components/course/diagnostic-screen";

export const metadata: Metadata = { title: "Проверка знаний" };

export default async function Page({ params }: { params: Promise<{ pathId: string }> }) {
  const { pathId } = await params;
  return <DiagnosticScreen pathId={pathId} />;
}
