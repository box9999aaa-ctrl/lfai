import type { Metadata } from "next";
import { LoginScreen } from "@/components/app/login-screen";

export const metadata: Metadata = { title: "Вход — B2B Взыскание" };

export default function LoginPage() {
  return <LoginScreen />;
}
