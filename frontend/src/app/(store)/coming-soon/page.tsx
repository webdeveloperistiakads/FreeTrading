import type { Metadata } from "next";
import { Hourglass } from "lucide-react";
import { ButtonLink } from "@/components/ui/button";
import { t } from "@/lib/messages";

export const metadata: Metadata = { title: "Coming soon" };

export default function ComingSoonPage() {
  return (
    <div className="container-page flex min-h-[50vh] flex-col items-center justify-center gap-4 py-16 text-center">
      <span className="flex size-16 items-center justify-center rounded-full bg-brand-soft text-brand">
        <Hourglass size={28} aria-hidden="true" />
      </span>
      <h1 className="text-4xl">{t.comingSoon.title}</h1>
      <p className="max-w-md text-muted">{t.comingSoon.body}</p>
      <ButtonLink href="/">{t.comingSoon.cta}</ButtonLink>
    </div>
  );
}
