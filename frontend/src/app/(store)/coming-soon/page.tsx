import type { Metadata } from "next";
import { ButtonLink } from "@/components/ui/button";
import { FeatureIcon, Hourglass } from "@/components/ui/icons";
import { t } from "@/lib/messages";

export const metadata: Metadata = { title: "Coming soon" };

export default function ComingSoonPage() {
  return (
    <div className="container-page flex min-h-[50vh] flex-col items-center justify-center gap-4 py-16 text-center">
      <span className="logo-wobble inline-block"><FeatureIcon icon={Hourglass} size="2rem" className="size-16 rounded-2xl" /></span>
      <div className="text-rise flex flex-col items-center gap-4">
        <h1 className="text-4xl">{t.comingSoon.title}</h1>
        <p className="max-w-md text-muted">{t.comingSoon.body}</p>
        <ButtonLink href="/">{t.comingSoon.cta}</ButtonLink>
      </div>
    </div>
  );
}
