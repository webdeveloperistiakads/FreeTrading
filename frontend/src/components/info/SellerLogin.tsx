"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { login, requestOtp, verifyOtp } from "@/lib/auth/api";
import { useAuthStore } from "@/lib/auth/store";
import { AuthError, type User } from "@/lib/auth/types";
import { Controller } from "react-hook-form";
import { z } from "zod";
import { ArrowRight, EnvelopeSimple, Key, Phone, ShieldCheck, Star, Storefront } from "@phosphor-icons/react";
import { Link } from "@/lib/view-transitions";
import { LogoMark } from "@/components/brand/Logo";
import { Checkbox, OtpInput, PasswordInput, PhoneInput, SegmentedTabs, SubmitButton, TextInput, useFormKit, type FormStatus } from "@/components/forms";
import { useToast } from "@/components/ui/overlays";
import { fmtPhone } from "@/components/forms/PhoneInput";
import { bdPhone, phoneOrEmail } from "@/lib/validation";
import { sellerLogin as c } from "@/lib/content/footer-pages";
import { PageTitle } from "./parts";

const schema = z.object({ id: phoneOrEmail(c.errors.id), pw: z.string().min(1, c.errors.pw), keep: z.boolean() });

/** After any sign in: remember the user and open the Seller Center (?next= wins). */
function useSignedIn() {
  const router = useRouter();
  const push = useToast((s) => s.push);
  return (user: User) => {
    useAuthStore.getState().setUser(user);
    push(c.password.done);
    const next = new URLSearchParams(location.search).get("next");
    router.push(next && next.startsWith("/seller") ? next : "/seller");
  };
}

