"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Envelope, LockSimple } from "@phosphor-icons/react";
import { LogoMark } from "@/components/brand/Logo";
import { PasswordInput, TextInput } from "@/components/forms";
import { Button } from "@/components/ui/button";
import { ADMIN_PATH } from "@/config/admin";
import { ApiError } from "@/lib/api/client";
import { confirmAuthenticator, staffCode, staffSignIn, startAuthenticator, type AuthenticatorSetup } from "@/lib/api/staff";

type Step = { name: "password" } | { name: "code" } | { name: "setup"; setup: AuthenticatorSetup } | { name: "recovery"; codes: string[] };

const TITLES: Record<Step["name"], [string, string]> = {
  password: ["Sign in to the admin panel", "Use your personal staff account."],
  code: ["Two-factor code", "The six digits from your authenticator app, or one recovery code."],
  setup: ["Set up two-factor", "Every staff account needs it. Scan the picture with an authenticator app, then type the six digits it shows."],
  recovery: ["Save your recovery codes", "Each one works once if you lose your phone. They are not shown again."],
};

/**
 * Staff sign in with their personal account in two steps: password, then the authenticator app.
 * TEMPORARY plain version until the new admin screens.
 */
export function AdminLogin() {
  const router = useRouter();
  const [step, setStep] = useState<Step>({ name: "password" });
  const [id, setId] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const enter = () => {
    const next = new URLSearchParams(location.search).get("next");
    router.push(next && next.startsWith(`${ADMIN_PATH}`) && !next.includes("/login") ? next : ADMIN_PATH);
  };

  const go = async () => {
    if (step.name === "password") {
      if (!id.trim() || !password) return setError("Enter your email and password");
      const answer = await staffSignIn(id.trim(), password);
      setPassword("");
      setStep(answer.next === "enrol" ? { name: "setup", setup: await startAuthenticator() } : { name: "code" });
    } else if (step.name === "code") {
      await staffCode(code.trim());
      enter();
    } else if (step.name === "setup") {
      const done = await confirmAuthenticator(code.trim());
      setStep({ name: "recovery", codes: done.recovery_codes ?? [] });
    } else {
      enter();
    }
    setCode("");
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await go();
    } catch (x) {
      // the half done sign in ran out: start again
      if (x instanceof ApiError && (x.code === "not_logged_in" || x.code === "sign_in_failed")) setStep({ name: "password" });
      setError((x as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const [title, text] = TITLES[step.name];
  return (
    <main id="main" className="grid min-h-screen content-center justify-items-center gap-5 bg-page p-5">
      <div className="grid justify-items-center gap-2">
        <div className="flex items-center gap-2.5"><LogoMark size="2.5rem" /><span className="text-[1.6rem] font-extrabold"><span className="text-brand">Freya</span> Trading</span></div>
        <p className="text-xs font-semibold uppercase tracking-[0.15em] text-muted">Staff access only</p>
      </div>
      <form onSubmit={submit} noValidate className="grid w-full max-w-[26rem] gap-4 rounded-[1.25rem] border border-line bg-surface p-7">
        <div>
          <h1 className="text-[1.5rem]">{title}</h1>
          <p className="text-sm text-muted">{text}</p>
        </div>
        {step.name === "password" && (
          <>
            <TextInput label="Work email or phone" required icon={Envelope} autoComplete="username" value={id} onChange={(e) => setId(e.target.value)} />
            <PasswordInput label="Password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
          </>
        )}
        {step.name === "setup" && (
          <div className="grid justify-items-center gap-2">
            {/* a data address made by our own server, not a remote picture */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={step.setup.qr_image} alt="QR code for the authenticator app" width={192} height={192} className="rounded-lg bg-white p-2" />
            <p className="text-center text-xs text-muted">Cannot scan? Type this key into the app:<br /><code className="break-all text-sm font-semibold">{step.setup.secret}</code></p>
          </div>
        )}
        {(step.name === "code" || step.name === "setup") && (
          <TextInput label={step.name === "code" ? "Code" : "Six digit code"} required autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} />
        )}
        {step.name === "recovery" && (
          <ul className="grid grid-cols-2 gap-1 rounded-lg bg-page p-3 font-mono text-sm">
            {step.codes.map((c) => <li key={c}>{c}</li>)}
          </ul>
        )}
        {error && <p role="alert" className="ff-err">{error}</p>}
        <Button type="submit" size="lg" loading={busy} disabled={busy}>{step.name === "recovery" ? "I saved them, continue" : "Continue"}</Button>
      </form>
      <p className="flex max-w-[26rem] items-start gap-2 text-xs text-muted"><LockSimple size="1rem" className="mt-0.5 shrink-0" aria-hidden="true" />Locked for 15 minutes after 5 tries. Every sign-in is recorded with the address and device.</p>
    </main>
  );
}
