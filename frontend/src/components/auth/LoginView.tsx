"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { ArrowRight, Key, Phone, User } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { Checkbox, PasswordInput, SegmentedTabs, SubmitButton, TextInput, useFormKit } from "@/components/forms";
import { login } from "@/lib/auth/mockApi";
import { AuthError } from "@/lib/auth/types";
import { phoneOrEmail } from "@/lib/validation";
import { AuthLockup, AuthShell, GoogleButton } from "./AuthShell";
import { OtpFlow } from "./OtpFlow";
import { finishAuth, withNext } from "./finish";

const schema = z.object({ id: phoneOrEmail("Enter a valid phone number or email"), pw: z.string().min(1, "Enter your password"), keep: z.boolean() });

function PasswordForm({ onDone }: { onDone: (u: Awaited<ReturnType<typeof login>>) => void }) {
  const [noAccount, setNoAccount] = useState(false);
  const { form, status, submit, ok, err } = useFormKit(schema, {
    defaultValues: { id: "", pw: "", keep: true },
    delay: 0,
    onSubmit: async (v) => {
      setNoAccount(false);
      try {
        onDone(await login(v.id, v.pw, v.keep));
      } catch (x) {
        if (x instanceof AuthError) {
          if (x.code === "no_account") { setNoAccount(true); form.setError("id", { message: "No account found for this number." }); }
          else form.setError("pw", { message: "Wrong password. Try again or log in with a code." });
        }
        throw x;
      }
    },
  });
  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <TextInput label="Phone number or email" required icon={User} autoComplete="username" placeholder="01712 345 678 or you@email.com" error={err("id")} valid={ok("id")} {...form.register("id")} />
      {noAccount && <Link href={withNext("/signup")} className="au-link -mt-2 justify-self-start">Create one?</Link>}
      <Controller control={form.control} name="pw" render={({ field }) => (
        <PasswordInput label="Password" required autoComplete="current-password" value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("pw")}
          asideAction={<Link href="/forgot-password" className="ff-aside">Forgot password?</Link>} />
      )} />
      <Controller control={form.control} name="keep" render={({ field }) => <Checkbox label="Keep me logged in" checked={field.value} onChange={(e) => field.onChange(e.target.checked)} />} />
      <SubmitButton block status={status} labels={{ idle: "Log in", loading: "Logging in…", success: "Logged in" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
}

export function LoginView() {
  const router = useRouter();
  const [tab, setTab] = useState<"password" | "otp">("password");
  const done = (user: Parameters<typeof finishAuth>[0]) => {
    const { dest } = finishAuth(user);
    router.replace(dest ?? "/");
  };
  return (
    <AuthShell panel="login">
      <AuthLockup />
      <div>
        <h1 className="au-title">Welcome back</h1>
        <p className="au-sub">Log in to add to cart, place orders and track them.</p>
      </div>
      <SegmentedTabs label="Log in method" value={tab} onChange={setTab} tabs={[{ value: "password", label: "Password", icon: Key }, { value: "otp", label: "One-time code", icon: Phone }]} />
      {tab === "password" ? (
        <PasswordForm onDone={done} />
      ) : (
        <OtpFlow purpose="login" sendLabel="Send code" verifyLabel="Verify and log in" onNoAccount={() => router.push(withNext("/signup"))} onVerified={(_p, u) => { if (u) done(u); }} />
      )}
      <div className="au-divider">or</div>
      <GoogleButton />
      <p className="au-foot">New to Freya? <Link href={withNext("/signup")}>Create an account</Link></p>
      <p className="au-foot !text-[0.78rem]">Are you a seller? <Link href="/seller/login">Go to Seller Center</Link></p>
    </AuthShell>
  );
}
