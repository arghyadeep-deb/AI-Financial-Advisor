# Advisor landing: rust, cream and purposeful motion

Composition update: see [landing-reference-preview-2026-11-11.md](landing-reference-preview-2026-11-11.md)
for the latest owner-review preview. The palette and calculation behaviour below remain applicable.

Current direction, 11 November 2026. Supersedes the palette and motion direction in
`landing-ink-mint-design.md`. Scope: public landing only; existing account screens,
backend contracts and financial calculations are unchanged.

## Direction

- Surface mode: Persuade. Audience: people exploring a personal-finance planning pilot.
- Character: warm, exact, thoughtful. Material: an inspectable monthly ledger.
- Restore existing Ledger tokens: cream #F2EEE6, near-white #FBF9F5, rust #B4441C;
  dark warm charcoal #121110, panel #1B1917, terracotta #E8794E.
- Newsreader for marketing headings and the wordmark; Geist for controls and numbers.
- Latest owner refinement: dark landing surfaces use neutral charcoal #161616 and
  #202020, ivory #EEE9DF headlines, figures and primary buttons, and muted copper
  #C3977C on small interaction cues. Light-mode rust/cream tokens are unchanged.
  The footer follows the selected theme, with a smaller closing heading and spacing.
  These landing-only overrides supersede the inherited dark palette listed above.
- Preserve the current content order, accurate fictional example, keyboard paths,
  manual tabs, mobile readability and pilot data notice.

## Motion

1. Headline enters once, line by line, in 700ms with a 90ms stagger. No repeating text.
2. Hero illustrates income -> spending -> debt -> emergency savings -> buffer ->
   money remaining. Highlight each deduction and roll the displayed balance from
   ₹80,000 through ₹45,000, ₹40,000, ₹32,500 to ₹29,250. Settle without a highlight.
   Sequence lasts under four seconds. Replay is explicit; there is no loop.
3. Calculator values use sliding digits, preserving Indian number grouping and paise.
   Animation receives already-formatted strings. It never performs financial rounding.
4. A shared tab underline moves in 240ms following click or keyboard selection.
   Panels stay manual. No automatic tab cycling or repeated section reveals.
5. Reduced motion shows the final hero immediately, disables replay, and sets digit
   and underline movement to zero duration. Changing the preference mid-sequence
   settles the example. Hiding the page also ends the introductory sequence.
6. Screen readers receive one exact formatted value rather than all rolling digits.
   Hero animation has a stable final-result alternative; it does not announce each step.

## References and code provenance

- https://motion-primitives.com/docs/sliding-number — changing financial figures.
- https://motion-primitives.com/docs/text-effect — a restrained line entrance.
- https://motion-primitives.com/docs/animated-background — continuity of tab selection.

These are adapted interaction ideas. Implementation is original project code using
the already-installed `motion` package; no third-party source was copied and no
dependencies were added. The original Sliding Number source was inspected; its
measurement dependency and spring behaviour were not imported. The project version
uses formatted strings and bounded tween transitions instead.

## Verification

TypeScript and Vite production build pass. Browser checks cover replay, preference
changes during animation, exact formatted paise, final visible glyph alignment,
keyboard tabs and menu, and responsive layouts at 320, 390, 768, 1024 and 1440 in
both themes and motion preferences. Rendered desktop, mobile, calculator, tabs and
footer captures are retained in the local review evidence folder.

The Taste checker remains **GATE: ERROR**, inherited from its failed Chrome startup;
its instructions say not to rerun after ERROR. It has not certified this page.
Existing Impeccable context loading was unavailable; project context was read directly.
Build has a >500kB JS chunk warning (approximately 159kB gzip), not a build failure.

Owner-approved privacy and service terms remain a separate dependency before real
financial data. This change retains the fictional-data pilot notice.
