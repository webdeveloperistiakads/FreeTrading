"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Envelope, LockSimple } from "@phosphor-icons/react";
import { LogoMark } from "@/components/brand/Logo";
import { PasswordInput, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { ADMIN_PATH } from "@/config/admin";
import { login, logout } from "@/lib/auth/api";
import { useAuthStore } from "@/lib/auth/store";

/** Staff sign in with their personal account (email or phone). Customers are signed out again. */
export function AdminLogin() {
  const router = useRouter();
  const [id, setId] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!id.trim() || !password) return setError("Enter your email and password");
    setBusy(true);
    setError("");
    try {
      const user = await login(id.trim(), password, false);
      if (!user.roles?.some((r) => r === "admin" || r === "support" || r === "pharmacist")) {
        await logout();
        useAuthStore.getState().setUser(null);
        setError("This account has no staff access.");
        return;
      }
      useAuthStore.getState().setUser(user);
      const next = new URLSearchParams(location.search).get("next");
      router.push(next && next.startsWith(`${ADMIN_PATH}`) && !next.includes("/login") ? next : ADMIN_PATH);
    } catch (x) {
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <main id="main" className="grid min-h-screen content-center justify-items-center gap-5 bg-page p-5">
      <div className="grid justify-items-center gap-2">
        <div className="flex items-center gap-2.5"><LogoMark size="2.5rem" /><span className="text-[1.6rem] font-extrabold"><span className="text-brand">Freya</span> Trading</span></div>
        <p className="text-xs font-semibold uppercase tracking-[0.15em] text-muted">Staff access only</p>
      </div>
      <form onSubmit={submit} noValidate className="grid w-full max-w-[26rem] gap-4 rounded-[1.25rem] border border-line bg-surface p-7">
        <div>
          <h1 className="text-[1.5rem]">Sign in to the admin panel</h1>
          <p className="text-sm text-muted">Use your personal staff account.</p>
        </div>
        <TextInput label="Work email or phone" required icon={Envelope} autoComplete="username" value={id} onChange={(e) => setId(e.target.value)} />
        <PasswordInput label="Password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p role="alert" className="ff-err">{error}</p>}
        <Button type="submit" size="lg" loading={busy} disabled={busy}>Continue</Button>
      </form>
      <p className="flex max-w-[26rem] items-start gap-2 text-xs text-muted"><LockSimple size="1rem" className="mt-0.5 shrink-0" aria-hidden="true" />Locked for 15 minutes after 5 tries. Every sign-in is recorded with the address and device.</p>
    </main>
  );
}
