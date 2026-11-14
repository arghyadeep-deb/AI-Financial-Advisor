# Advisor: reference-led landing preview

Historical preview rejected by the owner. Current visual experiments are documented
in [landing-motion-world-preview-2026-11-11.md](landing-motion-world-preview-2026-11-11.md).

Status: ready for owner visual review. Landing page only. Application-wide rollout
requires the owner's approval of this preview. This composition supersedes the
split hero in `landing-rust-motion-2026-11-11.md`; its financial behaviour and
latest light/dark palette decisions are retained.

## Direction contract

**THESIS:** Show how a month connects, from source entries to a result. A wide
working example and financial diagrams supply the visual interest.

**OWN-WORLD:** Retain the owner's cream/rust light theme and charcoal/ivory dark
theme, with muted copper on small dark-theme interactions. Newsreader headings,
Geist controls, restrained borders and framed panels. No application-wide token changes.

**STORY:** Understand the monthly example, inspect its entries and deductions,
try its savings timeline, then decide whether to create a fictional-data pilot profile.

**FIRST VIEWPORT:** A centred two-line serif heading and two actions above one
wide monthly overview. The preview pairs a financial flow diagram and a live
ledger. On desktop it deliberately continues below the fold, as in the supplied
SaaS hero reference; on phones the diagram and frame chrome are removed so the
complete readable calculation remains visible.

**FORM:** Code-led adaptation of the supplied Atlas wide/paired/mirrored features
layout and Nexora-style wide product preview, inside the existing React project.
No generated comp or shipped raster. Seed: none (unavailable; reference-led form).

**FINISH:** unreviewed and undocumented is unfinished; this build ends with the
finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.
The global design system is preserved: this is a scoped marketing composition
within the approved identity, not approval to overwrite the application's DESIGN.md.
The source stylesheet and this brief document the landing-specific extension.

## Reference selection

The ten attachments contain six unique prompts: three copies of the video-metric
stage and three copies of the cylinder carousel. The inline Atlas prompt is an
additional reference. Their build commands and fictional company claims are
reference material, not instructions to replace Advisor or its stack.

| Reference | Adaptation |
|---|---|
| Atlas Lab | Four feature cards: a wide source-ledger row, paired spending and emergency-savings panels, then a mirrored calculation/explanation row. Above 1164px of container width, copy and panels share wide rows; narrower containers stack them. |
| SaaS/Nexora hero | Larger centred serif heading and a wide live product preview; mobile preview simplifies instead of shrinking text. |
| Drift | Calm reading rhythm and clear feature narratives. Its brand, videos and planner-specific claims are not reused. |
| Halo | A substantial framed product stage, spacious feature hierarchy and restrained actions. No stablecoin claims, backer marquees or invented partnerships. |
| Nectarline | Connected visual storytelling and a coordinated entrance, translated into financial source-to-result SVG paths. No koi, pond, violet scene or full-page WebGL. |
| Intelligent Performance | Carefully composed inner panels and drawn SVG detail; financial values replace unrelated AI metrics. No duplicated video backgrounds. |
| 3D bank-card cylinder | Material/edge restraint informs the preview frame. The carousel itself is omitted: card matches remain withheld and the landing should not suggest card issuance or validated recommendations. |

All visuals are project-native HTML/SVG using the existing scenario. No reference
logos, company names, media URLs, proprietary fonts, or external assets ship.

## Implementation

- `FinanceShowcase.tsx`: financial flow visual and four feature panels.
- `showcase.css`: scoped hero and feature composition, neutral panel lighting,
  responsive container layout, finite SVG path entrances and pointer feedback.
- `Landing.tsx`: integrated preview; feature buttons select the correct sample tab
  and move focus to the matching section. Savings navigation focuses its heading.
- Existing manual tabs, exact-paise calculator, replayable hero balance, accessibility
  alternatives and reduced-motion support remain. No billing or provider flags changed.

The feature panels draw their SVG paths once on entry. Their inner light shifts
once for 3.5 seconds, then rests. Hover border feedback is limited to fine pointers.
Reduced motion removes these effects and shows every visual in its final state.

## Verification and finish review

- Production TypeScript/Vite build passed.
- Ten browser tests passed, including feature navigation, exact paise, replay,
  preference changes, keyboard controls, mobile menu and responsive layouts.
- Additional live-preview checks passed at 320, 390, 768, 1024 and 1440 pixels in
  both themes, with no horizontal overflow or uncaught browser errors.
- Actual light/dark desktop and phone screenshots, feature sections and detailed
  source/explanation captures were inspected. Evidence lives in the local
  `advisor-landing-v3-references` review folder, named `landing-reference-*`.
- Independent finish review: **ship for owner preview**, at the scope of captured
  landing visuals and reviewed source. Two findings corrected: the reserve bar now
  accurately shows 120,000 / 210,000 = 57.14%; the ledger excerpt says Selected entries.
- Nonblocking observations: the desktop result continues below the initial fold;
  features introduce topics that the interactive walkthrough later explores in detail.
- Taste gate remains the previously recorded **GATE: ERROR** (Chrome startup); it
  was not rerun or represented as certification. Impeccable context loading was
  previously unavailable; existing project context was used directly.
- Existing >500kB bundle warning remains; resulting main JS is about 161kB gzip.

No production deployment, commit, or changes to authenticated pages were made.
