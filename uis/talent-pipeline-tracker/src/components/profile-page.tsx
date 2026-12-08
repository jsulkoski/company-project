"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import {
  clearAccessToken,
  getCurrentUser,
  type AuthUser,
  updateMyProfile,
} from "@/lib/auth";

export default function ProfilePage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void getCurrentUser()
      .then((result) => { if (active) setUser(result); })
      .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Could not load your profile."); })
      .finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, []);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    setError(null);
    setSuccess(null);
    const data = new FormData(event.currentTarget);
    try {
      const profile = await updateMyProfile({
        name: String(data.get("name") ?? "").trim(),
        phone: String(data.get("phone") ?? "").trim(),
        address: String(data.get("address") ?? "").trim(),
      });
      setUser((current) => current ? { ...current, profile } : current);
      setSuccess("Your profile has been updated.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not update your profile.");
    } finally {
      setSaving(false);
    }
  }

  function logout() {
    clearAccessToken();
    router.replace("/login");
    router.refresh();
  }

  return (
    <main className="page-shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="Back to talent pipeline">
          <span className="brand-mark" aria-hidden="true">N</span>
          <span><span className="brand-name">nexova</span><span className="brand-caption">People &amp; Talent</span></span>
        </Link>
        <div className="detail-actions">
          <Link className="button button-secondary" href="/">Talent pipeline</Link>
          <button className="button button-danger" type="button" onClick={logout}>Sign out</button>
        </div>
      </header>
      <section className="page-intro">
        <p className="eyebrow">Account management</p>
        <h1>Your profile</h1>
        <p>Manage the contact details linked to your Nexova account.</p>
      </section>

      {loading ? <div className="state-card" role="status"><span className="loading-line"><span className="spinner" /> Loading your profile…</span></div> : null}
      {error && <div className="state-card state-error" role="alert">{error}</div>}
      {success && <div className="state-card state-success" role="status">{success}</div>}
      {!loading && user && (
        <form className="form-card" onSubmit={save}>
          <div className="form-grid">
            <div className="form-field full-width">
              <label htmlFor="profile-email">Account email</label>
              <input className="control" id="profile-email" value={user.email} readOnly />
            </div>
            <ProfileField id="name" label="Full name" value={user.profile?.name ?? ""} required />
            <ProfileField id="phone" label="Phone" value={user.profile?.phone ?? ""} type="tel" />
            <ProfileField id="address" label="Address" value={user.profile?.address ?? ""} />
          </div>
          <div className="form-actions">
            <button className="button button-primary" type="submit" disabled={saving}>
              {saving ? "Saving…" : "Save profile"}
            </button>
          </div>
        </form>
      )}
    </main>
  );
}

function ProfileField({ id, label, value, type = "text", required = false }: {
  id: string;
  label: string;
  value: string;
  type?: string;
  required?: boolean;
}) {
  return (
    <div className="form-field">
      <label htmlFor={`profile-${id}`}>{label}{required ? " *" : ""}</label>
      <input className="control" id={`profile-${id}`} name={id} type={type} required={required} maxLength={id === "name" ? 120 : id === "phone" ? 40 : 300} defaultValue={value} />
    </div>
  );
}