import { Link } from "@/lib/view-transitions";
import { Check } from "@/components/ui/icons";
import { t } from "@/lib/messages";

export function UtilityBar() {
  return (
    <div className="bg-slate text-white">
      <div className="container-page flex h-8 items-center justify-between text-xs">
        <div className="flex items-center gap-5">
          <span className="flex items-center gap-1.5"><Check size="0.8125rem" aria-hidden="true" />{t.utility.cod}</span>
          <span className="hidden items-center gap-1.5 sm:flex"><Check size="0.8125rem" aria-hidden="true" />{t.utility.kyc}</span>
        </div>
        <nav aria-label="Utility" className="hidden items-center gap-5 md:flex">
          <Link href="/sell" className="hover:underline">{t.utility.sell}</Link>
          <Link href="/track" className="hover:underline">{t.utility.track}</Link>
          <Link href="/help" className="hover:underline">{t.utility.help}</Link>
        </nav>
      </div>
    </div>
  );
}
