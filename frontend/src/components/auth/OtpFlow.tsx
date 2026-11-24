"use client";

import { forwardRef, useState } from "react";
import { ArrowRight } from "@phosphor-icons/react";
import { OtpInput, PhoneInput, SubmitButton, type FormStatus } from "@/components/forms";
import { fmtPhone } from "@/components/forms/PhoneInput";
import { DEMO_CODE, requestOtp, verifyOtp } from "@/lib/auth/mockApi";
import { AuthError, type User } from "@/lib/auth/types";
import { bdPhone } from "@/lib/validation";

export const maskPhone = (digits: string) => `${fmtPhone(digits).slice(0, 5)} ••• ${digits.slice(-3)}`;
export const DemoNote = () => (process.env.NODE_ENV === "development" ? <p className="au-demo">Demo code: {DEMO_CODE}</p> : null);

type Purpose = "login" | "signup" | "reset";

/** The 6-digit step: boxes, resend timer, "Change number", verify button. */
export function CodeStep({ phone, purpose, keep = true, verifyLabel = "Verify and continue", onVerified, onChangeNumber }: { phone: string; purpose: Purpose; keep?: boolean; verifyLabel?: string; onVerified: (user?: User) => void | Promise<void>; onChangeNumber: () => void }) {
  const [code, setCode] = useState("");
  const [err, setErr] = useState("");
  const [status, setStatus] = useState<FormStatus>("idle");
  const check = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\d{6}$/.test(code)) { setErr("The code is not correct"); return; }
    setErr("");
    setStatus("loading");
    try {
      const res = await verifyOtp(phone, code, keep);
      setStatus("success");
      await new Promise((r) => setTimeout(r, 450));
      await onVerified(res.user);
    } catch (x) {
      setStatus("idle");
      setErr(x instanceof AuthError ? x.message : "The code is not correct");
      setCode("");
    }
  };
  return (
    <form onSubmit={check} noValidate className="grid gap-4">
      <OtpInput
        label="6-digit code"
        value={code}
        onChange={(v) => { setCode(v); setErr(""); }}
        error={err}
        sentTo={`Sent by SMS to ${maskPhone(phone)}`}
        resendFrom={60}
        onResend={() => { setCode(""); void requestOtp(phone, purpose).catch(() => undefined); }}
        asideAction={<button type="button" className="ff-aside" onClick={onChangeNumber}>Change number</button>}
      />
      <DemoNote />
      <SubmitButton block status={status} labels={{ idle: verifyLabel, loading: "Verifying…", success: "Verified" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
}

/**
 * Phone number, then code. `before` and `after` add fields around the phone number (name, terms ...); `validate`
 * returns an error text to stop the send. Used by the log in tab, the pop-up and the forgot password page.
 */
export const OtpFlow = forwardRef<HTMLInputElement, {
  purpose: Purpose;
  keep?: boolean;
  sendLabel?: string;
  verifyLabel?: string;
  hint?: string;
  before?: React.ReactNode;
  after?: React.ReactNode;
  validate?: () => string | "";
  onVerified: (phone: string, user?: User) => void | Promise<void>;
  onNoAccount?: () => void;
  onPhoneTaken?: () => void;
  onCodeSent?: (phone: string) => void;
  initialPhone?: string;
}>(function OtpFlow({ purpose, keep, sendLabel = "Send code", verifyLabel, hint, before, after, validate, onVerified, onNoAccount, onPhoneTaken, onCodeSent, initialPhone = "" }, ref) {
  const [step, setStep] = useState<"phone" | "code">("phone");
  const [phone, setPhone] = useState(initialPhone);
  const [err, setErr] = useState("");
  const [code, setCode] = useState<AuthError["code"] | "">("");
  const [status, setStatus] = useState<FormStatus>("idle");

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    const v = validate?.() ?? "";
    if (v) return;
    if (!bdPhone().safeParse(phone).success) { setErr("Enter an 11 digit number starting with 01"); setCode(""); return; }
    setErr(""); setCode("");
    setStatus("loading");
    try {
      await requestOtp(phone, purpose);
      setStatus("success");
      await new Promise((r) => setTimeout(r, 400));
      setStep("code");
      setStatus("idle");
      onCodeSent?.(phone);
    } catch (x) {
      setStatus("idle");
      if (x instanceof AuthError) { setErr(x.message); setCode(x.code); } else setErr("Something went wrong. Try again.");
    }
  };

  if (step === "code")
    return <CodeStep phone={phone} purpose={purpose} keep={keep} verifyLabel={verifyLabel} onVerified={(u) => onVerified(phone, u)} onChangeNumber={() => setStep("phone")} />;

  return (
    <form onSubmit={send} noValidate className="grid gap-4">
      {before}
      <PhoneInput ref={ref} label="Phone number" required value={phone} onChange={(d) => { setPhone(d); setErr(""); setCode(""); }} error={err} hint={hint} valid={!err && bdPhone().safeParse(phone).success} />
      {code === "no_account" && onNoAccount && <button type="button" className="au-link -mt-2 justify-self-start" onClick={onNoAccount}>Create one?</button>}
      {code === "phone_taken" && onPhoneTaken && <button type="button" className="au-link -mt-2 justify-self-start" onClick={onPhoneTaken}>Log in instead?</button>}
      {after}
      <SubmitButton block status={status} labels={{ idle: sendLabel, loading: "Sending…", success: "Sent" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
});
