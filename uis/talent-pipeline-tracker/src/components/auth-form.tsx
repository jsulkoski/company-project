"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";
import {
  getFieldErrors,
  login,
  register,
  storeAccessToken,
} from "@/lib/auth";

type AuthMode = "login" | "register";

export default function AuthForm({ mode }: { mode: AuthMode }) {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setFieldErrors({});
    setBusy(true);
    const data = new FormData(event.currentTarget);
    const email = String(data.get("email") ?? "").trim();
    const password = String(data.get("password") ?? "");

    try {
      if (mode === "register") {
        const confirmation = String(data.get("confirm_password") ?? "");
        if (password !== confirmation) {
          setFieldErrors({ confirm_password: "Passwords do not match." });
          return;
        }
        await register({
          email,
          password,
          name: String(data.get("name") ?? "").trim(),
          phone: String(data.get("phone") ?? "").trim(),
          address: String(data.get("address") ?? "").trim(),
        });
      }

      const token = await login(email, password);
      storeAccessToken(token);
      const next = searchParams.get("next");
      const safeNext = next?.startsWith("/") && !next.startsWith("//") ? next : "/";
      router.replace(safeNext);
      router.refresh();
    } catch (cause) {
      const details = getFieldErrors(cause);
      setFieldErrors(details);
      if (!Object.keys(details).length) {
        setError(cause instanceof Error ? cause.message : "We could not complete your request. Please try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  const isRegister = mode === "register";

  return (
    <main className="page-shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="Nexova Talent Pipeline">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span><span className="brand-name">nexova</span><span className="brand-caption">People &amp; Talent</span></span>
        </Link>
      </header>
      <form className="form-card" onSubmit={submit} noValidate>
        <p className="eyebrow">People &amp; Talent · Secure access</p>
        <h1>{isRegister ? "Create your account" : "Welcome back"}</h1>
        <p className="form-hint">{isRegister ? "Register for the Nexova talent pipeline." : "Sign in to manage the talent pipeline."}</p>

        {error && <div className="state-card state-error" role="alert">{error}</div>}
        <div className="form-grid">
          {isRegister && <>
            <Field id="name" label="Full name" required error={fieldErrors.name} />
            <Field id="phone" label="Phone" type="tel" error={fieldErrors.phone} />
            <Field id="address" label="Address" error={fieldErrors.address} />
          </>}
          <Field id="email" label="Email" type="email" required error={fieldErrors.email} autoComplete="email" />
          <Field id="password" label="Password" type="password" required error={fieldErrors.password} autoComplete={isRegister ? "new-password" : "current-password"} />
          {isRegister && <Field id="confirm_password" label="Confirm password" type="password" required error={fieldErrors.confirm_password} autoComplete="new-password" />}
        </div>
        {fieldErrors.__form && <p className="form-error" role="alert">{fieldErrors.__form}</p>}
        <div className="form-actions">
          <button className="button button-primary" type="submit" disabled={busy}>
            {busy ? "Please wait…" : isRegister ? "Create account" : "Sign in"}
          </button>
          <Link className="button button-secondary" href={isRegister ? "/login" : "/register"}>
            {isRegister ? "I already have an account" : "Create an account"}
          </Link>
        </div>
      </form>
    </main>
  );
}

function Field({
  id,
  label,
  type = "text",
  required = false,
  error,
  autoComplete,
}: {
  id: string;
  label: string;
  type?: string;
  required?: boolean;
  error?: string;
  autoComplete?: string;
}) {
  const inputId = `auth-${id}`;
  const errorId = `${inputId}-error`;
  return (
    <div className="form-field">
      <label htmlFor={inputId}>{label}{required ? " *" : ""}</label>
      <input
        className="control"
        id={inputId}
        name={id}
        type={type}
        required={required}
        maxLength={id === "password" || id === "confirm_password" ? 128 : id === "address" ? 300 : 254}
        autoComplete={autoComplete}
        aria-invalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
      />
      {error && <span id={errorId} className="form-error" role="alert">{error}</span>}
    </div>
  );
}