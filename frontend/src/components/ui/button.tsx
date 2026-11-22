import Link from "next/link";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

export const buttonStyles = cva(
  "inline-flex items-center justify-center gap-2 rounded-control font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-brand text-white hover:bg-brand-hover",
        dark: "bg-strong text-white hover:bg-slate-deep",
        outline: "border border-line bg-surface text-ink hover:border-ink",
        outlineLight: "border border-white/40 text-white hover:bg-white/10",
        ghost: "text-ink hover:bg-black/5",
      },
      size: { sm: "h-9 px-3 text-[13px]", md: "h-11 px-5 text-sm", lg: "h-12 px-6 text-[15px]" },
    },
    defaultVariants: { variant: "primary", size: "md" },
  },
);

type Props = VariantProps<typeof buttonStyles> & { className?: string };

export function Button({
  variant,
  size,
  className,
  ...rest
}: Props & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return <button className={cn(buttonStyles({ variant, size }), className)} {...rest} />;
}

export function ButtonLink({
  variant,
  size,
  className,
  ...rest
}: Props & React.ComponentProps<typeof Link>) {
  return <Link className={cn(buttonStyles({ variant, size }), className)} {...rest} />;
}
