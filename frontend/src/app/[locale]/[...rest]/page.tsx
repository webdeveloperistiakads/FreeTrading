import { notFound } from 'next/navigation';

// Lives outside (storefront) on purpose: its loading.tsx is a Suspense boundary, and a notFound() thrown
// inside one streams after the status line, which turns a real 404 into a soft 200.
export default function ComingSoonRoute() {
  notFound();
}
