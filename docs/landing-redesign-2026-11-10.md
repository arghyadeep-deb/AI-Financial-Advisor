> Superseded for the current landing by [landing-ink-mint-design.md](landing-ink-mint-design.md). Historical implementation below describes the earlier design.

# Landing redesign — 10 November 2026

## Scope and ownership
Replaced the landing composition in the served ui2 React checkout. No authenticated page redesign, financial rule changes, capabilities or provider configuration were included. Original Landing.tsx and landing.css were backed up in C:/Users/Arghyadeep/Documents/Codex/advisor-landing-redesign/before.

## Direction
Warm editorial finance: existing cream/rust light theme and charcoal dark theme; Newsreader marketing headings and Geist controls. Centred two-line headline, substantial HTML/SVG monthly overview, inspectable source entries, reserve-plan example and a concise boundaries section. No decorative photograph, copied assets, invented customer claims or 3D wallpaper.

Reference principles: https://motionsites.ai/?prompt=evergreen-finance for warm type and spacing; https://motionsites.ai/?prompt=wealthcore for a large financial product preview; https://www.tasteskill.dev/ for deliberate pacing. These are references to composition, not copied designs or code. All rendered visuals are original HTML/SVG using the existing reconciled fictional fixture.

## Implemented
- Clear outcome-led headline and functional sample/account actions.
- Accurate spending chart: rent 15,000, groceries 9,000, utilities 5,000, transport 6,000.
- Source toggle for four expenses, one debt payment and one excluded own-account transfer.
- Visible 40,000 before reserves, 7,500 reserve top-up, 3,250 buffer and 29,250 sample capacity. Detailed calculation available on request.
- Both themes, stacked phone layout, focus transfer to sample heading, semantic table and keyboard buttons, native expandable assumptions.
- One entrance on the substantial product window; no scroll-linked screen swapping, blurred manifesto, continuous motion or scroll-jacking. Reduced motion renders everything statically.
- All figures remain explicitly fictional. Import remains synthetic preview; no live bank, tax filing, money movement or card-match claims.

## Verification
- npm run build: passed (TypeScript + production bundle).
- Codex Chrome extension: inspected desktop light/dark, 390x844 light and 320x740 dark, source toggles, calculation expansion and signup link. No sideways overflow observed; selected transfer amount fits at 320px. Default viewport restored afterwards.
- Screenshots in C:/Users/Arghyadeep/Documents/Codex/advisor-landing-redesign/.
- Existing landing browser tests updated for the new interaction rather than the removed sticky story. Automated results recorded below when complete.

## Automated design gate limitation
GATE: ERROR (the copy (the page showed no <main>, <section> or <h1> to lint); consistency.mjs gave no report (exit 1: Error: Chrome exited early (4294930433)); check.mjs could not run (exit 2: check: Chrome did not start))

The checker could not launch its separate Chrome instance. This is not a design-check pass. Manual Chrome extension verification did render the main/sections/headings. No waivers were added; no checker code was changed. Kit-specific word-highlight effects were not added because the useful interaction is the source explorer; the original fixture and reduced-motion readability take precedence over decorative effects.

## Coordination
Claude Code was contacted through its existing VS Code conversation and confirmed no active workers. It agreed to leave landing files untouched. After the landing was built and manually checked, Claude was assigned the remaining previously agreed Dashboard, Planning, Reports and Chat scope, with financial/privacy gates preserved and no deployment, commits or pushes. Its results must be independently reviewed before reporting completion.
## Final verification
Landing/phone/width browser modules: 14 passed using installed Chrome. Tested widths 1440/1024/768/390/320, both themes and motion settings. Final production build passed. Screenshots: landing-final-light.jpg and landing-final-dark.jpg. The design gate remains ERROR (its own Chrome failed to launch). Scoped app follow-up was reviewed and corrected; see the final Codex section in docs/v2-handoff-report.md for evidence and dependencies.