function PasswordForm() {
  const signedIn = useSignedIn();
  const { form, status, submit, ok, err } = useFormKit(schema, {
    defaultValues: { id: "", pw: "", keep: true },
    delay: 0,
    onSubmit: async (v) => {
      try {
        signedIn(await login(v.id, v.pw, v.keep));
      } catch (x) {
        const message = x instanceof AuthError ? x.message : c.errors.pw;
        form.setError(x instanceof AuthError && x.code === "no_account" ? "id" : "pw", { message });
        throw x;
      }
    },
  });
  const p = c.password;
  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <TextInput label={p.id} icon={EnvelopeSimple} autoComplete="username" placeholder={p.idPh} error={err("id")} valid={ok("id")} {...form.register("id")} />
      <Controller control={form.control} name="pw" render={({ field }) => (
        <PasswordInput label={p.pw} autoComplete="current-password" showLabel value={field.value} onChange={field.onChange} onBlur={field.onBlur} ref={field.ref} error={err("pw")}
          asideAction={<Link href="/help/account/forgot-password" className="ff-aside">{p.forgot}</Link>} />
      )} />
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Controller control={form.control} name="keep" render={({ field }) => <Checkbox label={p.keep} checked={field.value} onChange={(e) => field.onChange(e.target.checked)} />} />
        <span className="text-[0.78rem] text-muted">{p.shared}</span>
      </div>
      <SubmitButton block status={status} labels={{ idle: p.button, loading: p.signing, success: p.done }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
}

function OtpForm() {
  const signedIn = useSignedIn();
  const o = c.otp;
  const [phone, setPhone] = useState("");
  const [phoneErr, setPhoneErr] = useState("");
  const [sent, setSent] = useState<FormStatus | "step2">("idle");
  const [code, setCode] = useState("");
  const [codeErr, setCodeErr] = useState("");
  const [verify, setVerify] = useState<FormStatus>("idle");

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bdPhone().safeParse(phone).success) { setPhoneErr(c.errors.phone); return; }
    setPhoneErr("");
    setSent("loading");
    try {
      await requestOtp(phone, "login");
      setSent("step2");
    } catch (x) {
      setPhoneErr(x instanceof AuthError ? x.message : c.errors.phone);
      setSent("idle");
    }
  };
  const check = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\d{6}$/.test(code)) { setCodeErr(c.errors.code); return; }
    setCodeErr("");
    setVerify("loading");
    try {
      const { user } = await verifyOtp(phone, code, true, "login");
      if (user) signedIn(user);
    } catch (x) {
      setVerify("idle");
      setCodeErr(x instanceof AuthError ? x.message : c.errors.code);
      setCode("");
    }
  };

  if (sent !== "step2")
    return (
      <form onSubmit={send} noValidate className="grid gap-4">
        <PhoneInput label={o.phone} autoComplete="tel-national" value={phone} onChange={(d) => { setPhone(d); setPhoneErr(""); }} error={phoneErr} valid={!phoneErr && bdPhone().safeParse(phone).success} />
        <SubmitButton block status={sent === "idle" ? "idle" : sent} labels={{ idle: o.send, loading: o.sending, success: o.sent }} />
      </form>
    );
  return (
    <form onSubmit={check} noValidate className="grid gap-4">
      <OtpInput label={o.code} value={code} onChange={(v) => { setCode(v); setCodeErr(""); }} error={codeErr} sentTo={o.sentTo(`${fmtPhone(phone).slice(0, 5)} ••• ${phone.slice(-3)}`)} resendLabel={o.resend} resendNow={o.resendNow} onResend={() => { setCode(""); void requestOtp(phone, "login").catch(() => undefined); }}
        asideAction={<button type="button" className="ff-aside" onClick={() => { setSent("idle"); setCode(""); }}>{o.change}</button>} />
      <SubmitButton block status={verify} labels={{ idle: o.verify, loading: o.verifying, success: c.password.done }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
}

export function SellerLogin() {
  const [tab, setTab] = useState<"password" | "otp">("password");
  return (
    <div className="grid overflow-hidden rounded-[1.6rem] border border-line bg-surface min-[760px]:grid-cols-2 min-[760px]:min-h-[40rem]">
      <div className="grid content-center gap-5 p-6 sm:p-10">
        <div className="flex items-center gap-2.5"><LogoMark size="2.125rem" /><b className="text-[1.0625rem]"><span className="text-brand">Freya</span> Seller Center</b></div>
        <div>
          <span className="i-kicker">{c.meta.kicker}</span>
          <PageTitle accent={c.meta.accent} className="!text-[2rem]">{c.meta.h1}</PageTitle>
          <p className="i-lead !mt-2 !text-[0.9rem]">{c.meta.lead}</p>
        </div>
        <SegmentedTabs label={c.tabs.label} value={tab} onChange={setTab} tabs={[{ value: "password", label: c.tabs.password, icon: Key }, { value: "otp", label: c.tabs.otp, icon: Phone }]} />
        {tab === "password" ? <PasswordForm /> : <OtpForm />}
        <div className="flex items-center gap-3 text-[0.78rem] text-muted"><i className="h-px flex-1 bg-[var(--border)]" />{c.newTo}<i className="h-px flex-1 bg-[var(--border)]" /></div>
        <Link href="/seller/register" className="ff-btn ff-btn-secondary ff-btn-block"><Storefront size="1.15rem" aria-hidden="true" />{c.register}</Link>
        <p className="flex items-center gap-2.5 rounded-xl p-3 text-[0.8rem]" style={{ background: "color-mix(in srgb, var(--f-ok) 10%, transparent)" }}><ShieldCheck size="1.2rem" weight="fill" className="shrink-0 text-[var(--f-ok)]" aria-hidden="true" />{c.security}</p>
      </div>

      <aside className="relative hidden overflow-hidden p-10 text-white min-[760px]:grid min-[760px]:content-between" style={{ background: "#16191e" }}>
        <div aria-hidden="true" className="absolute inset-0" style={{ background: "radial-gradient(520px 340px at 90% 0%, rgba(248,107,27,.38), transparent 70%)" }} />
        <LogoMark size="15rem" className="pointer-events-none absolute -bottom-10 -right-10 opacity-[0.07]" />
        <div className="relative">
          <span className="i-kicker">{c.panel.kicker}</span>
          <p className="mt-5 max-w-[26rem] text-[1.75rem] font-extrabold leading-[1.15] tracking-tight">{c.panel.big}</p>
          <div className="mt-6 grid gap-2.5">
            {c.panel.cards.map(([t, v], i) => (
              <div key={t} className="flex items-center justify-between gap-3 rounded-2xl border border-white/10 bg-white/[0.06] px-4 py-3 backdrop-blur-md" style={{ marginLeft: `${i * 1.25}rem` }}>
                <span className="flex items-center gap-2.5 text-[0.85rem] font-semibold"><i className="size-2 rounded-full bg-brand" />{t}</span>
                <b className="text-[0.85rem] text-white/90">{v}</b>
              </div>
            ))}
          </div>
          <div className="mt-5 grid grid-cols-3 gap-3">
            {c.panel.kpis.map(([k, v]) => <div key={k} className="rounded-xl bg-white/5 p-3"><div className="text-[1.0625rem] font-extrabold">{v}</div><div className="text-[0.75rem] text-white/60">{k}</div></div>)}
          </div>
        </div>
        <figure className="relative mt-6 rounded-2xl border border-white/10 bg-white/5 p-5">
          <div className="flex gap-0.5 text-brand">{Array.from({ length: 5 }, (_, i) => <Star key={i} size="1rem" weight="fill" aria-hidden="true" />)}</div>
          <blockquote className="mt-2 text-[0.9062rem] leading-relaxed text-white/85">&ldquo;{c.panel.quote}&rdquo;</blockquote>
          <figcaption className="mt-3 text-[0.8125rem] font-bold">{c.panel.author}</figcaption>
        </figure>
      </aside>
    </div>
  );
}
