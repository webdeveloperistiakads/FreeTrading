# Homepage release verification — 2026-11-05

Release: `release-2026-11-05_1010.zip`, **10,439,121 bytes** (10.44 MB; 9.96 MiB).
SHA-256: `115534a8442b7a7438c67c801642a4cdc1bdf1620bf3daca744ae21b1e04c43b`.
Local archive: `frontend/release/release-2026-11-05_1010.zip` (ignored by Git).
Built for `https://freyatradingbd.com`, using mock data and unoptimized SVG images.

## Starting state

`git status` showed nine modified docs, untracked `doc/assets/`, and the entire untracked frontend.
`git log -5` returned only `019cb74 doc folder created`. The original work was preserved in a separate
Conventional Commit on `fix/homepage-release`; no direct commit was made to main.

| Step 1 check | Result before feature changes |
| --- | --- |
| `npm run lint` | Pass |
| `npm run typecheck` | Pass |
| `npm run i18n:check` | Pass: 127 keys in four namespace files |
| `npm run build` | Pass after repairing the local SWC environment; first-load JS 156 KB / 170 KB |
| Behaviour suite | 53/53 pass against a fresh standalone build |
| `npm test` | 6/6 unit tests pass |

Windows PowerShell blocks npm.ps1, so commands use npm.cmd. The sandbox's account cannot use SWC's
native-loader cache. The existing compressed package's original native addon was materialized locally
and verified against its embedded SHA-512 before use. No dependency version changed. npm was run with
an offline copy of the machine's existing cache because outbound registry access is blocked.
These are local build-environment workarounds; neither helper nor native addon is in the release.
The build completed with local webpack cache warnings; generated pages and all final checks passed.

## Changes and final verification

- Preserved the already-completed font fix: system fonts cover the whole Bengali toggle button,
  including the screen-reader label. No additional production font change was needed.
- Centred the slideshow dots to stop them obscuring the English banner CTA at tablet/desktop widths.
  The new painted-CTA overlap check failed at 768 px before this fix, then passed after it.
- Added durable behaviour and visual/accessibility scripts using existing external browser tools.
- Repaired the packager: npm ci + build, copy static/public, strip local env/native image packages,
  zip complete standalone output with a minimal runtime package manifest.
- Documented the image fallback and exact cPanel deployment instructions. No new page or dependency.

The final ZIP was CRC-checked, checked for safe entry paths, extracted into
`frontend/release/verify-2026-11-05_1010/`, and started with **PORT=3000** using `node server.js`, with
**HOSTNAME absent**. The archive contains 2,455 entries, no `.env*` files and no `.node` binaries.
It includes `.next/static`, `public`, `server.js`, minimal node_modules and release-info.json.

| Final check | Result |
| --- | --- |
| Homepage HTTP | `/` = 200; `/bn` = 200 |
| Unbuilt route HTTP | `/stores` = 404; `/bn/stores` = 404 |
| Canonical metadata | `https://freyatradingbd.com`; Bangla canonical ends in `/bn` |
| Behaviour / unit suites | 53/53 and 6/6 pass |
| Lint / typecheck / i18n | Pass |
| First-load JavaScript | 156 KB (budget 170 KB) |
| Font network checks | EN: Inter only; BN: Inter + 1,256-byte taka subset + 107,720-byte Bengali font |
| Screen-reader toggle name | Preserved with the target language declared |
| Responsive / theme / axe | All 16 combinations pass; no document overflow, CTA obstruction, browser errors or WCAG A/AA violations |

No visual defect remains identified in this review. Placeholder product art, catalogue and contact
details remain intentional mock content. This is a homepage preview release, not a working checkout.
Today's scope did not include building any additional page, a backend or real catalogue integration.

## Screenshots

Each entry links the first viewport and the complete scrolled page. All images are from the final extracted ZIP.

| Width | EN light | EN dark | BN light | BN dark |
| --- | --- | --- | --- | --- |
| 360 | [fold](360-light-en-fold.png) / [full](360-light-en-full.png) | [fold](360-dark-en-fold.png) / [full](360-dark-en-full.png) | [fold](360-light-bn-fold.png) / [full](360-light-bn-full.png) | [fold](360-dark-bn-fold.png) / [full](360-dark-bn-full.png) |
| 768 | [fold](768-light-en-fold.png) / [full](768-light-en-full.png) | [fold](768-dark-en-fold.png) / [full](768-dark-en-full.png) | [fold](768-light-bn-fold.png) / [full](768-light-bn-full.png) | [fold](768-dark-bn-fold.png) / [full](768-dark-bn-full.png) |
| 1024 | [fold](1024-light-en-fold.png) / [full](1024-light-en-full.png) | [fold](1024-dark-en-fold.png) / [full](1024-dark-en-full.png) | [fold](1024-light-bn-fold.png) / [full](1024-light-bn-full.png) | [fold](1024-dark-bn-fold.png) / [full](1024-dark-bn-full.png) |
| 1440 | [fold](1440-light-en-fold.png) / [full](1440-light-en-full.png) | [fold](1440-dark-en-fold.png) / [full](1440-dark-en-full.png) | [fold](1440-light-bn-fold.png) / [full](1440-light-bn-full.png) | [fold](1440-dark-bn-fold.png) / [full](1440-dark-bn-full.png) |

Machine-readable font, accessible-name, layout, console and axe results are in [review.json](review.json).
Run the browser checks using the commands in [frontend.md](../../frontend.md), with an externally
installed playwright-core/axe-core tool directory and Chrome. No test dependency was added to the app.

## Documentation updated

- `doc/ui.md`: language-toggle inheritance and non-obstructing carousel dots.
- `doc/frontend.md`: image fallback and reproducible homepage checks.
- `doc/decisions.md`: release decisions #19–#21; `doc/decision.md` preserves earlier history and marks #16 superseded.
- `doc/server.md` §5: dated release, upload/extract/symlink, cPanel app, exact environment and restart/live checks.
- This file and the screenshot/audit assets record the final release evidence. Edited Markdown retains CRLF.

## Remaining outside this environment

Upload, cPanel application creation/restart and live-domain checks have not been performed: no cPanel
access is available. Actual Linux/Passenger execution also remains to be confirmed by those checks.
Local smoke tests used Node 26.13.0 on Windows. The host must provide Node 20+; prefer a currently supported LTS.
When raster product photos arrive, rebuild on Linux and restore image optimisation; see decisions.md #19.
