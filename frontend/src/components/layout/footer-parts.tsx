"use client";

import { useEffect, useRef, useState } from "react";
import { animate, motion, useMotionValue, useReducedMotion, useSpring, useTransform, type AnimationPlaybackControls, type MotionValue } from "framer-motion";
import { siFacebook, siInstagram, siMastercard, siVisa, siWhatsapp, siYoutube } from "simple-icons";
import { Link } from "@/lib/view-transitions";
import { placeholders } from "@/config/site";
import { ArrowUp, CaretDown, Check, EnvelopeSimple, Phone } from "@/components/ui/icons";
import { LiquidButton } from "@/components/ui/LiquidButton";
import { cn } from "@/lib/utils";

/* ----------------------------------------------------------------------------------------------------------------
   3D floating icon tile. On hover or keyboard focus it lifts towards the user, does ONE coin spin on the Y axis,
   then keeps floating (a gentle bob plus a slow tilt) and also follows the mouse. The tile fills with the brand colour,
   a glossy streak sweeps across once, the shadow underneath widens, a coloured glow appears and a tooltip floats above.
   Only transform, opacity and filter are animated. Reduced motion: no spin, float, lift or tilt, only the colour fill.
   ---------------------------------------------------------------------------------------------------------------- */
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));

export interface TileBrand {
  label: string;
  fill: string; // CSS background for the filled state
  glow: string; // colour of the glow behind the tile
}

export const BRANDS = {
  facebook: { label: "Facebook", fill: "#1877F2", glow: "#1877F2" },
  instagram: { label: "Instagram", fill: "linear-gradient(45deg,#F58529,#DD2A7B,#8134AF,#515BD4)", glow: "#DD2A7B" },
  youtube: { label: "YouTube", fill: "#FF0000", glow: "#FF0000" },
  whatsapp: { label: "WhatsApp", fill: "#25D366", glow: "#25D366" },
  call: { label: "Call", fill: "#F86B1B", glow: "#F86B1B" },
  email: { label: "Email", fill: "#F86B1B", glow: "#F86B1B" },
} satisfies Record<string, TileBrand>;

