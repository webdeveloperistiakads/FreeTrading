import { LogoLoader } from "@/components/ui/logo-loader";

/**
 * Whole-page wait for a route section. Appears only after 250ms (see .delayed-show) so quick pages never flash a spinner.
 * It is a fixed overlay that takes no space in the layout (CLS stays 0), and pointer-events-none means it never
 * blocks clicks or scrolling.
 *
 * Used by per-section loading.tsx files. There is deliberately NO app/loading.tsx at the root: a root loading
 * boundary makes Next send the page as HTTP 200 before it knows the page exists, so missing pages and unknown product
 * slugs would stop returning a real 404 (soft 404s hurt SEO).
 */
export default function PageLoading() {
  return (
    <div className="delayed-show pointer-events-none fixed inset-0 z-40 flex items-center justify-center" aria-busy="true">
      <LogoLoader size="md" />
    </div>
  );
}
