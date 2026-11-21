import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "B2B Взыскание — Каркас системы",
  description:
    "Сопровождение процедуры досудебного и судебного взыскания B2B-задолженности в Казахстане.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="ru" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
