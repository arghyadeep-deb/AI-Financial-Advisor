# Landing: Ink / Mint — 10 November 2026

Historical iteration. Superseded by [landing-rust-motion-2026-11-11.md](landing-rust-motion-2026-11-11.md), which restores the cream/rust identity with purposeful motion. Further redesign of the authenticated application remains pending owner direction.

## Scope

Codex replaced Landing.tsx and landing.css and updated the landing-focused browser tests. No financial engine, provider, billing or authenticated screen was changed by this landing implementation. The checkout contains extensive earlier work; this report does not certify it all. No commit, push or deployment was made.

Served checkout: C:/Users/Arghyadeep/Desktop/V.E.C.T.O.R/Projects/AI Advisory/.worktrees/ui2
Live page: http://127.0.0.1:8800/app/
Original landing backup: C:/Users/Arghyadeep/Documents/Codex/advisor-landing-v3-references/before

## References reviewed through Chrome

The four libraries and selected relevant examples were inspected, rather than every item in their catalogues.

- https://21st.dev/ — hero examples and theme gallery, including Accessible Teal by DHxWhy in both modes: https://21st.dev/@dhxwhy/themes/accessible-teal-1791645467533 . Applied deliberate light/dark contrast and a restrained green accent using our own palette.
- https://motion-primitives.com/docs/transition-panel — live example and Code tab; https://motion-primitives.com/docs/animated-number — counter controls. Applied meaningful panel changes and numerical feedback through original React/CSS. No new animation dependency. Animated Background did not finish loading and is not counted as reviewed.
- https://threeui.com/browse?sort=recent — gallery, public Vella Bank and Aureon Markets previews, free Glass AI Button and 3D Paper. Links: https://threeui.com/hero/vella-bank , https://threeui.com/hero/aureon-markets , https://threeui.com/buttons/glass-ai-button , https://threeui.com/three-js/3d-paper . Applied layered material depth, substantial hero presentation and clear buttons. Paid preview overlays retained; no gated source or assets copied. Heavy 3D code was not imported.
- https://motionsites.ai/ — fintech gallery and Cobalt Hour, Wealthcore and Pulse details: https://motionsites.ai/?prompt=cobalt-hour , https://motionsites.ai/?prompt=wealthcore , https://motionsites.ai/?prompt=pulse . Applied dark financial colours, large product presentation and controlled motion. Cobalt's free copy action reported success but the clipboard returned empty; no prompt text was used.

All rendered visuals are original HTML/SVG. Research screenshots and reference-notes.md are in C:/Users/Arghyadeep/Documents/Codex/advisor-landing-v3-references . The two 21st theme screenshot filenames may not identify their visible themes correctly; inspect those images instead of relying on their names.

## Route-specific design system

Light: ice white #f5f8f6, white surfaces, forest ink #132f32, teal accent #176653, deep green buttons #173e33.
Dark: deep blue-green #09191e, surfaces #10272d, pale ink #edf5f0, mint accent/buttons #bdf18f.
Hero plan: mint #c9edaf with dark text in both themes.

Existing self-hosted Geist is used throughout. Large sans headings, consistent edges, understated rules and lightweight icons replace the earlier serif treatment. Palette and header replacement are scoped to .ui-frame-public:has(.lp-v3). Shared authenticated theme tokens are unchanged; the existing theme hook is reused. No external asset requests or dependencies were introduced.

## Page and interactions

1. Landing header: section controls, theme switch, login and account creation.
2. Asymmetric hero: 'Your money. A clearer picture.', working sample action and layered monthly-plan scene with salary/reserve chips. SVG allocation proportions reconcile to income.
3. Accessible Transactions / Spending / Plan tabs: seven source entries, four expense categories, separated debt and excluded own transfer. Finite play/pause walkthrough; no autoplay.
4. Reserve explorer: 6–24 months changes fictional top-up, buffer and remaining capacity. Reset and calculation disclosure work. Exact paise are retained when needed: at 13 months, 6,923.08 top-up, 3,307.70 buffer and 29,769.22 capacity.
5. Expandable explanations of sources, optional AI and limits, followed by account action and typographic footer.

Hero entrance, line drawing, panel changes and button feedback are finite. Reduced motion removes animations/transitions while preserving functionality. No scroll hijacking or continuous particle loop.

## Financial truth

storyScenario.ts is unchanged: salary 80,000; expenses 35,000; debt 5,000; excluded own transfer 10,000; opening balance 20,000 and closing 50,000. Declared savings 120,000, sample reserve target 210,000, default top-up 7,500, buffer 3,250 and illustrative capacity 29,250. All figures are fictional. Reserve controls change this local example only; they neither save a plan nor recommend investments. No bank connectivity, general PDF support, card ranking, live tax service or money movement is newly claimed.

## Verification

- TypeScript and Vite production build: passed; served bundle rebuilt without new dependencies.
- Targeted installed-Chrome suite: 23 passed in 97.77 seconds. Modules: test_landing_journey.py, test_ui_phone_landing.py, test_ui_widths.py, test_ui_issue20_devices.py. Covers 320/390/768/1024/1440 widths, both themes, reduced motion, tabs, keyboard controls, rounding and account navigation. Existing deprecation warnings remain.
- Manual Chrome extension review: desktop and 390-pixel phone in both themes, spending transition, exact 13-month calculation, FAQ and footer. No browser error logs observed. Temporary viewport override reset.
- Final screenshots in the reference directory: landing-final-light-desktop.jpg, landing-final-dark-desktop.jpg, landing-final-light-phone.jpg, landing-final-dark-phone.jpg, landing-final-walkthrough.jpg, landing-final-reserve.jpg, landing-final-reserve-phone.jpg and landing-final-footer.jpg.
- Automated taste gate: ERROR, not PASS. Its own Chrome failed to launch (4294930433), preventing copy/consistency/visual reports. No waivers or checker edits. Normal Chrome extension and browser tests rendered the page. The separate design-context helper also failed; existing project context was read directly.

## Coordination incident

A VS Code file-open attempt accidentally submitted a filepath to Claude's existing chat and resumed its older profile investigation. New tests/web/test_ui_profile_resave.py was observed. Automatic approval review rejected stopping and scope correction because it treated them as interruption of earlier authorised work. The owner explicitly answered 'Let it finish'; that separate run was left alone. Its outputs and any non-landing changes require independent review and are not certified by these landing tests. Preserve its work.

## Handoff

Review this landing and both palettes before extending the direction to the app. Future workers must preserve Landing.tsx and landing.css and rebuild from this ui2 checkout; rebuilding older source may overwrite the served design.
