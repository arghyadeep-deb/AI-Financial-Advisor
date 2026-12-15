# Queued V2 frontend enhancement brief (NOT STARTED)

Status: QUEUED. Start only after the current frontend chain has finished and its verification is recorded (money fix, frontend completion, landing pinned transition, final review, full tests/web run). Do not interrupt active workers or start overlapping frontend changes.

Scope: improve AI Financial Advisor V2 in place. Do not create a V3 app or replace working features with a new template. Do not deploy or publish. Do not commit, push or merge without the owner's OK.

## Orchestration
Claude orchestrates Codex workers and reviews their evidence. Set the model explicitly for every worker; record the requested model; claim the actual model only when verified. Astra is prohibited.
- gpt-6-luna: bounded copy, straightforward styling, documentation.
- gpt-6.1-terra: frontend components, responsive layouts, interaction, browser verification.
- gpt-6.1-sol: cross-screen architecture, financial presentation correctness, privacy-sensitive UI, final review.
Integrate shared design components before screens that depend on them. Delegate in parallel only when file ownership is clear.

## Step 0: baseline
1. Read repository instructions, the frontend plan, design system, implementation records and outstanding issues.
2. Review current V2 in the browser: landing, login, dashboard, statement upload, transactions, reports, planning.
3. Keep whatever already satisfies this brief. Record the baseline revision and before-screenshots.
4. Preserve unrelated working-tree changes.
5. Produce an ordered task list with dependencies and models.

## Design references (inspiration only; do not copy code, imagery, claims or decorative elements)
1. motionsites evergreen-finance (https://motionsites.ai/?prompt=evergreen-finance): warm cream surfaces, editorial typography, consistent spacing, considered financial-card composition. Keep Advisor's cream/rust identity readable; use a readable sans for controls, tables and figures; use expressive headings selectively.
2. motionsites wealthcore (https://motionsites.ai/?prompt=wealthcore): prominent product preview; clear hierarchy between headline and numerical cards; restrained layering. Build an ORIGINAL hero preview of a fictional monthly overview (income, expenses, remaining money, progress to a goal), labelled sample data, all figures reconciling, rupees with Indian grouping. No invented returns or unsupported investment recommendations.
3. tasteskill.dev (https://www.tasteskill.dev/): smooth section pacing, coordinated entrances, visual continuity. One landing sequence: statement upload -> transactions grouped into categories -> monthly summary -> goal or budget plan. Understandable without animation; no forced scrolling; show only supported capabilities; label planned ones clearly.
4. motionsites finance-assistant (https://motionsites.ai/?prompt=finance-assistant): group spending, income, portfolio and cash flow; vary card sizes. Organise the signed-in dashboard around: What is my monthly position? What needs attention? What should I do next? Solid readable surfaces. No portrait wallpaper, low-contrast glass panels, icon-only navigation or unexplained wealth scores. Distinguish savings, cash balance, investments and income accurately.
5. motionsites nimbus-demo (https://motionsites.ai/?prompt=nimbus-demo): structured layout, readable tables, status indicators, clear navigation. Apply to statement review, transaction filtering, import history and source details. Explain statuses in plain language; show source dates and data freshness.
6. gsap.com (https://gsap.com/): motion reference only if the effect justifies a dependency. Prefer CSS or the existing stack; no overlapping animation libraries.
If a reference is locked or its media is unavailable, record the limitation and continue with an original implementation. Do not buy access, create accounts, or copy proprietary assets or code.

## A. Shared visual system
Reusable colour, type, spacing, radius, border, shadow and motion tokens. Warm minimalism, editorial headings, figures easy to compare. Warning/error colours distinct from decorative rust. Consistent icons with accessible labels. Avoid every section being the same rounded white card.

## B. Landing page
Clear headline on what the product actually does. One primary and one useful secondary action. A substantial original product preview. Workflow-based feature sections using real interface elements. One coordinated scroll story. Honest privacy, product-limit and trust information supported by the implementation. No fabricated logos, certifications, integrations or testimonials.

## C. Signed-in application
Clear page hierarchy and sensible navigation. Prioritise monthly position, pending reviews and next actions. Each chart answers one clear question and shows units, dates and a textual summary. Detail is available without overwhelming first-time users. Visually related to the landing page but optimised for daily use.

## D. Statement upload and review
Accepted formats and current limitations stated. Distinct uploading, processing, needs-review, successful and failed states. Recovery actions for errors and unsupported files. Uncertain transactions reviewed before being presented as confirmed facts. Keep existing validation, duplicate detection and privacy controls.

## E. Responsive behaviour and accessibility
Verify desktop, tablet and narrow mobile. Tables usable on small screens. Keyboard navigation, visible focus, accessible forms. Reduced-motion preferences respected. Readable text contrast. No essential hover-only actions.

## F. Performance and financial correctness
No heavy effects on routine dashboard screens. No layout shift. No unnecessary animation dependencies. No decorative animation implying processing or success that has not happened. Preserve API contracts and real functionality. Clearly distinguish sample, missing, stale and confirmed data. Keep tax, allocation and other feature restrictions. An expense deficit must never look like investable money.

## Verification and completion
Realistic synthetic data. Check: landing-to-sign-in journey; dashboard populated and empty; supported statement import; unsupported or failed import; transaction review; report viewing; planning screens touched. Loading, empty, error and success states. Keyboard, mobile and reduced motion. Production build and relevant existing tests. Before/after browser screenshots; judge the rendered result, not the source.

Deliver: changes grouped by screen; which reference informed each; before/after evidence; checks and results; remaining or blocked items stated explicitly; worker and model routing used. Do not mark unverified work complete.

## Addendum: light and dark themes (queued with the same brief)
- Implement and verify both themes across the landing page and the signed-in app.
- Light: warm cream surfaces, dark readable text, restrained rust accents.
- Dark: warm charcoal surfaces, softer light text, adjusted rust accents, designed deliberately (not an inversion).
- Shared semantic colour tokens for backgrounds, surfaces, text, borders, controls, charts and status. No hardcoded screen-specific colours.
- Accessible Light / Dark / System control. New users default to System. Remember an explicit choice.
- Apply the correct theme before the first visible render (no flash of the wrong theme).
- Cover navigation, forms, tables, charts, tooltips, dialogs, notifications, upload states, empty states and errors.
- Product previews and illustrations adapt per theme; sample data stays consistent.
- Charts readable and categories distinguishable in both themes; never convey meaning by colour alone.
- WCAG AA contrast in both themes, including muted text, controls and focus indicators.
- Switching theme preserves entered data, active uploads, filters and navigation state.
- Reduced motion respected; no elaborate theme-switch animation.
- Verify desktop and mobile in both themes, System preference changes, and persistence after reload.
- Screenshots and verification results for both themes in the final report.
- Build both themes through the same component system; preserve existing V2 behaviour.
