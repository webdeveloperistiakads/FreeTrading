"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import * as Dialog from "@radix-ui/react-dialog";
import { ArrowRight, Handbag, Heart, Lock, Key, User, X } from "@phosphor-icons/react";
import { Checkbox, PasswordInput, SegmentedTabs, SubmitButton, TextInput } from "@/components/forms";
import { Link } from "@/lib/view-transitions";
import { Money } from "@/components/ui/money";
import { login, signup } from "@/lib/auth/api";
import { useAuthStore } from "@/lib/auth/store";
import { AuthError } from "@/lib/auth/types";
import { GoogleButton } from "./AuthShell";
import { OtpFlow } from "./OtpFlow";
import { finishAuth } from "./finish";
import "./auth.css";

type Tab = "login" | "signup";

const copy = {
  cart: { icon: Handbag, title: "Log in to add to cart", text: "Your item is saved. We will add it to your cart right after you log in." },
  order: { icon: Lock, title: "Log in to place your order", text: "Your cart is saved. You will come straight back to checkout." },
  form: { icon: Lock, title: "Log in to place your order", text: "You will come straight back to this page to confirm your order." },
  wish: { icon: Heart, title: "Log in to save to your wishlist", text: "Your pick is saved. We will add it to your wishlist right after you log in." },
  rx: { icon: Key, title: "Log in to upload your prescription", text: "Your prescription is private: only you and our pharmacists can see it." },
} as const;

/** Password login inside the pop-up (the "Use a password instead" path). */
function PasswordLogin({ onDone }: { onDone: (u: Parameters<typeof finishAuth>[0]) => void }) {
  const [id, setId] = useState("");
  const [pw, setPw] = useState("");
  const [errs, setErrs] = useState<{ id?: string; pw?: string }>({});
  const [status, setStatus] = useState<"idle" | "loading" | "success">("idle");
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const idOk = /^01[3-9]\d{8}$/.test(id.replace(/\D/g, "")) || /^\S+@\S+\.\S+$/.test(id.trim());
    if (!idOk) return setErrs({ id: "Enter a valid phone number or email" });
    if (!pw) return setErrs({ pw: "Enter your password" });
    setErrs({});
    setStatus("loading");
    try {
      const u = await login(id, pw, true);
      setStatus("success");
      setTimeout(() => onDone(u), 350);
    } catch (x) {
      setStatus("idle");
      setErrs(x instanceof AuthError && x.code === "no_account" ? { id: "No account found for this number." } : { pw: x instanceof AuthError ? x.message : "Wrong password. Try again or log in with a code." });
    }
  };
  return (
    <form onSubmit={submit} noValidate className="grid gap-4">
      <TextInput label="Phone number or email" required icon={User} autoComplete="username" value={id} onChange={(e) => { setId(e.target.value); setErrs({}); }} error={errs.id} />
      <PasswordInput label="Password" required autoComplete="current-password" value={pw} onChange={(e) => { setPw(e.target.value); setErrs({}); }} error={errs.pw} asideAction={<Link href="/forgot-password" className="ff-aside">Forgot password?</Link>} />
      <SubmitButton block status={status} labels={{ idle: "Log in", loading: "Logging in…", success: "Logged in" }} icon={<ArrowRight size="1.15rem" weight="bold" />} />
    </form>
  );
}

