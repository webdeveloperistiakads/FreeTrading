import { ButtonLink } from "@/components/ui/button";
import { Logo } from "@/components/ui/logo";

export default function NotFound() {
  return (
    <div className="container-page flex min-h-screen flex-col items-center justify-center gap-4 text-center">
      <span className="logo-wobble inline-block"><Logo /></span>
      <div className="text-rise flex flex-col items-center gap-4"><p className="eyebrow text-brand">Error 404</p>
      <h1 className="text-5xl">We can&apos;t find that page.</h1>
      <p className="max-w-md text-muted">The link may be old or mistyped. Your cart and wishlist are safe.</p>
      <ButtonLink href="/">Back to the store</ButtonLink></div>
    </div>
  );
}
