import type { Metadata } from "next";
import { CaseScreen } from "@/components/cases/case-screen";

export const metadata: Metadata = { title: "Дело — B2B Взыскание" };

export default async function CasePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <CaseScreen caseId={id} />;
}
