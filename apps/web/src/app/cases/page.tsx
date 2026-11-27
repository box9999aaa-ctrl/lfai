import type { Metadata } from "next";
import { CasesScreen } from "@/components/cases/cases-screen";

export const metadata: Metadata = { title: "Дела — B2B Взыскание" };

export default function CasesPage() {
  return <CasesScreen />;
}
