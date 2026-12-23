import type { Metadata } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Гонки на папері — Racetrack",
  description: "Курсова з ООП: фізика інерції та евристичний ШІ",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="uk">
      <body className="bg-slate-100 text-slate-900 antialiased">{children}</body>
    </html>
  );
}
