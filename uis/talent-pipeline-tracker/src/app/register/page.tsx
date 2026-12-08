import { Suspense } from "react";
import AuthForm from "@/components/auth-form";

export default function RegisterPage() {
  return <Suspense fallback={<main className="page-shell"><p className="state-card">Loading registration…</p></main>}><AuthForm mode="register" /></Suspense>;
}