import type { Metadata } from "next";
import { NotificationsScreen } from "@/components/cases/notifications-screen";

export const metadata: Metadata = { title: "Уведомления — B2B Взыскание" };

export default function NotificationsPage() {
  return <NotificationsScreen />;
}
