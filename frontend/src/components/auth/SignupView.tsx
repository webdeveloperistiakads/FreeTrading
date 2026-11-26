"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { ArrowRight, Check, DeviceMobile, EnvelopeSimple, ShieldCheck, User } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { Button, Checkbox, FormSuccess, PasswordInput, PhoneInput, SubmitButton, TextInput, useFormKit } from "@/components/forms";
import { requestOtp, signup } from "@/lib/auth/api";
import { AuthError } from "@/lib/auth/types";
import type { PendingResult } from "@/lib/auth/pendingAction";
import { readPending } from "@/lib/auth/pendingAction";
import { bdPhone, password } from "@/lib/validation";
import { AuthLockup, AuthShell, GoogleButton } from "./AuthShell";
import { CodeStep, maskPhone } from "./OtpFlow";
import { finishAuth, withNext } from "./finish";

const schema = z.object({
  name: z.string().trim().min(2, "Please enter your full name").max(60, "Please enter your full name").regex(/^[\p{L}\s.'-]+$/u, "Please enter your full name"),
  phone: bdPhone("Enter an 11 digit number starting with 01"),
  email: z.string().trim().email("Enter a valid email address").or(z.literal("")),
  password: password("Use at least 8 characters"),
  terms: z.boolean().refine((v) => v, "Please accept the Terms to continue"),
  sms: z.boolean(),
});

function Steps({ step }: { step: 1 | 2 | 3 }) {
  const items = ["Your details", "Verify phone", "Done"];
  return (
    <ol className="au-steps" aria-label="Sign up steps">
      {items.map((t, i) => {
        const n = i + 1;
        const s = n < step ? "done" : n === step ? "now" : "todo";
        return (
          <li key={t} className="contents">
            <span className="au-step" data-s={s} aria-current={s === "now" ? "step" : undefined}><i>{s === "done" ? <Check size="0.85rem" weight="bold" /> : n}</i><span>{t}</span></span>
            {i < items.length - 1 && <span className="au-step-line" data-on={n < step} aria-hidden="true" />}
          </li>
        );
      })}
    </ol>
  );
}

export function SignupView() {
  const router = useRouter();
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [taken, setTaken] = useState(false);
  const [result, setResult] = useState<PendingResult | null>(null);
  const [preview] = useState(() => (typeof window === "undefined" ? null : readPending()?.preview ?? null));
  const kit = useFormKit(schema, {
    defaultValues: { name: "", phone: "", email: "", password: "", terms: false, sms: false },
    delay: 0,
    onSubmit: async (v) => {
      setTaken(false);
      try {
        await requestOtp(v.phone, "signup");
      } catch (x) {
        if (x instanceof AuthError && x.code === "phone_taken") { setTaken(true); kit.form.setError("phone", { message: "This number already has an account." }); }
        throw x;
      }
      setStep(2);
    },
  });
  const { form, status, submit, ok, err } = kit;
  const v = form.getValues();
  const first = v.name.trim().split(" ")[0] ?? "";

  const verified = async () => {
    const user = await signup({ name: v.name, phone: v.phone, email: v.email, password: v.password, marketingSms: v.sms });
    const { result: r } = finishAuth(user, { toast: false });
    setResult(r);
    setStep(3);
  };
  const next = (p: string) => new URLSearchParams(location.search).get("next") ?? p;

  return (
    <AuthShell panel={step === 1 ? "signup1" : step === 2 ? "signup2" : "signup3"}>
      <AuthLockup />
      <Steps step={step} />

      {step === 1 && (
        <>
          <div>
            <h1 className="au-title">Create your account</h1>
            <p className="au-sub">It takes less than a minute. No card needed.</p>
          </div>
          <form onSubmit={submit} noValidate className="grid gap-4">
            <TextInput label="Full name" required icon={User} autoComplete="name" placeholder="e.g. Nusrat Jahan" error={err("name")} valid={ok("name")} {...form.register("name")} />
            <Controller control={form.control} name="phone" render={({ field }) => (
              <PhoneInput label="Phone number" required hint="We send a code to verify it" value={field.value} onChange={(d) => { field.onChange(d); setTaken(false); }} onBlur={field.onBlur} ref={field.ref} error={err("phone")} valid={ok("phone")} />
            )} />
            {taken && <Link href={withNext("/login")} className="au-link -mt-2 justify-self-start">Log in instead?</Link>}
            <TextInput label="Email" optional icon={EnvelopeSimple} type="email" autoComplete="email" placeholder="you@email.com" hint="For order receipts and invoices" error={err("email")} valid={ok("email")} {...form.register("email")} />
            <Controller control={form.control} name="password" render={({ field }) => (
              <PasswordInput label="Create password" required showStrength autoComplete="new-password" value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("password")} />
            )} />
            <Controller control={form.control} name="terms" render={({ field }) => (
              <div className="grid gap-1.5">
                <Checkbox checked={field.value} onChange={(e) => field.onChange(e.target.checked)} aria-invalid={err("terms") ? true : undefined}
                  label={<span>I agree to the <Link href="/terms" target="_blank" className="au-link">Terms</Link> and <Link href="/privacy" target="_blank" className="au-link">Privacy policy</Link></span>} />
                {err("terms") && <p role="alert" className="ff-err">{err("terms")}</p>}
              </div>
            )} />
            <Controller control={form.control} name="sms" render={({ field }) => <Checkbox checked={field.value} onChange={(e) => field.onChange(e.target.checked)} label="Send me deals and offers by SMS" />} />
            <SubmitButton block status={status} labels={{ idle: "Create account", loading: "Sending code…", success: "Code sent" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
          </form>
          <div className="au-divider">or</div>
          <GoogleButton />
          <p className="au-foot">Already have an account? <Link href={withNext("/login")}>Log in</Link></p>
        </>
      )}

      {step === 2 && (
        <>
          <div className="grid justify-items-start gap-4">
            <span className="au-phone-ring"><DeviceMobile size="2rem" weight="duotone" aria-hidden="true" /></span>
            <div>
              <h1 className="au-title">Verify your phone</h1>
              <p className="au-sub">We sent a 6 digit code to <b className="text-ink">{maskPhone(v.phone)}</b></p>
            </div>
          </div>
          <CodeStep phone={v.phone} purpose="signup" verifyLabel="Verify and create account" onVerified={verified} onChangeNumber={() => setStep(1)} />
          <p className="au-note"><ShieldCheck size="1.2rem" weight="fill" aria-hidden="true" />Freya will never call you to ask for this code. Do not share it with anyone.</p>
        </>
      )}

      {step === 3 && (
        <FormSuccess title={`Welcome to Freya, ${first}!`} message="Your account is ready.">
          {result?.addedToCart && preview && (
            <div className="au-cartrow">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {preview.image && <img src={preview.image} alt="" />}
              <div><b>We added {preview.title} to your cart</b></div>
              <span className="au-pill"><Check size="0.75rem" weight="bold" aria-hidden="true" />In cart</span>
            </div>
          )}
          {result?.addedToCart ? (
            <>
              <Button onClick={() => router.push(next(result.action.returnTo || "/"))}>Keep shopping</Button>
              <Button variant="primary" onClick={() => router.push("/cart")}>Go to cart</Button>
            </>
          ) : next("").startsWith("/seller") ? (
            <Button variant="primary" onClick={() => router.push(next("/seller"))}>Continue to your shop</Button>
          ) : result?.redirect ? (
            <Button variant="primary" onClick={() => router.push(next(result.redirect ?? "/"))}>Continue</Button>
          ) : (
            <>
              <Button onClick={() => router.push(next("/"))}>Start shopping</Button>
              <Button variant="primary" onClick={() => router.push("/account/orders")}>Go to my account</Button>
            </>
          )}
        </FormSuccess>
      )}
    </AuthShell>
  );
}
