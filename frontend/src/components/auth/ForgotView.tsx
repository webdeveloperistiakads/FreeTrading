"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { FormSuccess, PasswordInput, SubmitButton, Button, type FormStatus } from "@/components/forms";
import { resetPassword } from "@/lib/auth/api";
import { AuthError } from "@/lib/auth/types";
import { password as pw } from "@/lib/validation";
import { AuthLockup, AuthShell } from "./AuthShell";
import { OtpFlow } from "./OtpFlow";
import { finishAuth, withNext } from "./finish";

/** Phone, then code, then a new password. Ends logged in. */
export function ForgotView() {
  const router = useRouter();
  const [step, setStep] = useState<"phone" | "pass" | "done">("phone");
  const [phone, setPhone] = useState("");
  const [value, setValue] = useState("");
  const [err, setErr] = useState("");
  const [status, setStatus] = useState<FormStatus>("idle");
  const [dest, setDest] = useState("/");

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    const r = pw("Use at least 8 characters").safeParse(value);
    if (!r.success) { setErr(r.error.issues[0]?.message ?? ""); return; }
    setErr("");
    setStatus("loading");
    let user;
    try {
      user = await resetPassword(phone, value);
    } catch (x) {
      setStatus("idle");
      if (x instanceof AuthError && (x.code === "code_expired" || x.code === "too_many")) {
        setStep("phone"); // the code ran out while choosing a password: start again
        return;
      }
      setErr(x instanceof AuthError ? x.message : "Something went wrong. Try again.");
      return;
    }
    setStatus("success");
    const { dest: d } = finishAuth(user, { toast: false });
    setDest(d ?? "/");
    setTimeout(() => setStep("done"), 500);
  };

  return (
    <AuthShell panel="login">
      <AuthLockup />
      {step === "phone" && (
        <>
          <div>
            <h1 className="au-title">Forgot your password?</h1>
            <p className="au-sub">Enter your phone number. We send a code, then you choose a new password.</p>
          </div>
          <OtpFlow purpose="reset" sendLabel="Send code" verifyLabel="Verify and continue" onNoAccount={() => router.push(withNext("/signup"))} onVerified={(p) => { setPhone(p); setStep("pass"); }} />
          <p className="au-foot"><Link href={withNext("/login")}>Back to log in</Link></p>
        </>
      )}
      {step === "pass" && (
        <>
          <div>
            <h1 className="au-title">Choose a new password</h1>
            <p className="au-sub">Use at least 8 characters.</p>
          </div>
          <form onSubmit={save} noValidate className="grid gap-4">
            <PasswordInput label="New password" required showStrength autoComplete="new-password" value={value} onChange={(e) => { setValue(e.target.value); setErr(""); }} error={err} />
            <SubmitButton block status={status} labels={{ idle: "Save password", loading: "Saving…", success: "Saved" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
          </form>
        </>
      )}
      {step === "done" && (
        <FormSuccess title="Password changed" message="Password changed. You are logged in.">
          <Button variant="primary" onClick={() => router.replace(dest)}>Continue</Button>
        </FormSuccess>
      )}
    </AuthShell>
  );
}
