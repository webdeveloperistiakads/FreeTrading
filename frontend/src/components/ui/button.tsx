import { Link } from "next-view-transitions";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";
import { LogoLoader } from "@/components/ui/logo-loader";

export const buttonStyles = cva(
  "relative inline-flex items-center justify-center gap-2 rounded-control font-semibold transition-[color,background-color,border-color,transform] duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50 disabled:active:scale-100",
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
  loading = false,
  disabled,
  children,
  ...rest
}: Props & { loading?: boolean } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  // While loading the label stays in place (invisible) so the button keeps exactly the same width.
  return (
    <button className={cn(buttonStyles({ variant, size }), className)} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? (
        <>
          <span className="invisible inline-flex items-center justify-center gap-2">{children}</span>
          <span className="absolute inset-0 flex items-center justify-center"><LogoLoader size="sm" tone="current" /></span>
        </>
      ) : (
        children
      )}
    </button>
  );
}

export function ButtonLink({
  variant,
  size,
  className,
  ...rest
}: Props & React.ComponentProps<typeof Link>) {
  return <Link className={cn(buttonStyles({ variant, size }), className)} {...rest} />;
}
