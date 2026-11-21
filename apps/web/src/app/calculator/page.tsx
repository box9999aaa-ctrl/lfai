import type { Metadata } from "next";
import { CalculatorScreen } from "@/components/calculator/calculator-screen";

export const metadata: Metadata = {
  title: "Калькулятор долга и пени",
  description:
    "Предварительный расчёт суммы долга, пени, госпошлины и срока исковой давности. Данные не сохраняются.",
};

export default function CalculatorPage() {
  return <CalculatorScreen />;
}
