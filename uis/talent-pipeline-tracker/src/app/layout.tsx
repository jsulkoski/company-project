import type { Metadata } from "next";
import { Suspense } from "react";
import AuthGuard from "@/components/auth-guard";
import "./globals.css";

export const metadata: Metadata = {
  title: "Talent Pipeline | Nexova",
  description: "Candidate management for Nexova People & Talent.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en">
      <body><Suspense fallback={<main className="page-shell"><p className="state-card">Checking your session…</p></main>}><AuthGuard>{children}</AuthGuard></Suspense></body>
    </html>
  );
}
