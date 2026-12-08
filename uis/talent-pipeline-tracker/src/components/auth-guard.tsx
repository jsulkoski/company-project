"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { AuthApiError, clearAccessToken, getCurrentUser, getAccessToken, redirectToLogin } from "@/lib/auth";

export default function AuthGuard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [authorizedPath, setAuthorizedPath] = useState<string | null>(null);
  const isPublicAuthPage = pathname === "/login" || pathname === "/register";

  useEffect(() => {
    if (isPublicAuthPage) return;
    if (!getAccessToken()) {
      const next = `${window.location.pathname}${window.location.search}`;
      router.replace(`/login?next=${encodeURIComponent(next)}`);
      return;
    }
    let active = true;
    void getCurrentUser()
      .then(() => { if (active) setAuthorizedPath(pathname); })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof AuthApiError && error.status === 401) {
          redirectToLogin();
          return;
        }
        // Keep a valid local session usable during a temporary network outage;
        // protected API calls will show their own connection errors.
        setAuthorizedPath(pathname);
      });
    return () => { active = false; };
  }, [isPublicAuthPage, pathname, router]);

  function logout() {
    clearAccessToken();
    router.replace("/login");
    router.refresh();
  }

  if (isPublicAuthPage) return <>{children}</>;

  if (authorizedPath !== pathname) {
    return <main className="page-shell"><p className="state-card" role="status">Checking your session…</p></main>;
  }

  return <>
    <nav className="account-nav" aria-label="Account navigation">
      <Link href="/account/profile" className="account-nav-link">My profile</Link>
      <button type="button" className="account-nav-link account-nav-button" onClick={logout}>Sign out</button>
    </nav>
    {children}
  </>;
}