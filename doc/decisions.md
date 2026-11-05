# Homepage release decisions

Earlier decisions #1-#18 are preserved in [decision.md](decision.md). New release decisions are recorded here.

### #19 — Disable image optimisation for the SVG-only homepage (2026-11-05)
**Status:** Accepted, temporary; supersedes #16 in `decision.md`.
**Decision:** Use the authorised `images.unoptimized = true` fallback. Keep `output: 'standalone'`.
The packager removes `node_modules/sharp` and `node_modules/@img` from the upload, so it contains no
Windows image binaries. No dependency was added or upgraded.
**Why:** Docker is unavailable; WSL is not installed. Installing Linux x64 sharp failed because this
sandbox cannot reach npm and the Linux package is absent from the local cache.
**Trade-offs:** Raster images will not be resized or transcoded by Next.js. Current mock images are SVGs.
**Revisit when:** Real product photography is introduced; build on Linux and restore optimisation first.

### #20 — Preserve the complete language-toggle font override (2026-11-05)
**Status:** Accepted.
**Decision:** Keep `lang-label-bn` on the whole button, including its visually hidden label. The existing
source already contains the requested fix. The English-page override uses `system-ui, sans-serif`.
**Why:** A fresh production build confirms that `/` never requests Noto Sans Bengali, while `/bn` does.
The accessible name remains `বাংলা বাংলায় দেখুন`, with `lang="bn"` for pronunciation.
**Validation:** `scripts/homepage-review.mjs` compares requested font bytes with the Bengali source font's
SHA-256 and checks the accessibility snapshot at all 16 viewport/theme/locale combinations.

### #21 — Build and package a complete standalone release (2026-11-05)
**Status:** Accepted.
**Decision:** `npm run package:release` runs `npm ci` and `npm run build`, copies static and public assets
into the standalone output, stages it under `frontend/release/<stamp>/`, strips local env files and
unused sharp packages, and writes `release-YYYY-MM-DD_HHmm.zip` with `server.js` at its root.
A minimal runtime package manifest prevents an optional cPanel NPM install from installing source dependencies.
**Why:** The previous packager required a manual build and attempted a Linux sharp download without a fallback.
**Trade-offs:** Windows uses its bundled bsdtar; Linux/macOS need the `zip` utility. Public environment
values are fixed at build time and listed in the archive's `release-info.json`; secrets are excluded.
**Validation:** The extracted archive must run with `PORT=3000 node server.js`, with no HOSTNAME override.
