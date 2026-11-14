# Approved landing direction: Halo

The owner selected Halo on 12 November 2026. It is now the single active landing
design at `/app/`. The retired Drift and Koi query URLs also resolve to Halo.
The earlier three-world preview document is historical exploration, not current
implementation guidance.

Preserve the silver/lilac coin scene in light mode, its darker treatment in dark
mode, theme-matched financial feature panels, manual perspective-card carousel,
sample ledger and paise-exact savings calculator. The global Pause/Play button was
removed in the rollout (decorative video now plays once and settles on a still
frame, see `docs/halo-frontend-rollout.md`). Keep reduced-motion posters, keyboard
controls and the fictional-data pilot notice.

Koi and ripple components are no longer imported by the landing page. Their
reference files and assets are retained for history; they are not active designs.
This approval covers the landing design only. It does not authorize a redesign of
authenticated screens or represent public-launch readiness. Privacy documents,
media rights and production performance remain separate launch checks.

## Finalization verification

TypeScript/Vite production build passed after selecting Halo. The unused Koi
Three.js chunk is no longer emitted. The existing large-main-bundle warning
remains. Browser regression checks and a direct live capture were attempted but
returned no results and were stopped; this finalization does not claim a fresh
browser-test pass. Earlier preview verification is recorded in the historical
preview document. Regression expectations now require Halo at retired preview URLs.