function Tile3D({ brand, active, mx, my, size = 52, tip, children }: { brand: TileBrand; active: boolean; mx: MotionValue<number>; my: MotionValue<number>; size?: number; tip?: string; children: React.ReactNode }) {
  const big = size >= 48;
  const LY = big ? -8 : -5; // lift towards the user: smaller tiles lift less
  const LZ = big ? 24 : 14;
  const reduce = useReducedMotion();
  const lift = useSpring(0, { stiffness: 320, damping: 22 });
  const zLift = useSpring(0, { stiffness: 320, damping: 22 });
  const spin = useMotionValue(0);
  const floatY = useMotionValue(0);
  const idleX = useMotionValue(0);
  const idleY = useMotionValue(0);
  const tiltX = useSpring(0, { stiffness: 170, damping: 18 });
  const tiltY = useSpring(0, { stiffness: 170, damping: 18 });
  const y = useTransform([lift, floatY], ([a, b]: number[]) => (a ?? 0) + (b ?? 0));
  const rx = useTransform([tiltX, idleX], ([a, b]: number[]) => (a ?? 0) + (b ?? 0));
  const ry = useTransform([spin, tiltY, idleY], ([a, b, c]: number[]) => (a ?? 0) + (b ?? 0) + (c ?? 0));
  const shadowScale = useTransform(lift, [LY, 0], [1.55, 1]);
  const shadowOpacity = useTransform(lift, [LY, 0], [0.22, 0.5]);
  const activeRef = useRef(false);
  const floats = useRef<AnimationPlaybackControls[]>([]);
  const spinCtl = useRef<AnimationPlaybackControls | null>(null);
  const [streak, setStreak] = useState(0);

  // Follow the mouse (up to 14 degrees) while the tile is active.
  useEffect(() => {
    const offX = mx.on("change", (v) => tiltY.set(activeRef.current && !reduce ? clamp(v, -1, 1) * 14 : 0));
    const offY = my.on("change", (v) => tiltX.set(activeRef.current && !reduce ? clamp(-v, -1, 1) * 14 : 0));
    return () => {
      offX();
      offY();
    };
  }, [mx, my, tiltX, tiltY, reduce]);

  useEffect(() => {
    activeRef.current = active;
    if (reduce) return;
    const stopFloat = () => {
      floats.current.forEach((c) => c.stop());
      floats.current = [];
    };
    const startFloat = () => {
      if (!activeRef.current) return;
      stopFloat();
      floats.current = [
        animate(floatY, [4, -4], { duration: 2.4, repeat: Infinity, repeatType: "mirror", ease: "easeInOut" }),
        animate(idleX, [-6, 6], { duration: 3.1, repeat: Infinity, repeatType: "mirror", ease: "easeInOut" }),
        animate(idleY, [-8, 8], { duration: 3.7, repeat: Infinity, repeatType: "mirror", ease: "easeInOut" }),
      ];
    };
    if (active) {
      lift.set(LY);
      zLift.set(LZ);
      spinCtl.current?.stop();
      spin.set(0);
      setStreak((k) => k + 1);
      spinCtl.current = animate(spin, 360, {
        duration: 0.7,
        ease: [0.22, 1, 0.36, 1],
        onComplete: () => {
          spin.set(0);
          startFloat();
        },
      });
    } else {
      stopFloat();
      lift.set(0);
      zLift.set(0);
      tiltX.set(0);
      tiltY.set(0);
      const settle = { type: "spring", stiffness: 220, damping: 20 } as const;
      animate(floatY, 0, settle);
      animate(idleX, 0, settle);
      animate(idleY, 0, settle);
      // leaving in the middle of the coin spin: let it finish turning, then rest
      if (spin.get() > 0 && spin.get() < 360) {
        spinCtl.current?.stop();
        spinCtl.current = animate(spin, 360, { duration: 0.35, ease: "easeOut", onComplete: () => spin.set(0) });
      }
    }
  }, [active, reduce, lift, zLift, spin, floatY, idleX, idleY, tiltX, tiltY, LY, LZ]);

  useEffect(
    () => () => {
      floats.current.forEach((c) => c.stop());
      spinCtl.current?.stop();
    },
    [],
  );

  const px = size;
  const icon = big ? "size-6" : size >= 36 ? "size-[18px]" : "size-4";
  const radius = big ? "rounded-2xl" : "rounded-[10px]";
  const face = cn("absolute inset-0 flex items-center justify-center [backface-visibility:hidden]", radius);
  return (
    <span className="relative block" style={{ width: px, height: px, perspective: 600 }} data-tile>
      {/* soft coloured glow behind */}
      <motion.span aria-hidden="true" className="pointer-events-none absolute -inset-2 rounded-2xl blur-lg" style={{ background: brand.glow }} initial={false} animate={{ opacity: active ? 0.35 : 0 }} transition={{ duration: 0.3 }} />
      {/* shadow underneath: widens and softens as the tile rises */}
      <motion.span aria-hidden="true" className="pointer-events-none absolute -bottom-2 left-[12%] h-2 w-[76%] rounded-full bg-black blur-md" style={{ scaleX: reduce ? 1 : shadowScale, opacity: reduce ? 0.35 : shadowOpacity }} />
      <motion.span className={cn("relative block h-full w-full", radius)} style={{ transformStyle: "preserve-3d", y: reduce ? 0 : y, z: reduce ? 0 : zLift, rotateX: reduce ? 0 : rx, rotateY: reduce ? 0 : ry, willChange: "transform" }}>
        {/* front: glass tile, white icon, brand fill on hover */}
        <span className={cn(face, "overflow-hidden border border-white/[0.12] bg-white/[0.06] text-white shadow-[inset_0_1px_0_rgb(255_255_255/0.2),0_4px_10px_-5px_rgb(0_0_0/0.6)]")}>
          <motion.span aria-hidden="true" className="absolute inset-0" style={{ background: brand.fill }} initial={false} animate={{ opacity: active ? 1 : 0 }} transition={{ duration: 0.3 }} />
          {!reduce && streak > 0 && active && (
            <motion.span key={streak} aria-hidden="true" className="absolute inset-y-0 -left-1/3 w-1/3 -skew-x-12 bg-gradient-to-r from-transparent via-white/60 to-transparent" initial={{ x: "-120%" }} animate={{ x: "420%" }} transition={{ duration: 0.4, ease: "easeOut" }} />
          )}
          <span className={cn("relative", icon)}>{children}</span>
        </span>
        {/* back: the coin's other side, visible during the spin */}
        <span className={cn(face, "border border-white/20 text-white")} style={{ transform: "rotateY(180deg)", background: brand.fill }} aria-hidden="true">
          <span className={cn("[transform:scaleX(-1)]", icon)}>{children}</span>
        </span>
      </motion.span>
      <motion.span role="tooltip" aria-hidden="true" className="pointer-events-none absolute bottom-full left-1/2 z-20 mb-2 -translate-x-1/2 whitespace-nowrap rounded-md bg-white px-2 py-1 text-[11px] font-semibold text-[#15181D] shadow-float" initial={false} animate={{ opacity: active ? 1 : 0, y: active ? 0 : 4 }} transition={{ duration: 0.18 }}>
        {tip ?? brand.label}
      </motion.span>
    </span>
  );
}

