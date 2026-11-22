"use client";

import { ButtonLink, Button } from "@/components/ui/button";
import { Logo } from "@/components/ui/logo";

export default function ErrorPage({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="container-page flex min-h-screen flex-col items-center justify-center gap-4 text-center">
      <Logo />
      <p className="eyebrow text-brand">Something went wrong</p>
      <h1 className="text-4xl md:text-5xl">We hit a problem.</h1>
      <p className="max-w-md text-muted">Please try again. Your cart and wishlist are safe.</p>
      <div className="flex gap-3">
        <Button onClick={reset}>Try again</Button>
        <ButtonLink href="/" variant="outline">Back to the store</ButtonLink>
      </div>
    </div>
  );
}