/** Create account inside the pop-up: name + phone + terms, then the code. A password can be added later in My account. */
function CreateAccount({ onDone, goLogin }: { onDone: (u: Parameters<typeof finishAuth>[0]) => void; goLogin: () => void }) {
  const [name, setName] = useState("");
  const [nameErr, setNameErr] = useState("");
  const [terms, setTerms] = useState(false);
  const [termsErr, setTermsErr] = useState("");
  const phoneRef = useRef<HTMLInputElement>(null);
  const validate = () => {
    const n = name.trim().length >= 2 && /^[\p{L}\s.'-]+$/u.test(name.trim());
    setNameErr(n ? "" : "Please enter your full name");
    setTermsErr(terms ? "" : "Please accept the Terms to continue");
    return n && terms ? "" : "bad";
  };
  return (
    <OtpFlow
      ref={phoneRef}
      purpose="signup"
      sendLabel="Continue"
      verifyLabel="Verify and continue"
      validate={validate}
      onPhoneTaken={goLogin}
      before={<TextInput label="Full name" required icon={User} autoComplete="name" placeholder="e.g. Nusrat Jahan" value={name} onChange={(e) => { setName(e.target.value); setNameErr(""); }} error={nameErr} />}
      after={
        <div className="grid gap-1.5">
          <Checkbox checked={terms} onChange={(e) => { setTerms(e.target.checked); setTermsErr(""); }} label={<span>I agree to the <Link href="/terms" target="_blank" className="au-link">Terms</Link> and <Link href="/privacy" target="_blank" className="au-link">Privacy policy</Link></span>} />
          {termsErr && <p role="alert" className="ff-err">{termsErr}</p>}
        </div>
      }
      onVerified={async (phone) => onDone(await signup({ name, phone }))}
    />
  );
}

/** "Log in to continue": opened by requireAuth() over the current page. Bottom sheet on phones. */
export function AuthGate() {
  const router = useRouter();
  const { open, action } = useAuthStore((s) => s.gate);
  const close = useAuthStore((s) => s.closeGate);
  const [tab, setTab] = useState<Tab>("login");
  const [pwMode, setPwMode] = useState(false);
  const phoneRef = useRef<HTMLInputElement>(null);

  useEffect(() => { if (open) { setTab("login"); setPwMode(false); } }, [open]);

  const kind = action?.type === "add_to_cart" ? "cart" : action?.type === "wishlist" ? "wish" : action?.type === "order" ? "form" : action?.type === "prescription" ? "rx" : "order";
  const c = copy[kind];
  const showProduct = (action?.type === "add_to_cart" || action?.type === "buy_now") && action.preview;

  const done = (user: Parameters<typeof finishAuth>[0]) => {
    const { result, dest } = finishAuth(user, { toast: result0(action) });
    close();
    if (result?.redirect) router.push(result.redirect);
    else if (dest && dest !== `${location.pathname}${location.search}`) router.push(dest);
  };

  return (
    <Dialog.Root open={open} onOpenChange={(o) => { if (!o) close(); }}>
      <Dialog.Portal>
        <Dialog.Overlay className="au-overlay" />
        <Dialog.Content className="au-gate" aria-describedby="au-gate-desc" onOpenAutoFocus={(e) => { e.preventDefault(); phoneRef.current?.focus(); }}>
          <span className="au-handle" aria-hidden="true" />
          <Dialog.Close className="au-gate-x" aria-label="Close"><X size="1.1rem" /></Dialog.Close>
          <div className="au-gate-head">
            <span className="ff-card-ico"><c.icon size="1.5rem" weight="bold" aria-hidden="true" /></span>
            <div>
              <Dialog.Title className="au-gate-t">{c.title}</Dialog.Title>
              <Dialog.Description id="au-gate-desc" className="au-gate-d">{c.text}</Dialog.Description>
            </div>
          </div>

          {showProduct && action?.preview && (
            <div className="au-cartrow mb-4 !max-w-none">
              {/* eslint-disable-next-line @next/next/no-img-element */}
              {action.preview.image && <img src={action.preview.image} alt="" />}
              <div><b className="line-clamp-2">{action.preview.title}</b><small className="text-muted">Qty {action.qty ?? 1}{action.preview.price ? <> · <Money amount={action.preview.price * (action.qty ?? 1)} /></> : null}</small></div>
              <span className="au-pill heart"><Heart size="0.8rem" weight="fill" aria-hidden="true" />Saved</span>
            </div>
          )}

          <div className="grid gap-4">
            <SegmentedTabs label="Log in or create account" value={tab} onChange={(t) => { setTab(t); setPwMode(false); }} tabs={[{ value: "login", label: "Log in", icon: Key }, { value: "signup", label: "Create account", icon: User }]} />
            {tab === "login" ? (
              pwMode ? (
                <>
                  <PasswordLogin onDone={done} />
                  <button type="button" className="au-link justify-self-center" onClick={() => setPwMode(false)}>Use a code instead</button>
                </>
              ) : (
                <>
                  <OtpFlow ref={phoneRef} purpose="login" sendLabel="Continue" verifyLabel="Verify and continue" hint="We will send you a one-time code. No password needed." onNoAccount={() => setTab("signup")} onVerified={(_p, u) => { if (u) done(u); }} />
                  <button type="button" className="au-link justify-self-center" onClick={() => setPwMode(true)}>Use a password instead? Log in with password</button>
                </>
              )
            ) : (
              <CreateAccount onDone={done} goLogin={() => setTab("login")} />
            )}
            <div className="au-divider">or</div>
            <GoogleButton />
            <button type="button" className="au-link justify-self-center" onClick={close}>Keep browsing</button>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

/** For add to cart the item toast says it all; for other actions say hello. */
function result0(action: ReturnType<typeof useAuthStore.getState>["gate"]["action"]) {
  return action?.type === "add_to_cart" || action?.type === "wishlist" ? false : undefined;
}