/** Hover, focus and touch handling shared by the social links and the contact cards. */
function useTilt(onTouchOpen?: () => void) {
  const [active, setActive] = useState(false);
  const mx = useMotionValue(0);
  const my = useMotionValue(0);
  const touch = useRef(false);
  const timers = useRef<number[]>([]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const handlers = {
    onPointerEnter: (e: React.PointerEvent) => {
      touch.current = e.pointerType !== "mouse";
      if (!touch.current) setActive(true);
    },
    onPointerLeave: (e: React.PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      setActive(false);
      mx.set(0);
      my.set(0);
    },
    onPointerMove: (e: React.PointerEvent<HTMLElement>) => {
      if (e.pointerType !== "mouse") return;
      const tile = e.currentTarget.querySelector("[data-tile]") ?? e.currentTarget;
      const r = tile.getBoundingClientRect();
      mx.set((e.clientX - (r.left + r.width / 2)) / (r.width * 1.2));
      my.set((e.clientY - (r.top + r.height / 2)) / (r.height * 1.2));
    },
    onPointerDown: (e: React.PointerEvent) => {
      touch.current = e.pointerType !== "mouse";
    },
    onFocus: (e: React.FocusEvent) => {
      if ((e.target as HTMLElement).matches(":focus-visible")) setActive(true);
    },
    onBlur: () => setActive(false),
    // Touch: the tap plays the lift and spin once, then the link opens.
    onClick: (e: React.MouseEvent) => {
      if (!touch.current) return;
      e.preventDefault();
      touch.current = false;
      setActive(true);
      if (onTouchOpen) timers.current.push(window.setTimeout(onTouchOpen, 520));
      timers.current.push(window.setTimeout(() => setActive(false), 1200));
    },
  };
  return { active, mx, my, handlers };
}

const openLink = (href: string, external: boolean) => () => {
  if (external) window.open(href, "_blank", "noopener,noreferrer");
  else window.location.href = href;
};

const SiIcon = ({ path }: { path: string }) => (
  <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true" className="size-full">
    <path d={path} />
  </svg>
);
export const ICONS = {
  facebook: <SiIcon path={siFacebook.path} />,
  instagram: <SiIcon path={siInstagram.path} />,
  youtube: <SiIcon path={siYoutube.path} />,
  whatsapp: <SiIcon path={siWhatsapp.path} />,
  call: <Phone className="size-full" weight="regular" aria-hidden="true" />,
  email: <EnvelopeSimple className="size-full" weight="regular" aria-hidden="true" />,
};

const real = (v: string) => !v.startsWith("[");
export const socials = [
  { key: "facebook", href: real(placeholders.facebookUrl) ? placeholders.facebookUrl : "#" },
  { key: "instagram", href: real(placeholders.instagramUrl) ? placeholders.instagramUrl : "#" },
  { key: "youtube", href: real(placeholders.youtubeUrl) ? placeholders.youtubeUrl : "#" },
] as const;

export function SocialTile({ kind, href, size = 36 }: { kind: "facebook" | "instagram" | "youtube"; href: string; size?: number }) {
  const brand = BRANDS[kind];
  const external = href !== "#";
  const { active, mx, my, handlers } = useTilt(external ? openLink(href, true) : undefined);
  return (
    <a
      href={href}
      aria-label={brand.label}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
      data-social={kind}
      className="relative block rounded-[10px] outline-none focus-visible:ring-2 focus-visible:ring-white/50 focus-visible:ring-offset-2 focus-visible:ring-offset-[#121418]"
      {...handlers}
      onClick={(e) => {
        handlers.onClick(e);
        if (!external) e.preventDefault(); // placeholder link: do not jump to the top of the page
      }}
    >
      <Tile3D brand={brand} active={active} mx={mx} my={my} size={size}>{ICONS[kind]}</Tile3D>
    </a>
  );
}

export function ContactRow({ kind, href, title, value, sub, external }: { kind: "call" | "whatsapp" | "email"; href: string; title: string; value: string; sub: string; external?: boolean }) {
  const brand = BRANDS[kind];
  const { active, mx, my, handlers } = useTilt(openLink(href, Boolean(external)));
  return (
    <a
      href={href}
      data-contact={kind}
      {...(external ? { target: "_blank", rel: "noopener noreferrer" } : {})}
      className="group flex items-center gap-3 rounded-lg outline-none focus-visible:ring-2 focus-visible:ring-white/40"
      {...handlers}
    >
      {/* the sub-text is the tooltip on desktop and a small line on tablet and mobile */}
      <Tile3D brand={brand} active={active} mx={mx} my={my} size={32} tip={title + " · " + sub}>{ICONS[kind]}</Tile3D>
      <span className="min-w-0 leading-tight">
        <span className="block text-[11px] font-semibold uppercase tracking-wider text-white/50">{title}</span>
        <span className="block truncate text-[14px] font-semibold text-white/90 transition-colors group-hover:text-white">{value}</span>
        <span className="mt-0.5 hidden text-[12px] text-white/55 md:block lg:hidden">{sub}</span>
      </span>
    </a>
  );
}

/* ------------------------------------------------------------------ newsletter (mock only) */
export function Newsletter() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState<"idle" | "loading" | "done" | "error">("idle");
  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\S+@\S+\.\S+$/.test(email)) {
      setState("error");
      return;
    }
    setState("loading");
    window.setTimeout(() => setState("done"), 700);
  };
  return (
    <div className="flex w-full flex-col gap-3 md:flex-row md:items-center md:justify-between">
      <div>
        <h2 className="font-display text-[18px] font-bold leading-tight text-white">Stay in the loop</h2>
        <p className="mt-0.5 text-[13px] leading-snug text-white/70">Flash deals, new verified stores and offers. No spam.</p>
      </div>
      {state === "done" ? (
        <p role="status" data-newsletter-done className="flex items-center gap-3 text-[15px] font-bold text-white">
          <span className="flex size-8 items-center justify-center rounded-full bg-brand">
            <svg viewBox="0 0 24 24" className="size-4" fill="none" stroke="#fff" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <motion.path d="M5 12.5l4.5 4.5L19 7.5" strokeDasharray={20} initial={{ strokeDashoffset: 20 }} animate={{ strokeDashoffset: 0 }} transition={{ duration: 0.45, ease: "easeOut" }} />
            </svg>
          </span>
          You&apos;re in! Check your inbox.
        </p>
      ) : (
        <form onSubmit={submit} noValidate className="relative w-full md:w-auto">
          <div className="flex gap-2">
            <input
              type="email"
              value={email}
              onChange={(e) => {
                setEmail(e.target.value);
                if (state === "error") setState("idle");
              }}
              placeholder="Your email address"
              aria-label="Email address"
              aria-invalid={state === "error"}
              className="h-11 min-w-0 flex-1 rounded-control border border-white/10 bg-[#0c0e11] px-4 text-sm text-white md:h-10 md:w-[280px] md:flex-none outline-none transition-shadow placeholder:text-white/40 focus:border-white/10 focus:shadow-[0_0_0_4px_rgb(248_107_27/0.14),0_0_28px_rgb(248_107_27/0.18)] focus-visible:outline-none"
            />
            <LiquidButton type="submit" variant="primary" size="none" loading={state === "loading"} className="h-11 w-[120px] shrink-0 text-sm md:h-10 md:w-auto md:px-5">Subscribe</LiquidButton>
          </div>
          {state === "error" && <p role="alert" className="absolute left-0 top-full mt-1 text-[12px] text-[#ff8a8a]">Enter a valid email address.</p>}
        </form>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ link columns (accordion on mobile) */
export function LinkColumn({ title, links }: { title: string; links: readonly (readonly [string, string])[] }) {
  const [open, setOpen] = useState(false);
  return (
    <nav aria-label={title} className="border-b border-white/10 md:border-0">
      <LiquidButton
        type="button"
        variant="soft"
        bare
        size="none"
        aria-expanded={open}
        onClick={() => setOpen((o) => !o)}
        className="h-10 w-full justify-between rounded-none px-0 font-sans text-[12px] font-bold uppercase tracking-wider [--on-water:#fff] [--text:#fff] [--water:rgb(255_255_255/0.06)] md:pointer-events-none md:mb-2.5 md:h-auto md:justify-start md:py-0"
      >
        {title}
        <CaretDown size={16} aria-hidden="true" className={cn("transition-transform duration-300 md:hidden", open && "rotate-180")} />
      </LiquidButton>
      <ul className={cn("space-y-1.5 pb-4 text-[13.5px] md:block md:pb-0", open ? "block" : "hidden")}>
        {links.map(([label, href]) => (
          <li key={label}>
            <Link href={href} className="f-link">{label}</Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

/* ------------------------------------------------------------------ partner and payment marks */
const mark = "inline-flex h-6 items-center rounded-md border border-white/10 bg-white/[0.04] px-2.5 transition-[filter,opacity,color,border-color] duration-300";
export function Partner({ name, color, children }: { name: string; color: string; children: React.ReactNode }) {
  return (
    <span aria-label={name} role="img" style={{ ["--c" as string]: color }} className={cn(mark, "text-white/60 grayscale hover:border-white/25 hover:text-[var(--c)] hover:grayscale-0")}>
      {children}
    </span>
  );
}
const Word = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <span aria-hidden="true" className={cn("font-display text-[12px] font-extrabold leading-none tracking-tight", className)}>{children}</span>
);
export const PartnerMarks = () => (
  <div className="flex flex-wrap gap-1.5">
    <Partner name="Pathao" color="#E8212B"><Word>Pathao</Word></Partner>
    <Partner name="Steadfast" color="#2D6CDF"><Word>Steadfast</Word></Partner>
    <Partner name="RedX" color="#E1251B"><Word>Red<span className="font-black">X</span></Word></Partner>
  </div>
);
export const PaymentMarks = () => (
  <div className="flex flex-wrap items-center gap-1.5">
    <span className="inline-flex h-6 items-center rounded-full bg-brand px-2.5 text-[11px] font-semibold text-white">Cash on delivery</span>
    <span className="flex items-center gap-1.5 opacity-70" aria-label="Coming later: bKash, Nagad, Visa, Mastercard">
      <span aria-hidden="true" className={cn(mark, "text-white/55")}><Word className="text-[11px]">bKash</Word></span>
      <span aria-hidden="true" className={cn(mark, "text-white/55")}><Word className="text-[11px]">Nagad</Word></span>
      <span aria-hidden="true" className={cn(mark, "text-white/55")}><svg viewBox="0 0 24 24" className="h-4 w-6" fill="currentColor"><path d={siVisa.path} /></svg></span>
      <span aria-hidden="true" className={cn(mark, "text-white/55")}><svg viewBox="0 0 24 24" className="h-4 w-6" fill="currentColor"><path d={siMastercard.path} /></svg></span>
      <span className="inline-flex h-6 items-center whitespace-nowrap rounded-full border border-dashed border-white/30 px-2.5 text-[11px] font-semibold text-white/60">Coming later</span>
    </span>
  </div>
);

/* ------------------------------------------------------------------ back to top */
export function BackToTop() {
  return (
    <LiquidButton
      type="button"
      variant="icon"
      size="none"
      aria-label="Back to top"
      data-back-to-top
      onClick={() => window.scrollTo({ top: 0, behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" })}
      className="size-8 [--base:rgb(255_255_255/0.06)] [--edge:rgb(255_255_255/0.15)] [--text:#fff]"
    >
      <ArrowUp size={16} weight="bold" aria-hidden="true" />
    </LiquidButton>
  );
}

export { Check };
