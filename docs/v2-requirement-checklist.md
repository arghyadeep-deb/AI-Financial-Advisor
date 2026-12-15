# Advisor V2 brief: requirement checklist

Source: Documents/Codex/advisor-review-2026-11-10/claude-frontend-brief.md
Status values: pending / in progress / implemented / verified / blocked / deferred
Last updated: overnight loop, after full browser suite run (133 passed).

| # | Requirement | Owner | Status | Evidence | Remaining dependency |
|---|---|---|---|---|---|
| 1 | Truthful state: profile save, progress, dashboard, portfolio, reports, chat agree | Claude | verified (deficit + surplus) | API + Chrome dashboard/portfolio/reports; tests/web/test_ui_profile_progress_state.py | Capability inventory not yet written |
| 1b | Capability inventory (enabled, disabled, unsupported, blocked, empty, error) | Claude | implemented (documented) | docs/capability-inventory.md; nav reads useShellStatus.ts and routes.tsx | Landing statement copy still hand-written (align to statement-formats state) |
| 2 | One design direction committed | Claude | implemented | docs/design-direction-v2.md | - |
| 3 | Reference map | Claude | implemented | docs/design-reference-map.md | - |
| 4 | Landing rebuilt from scratch, with substantial financial preview and functional sample/account actions | Codex | verified | docs/landing-redesign-2026-11-10.md; 14 landing/phone/width checks; Chrome light/dark and 390/320 | Taste gate could not launch its browser |
| 4b | Accessible source explorer and static reduced-motion reading order replace sticky story | Codex | verified | Landing journey and phone tests; spending/debt/transfers, keyboard and motion | - |
| 4c | Reconciled fictional spending and reserve calculation replace blurred reel/photo band | Codex | verified | Existing storyScenario.ts preserved; 40,000 before reserves, 29,250 capacity | Real imports remain unavailable |
| 4d | Quiet entrance, theme-safe flat surfaces | Codex | verified | No glow, scroll tint or continuous effects | - |
| 5 | Login/sign-up: show/hide password, autocomplete, errors, duplicate-submit guard | Claude | implemented | tests/web/test_ui_auth_toggle.py (2 passed with accessibility) | - |
| 5b | Recovery flow honest | Claude | partly implemented | Auth.tsx reset: says email delivery is not set up here | Reset confirmation screen not built |
| 5c | Privacy facts and notice documents | Owner | blocked | - | Owner must supply facts |
| 6 | Profile: essentials vs enrichment, save status, field errors, no raw Not Found | Claude | implemented | tests/web/test_ui_profile_progress_state.py | Unlock-explanations per group pending |
| 6b | Profile copy: risk comfort not full suitability | Claude | implemented | Profile.tsx hint | - |
| 7 | Shell: core hierarchy, More concise, disabled previews separate | Claude | implemented | routes.tsx nav groups: Money / Analysis / More; disabled features tagged Soon; Monthly report vs Analysis reports and Budget plan vs Investment portfolio labelled | Mobile tab/More check pending |
| 7b | Dashboard hierarchy, source/freshness and next steps | Claude + Codex review | verified within scope | Fresh fictional account, 29,250 estimate; duplicate stale-analysis action removed | Whole-app redesign excluded |
| 8 | Statements: synthetic path works; review decisions carry category | Claude | partly implemented | tests/web/test_ui_isolation.py (3 passed); test_statement_pagination | Real bank layouts blocked by owner |
| 9 | Monthly report and analysis reports distinct | Claude | partly implemented | Chrome: Monthly report page says reports are not available yet and explains what it will show; Analysis reports is a separate entry | Monthly report feature disabled (statements); populated report needs confirmed statement entries |
| 10 | Plan overview, sections and persistence | Claude + Codex review | verified budget journey | Plan overview test; Chrome create, navigation and fresh sign-in persistence | Goals/debts remain experimental |
| 11 | Credit and card matches: honest prerequisites | Claude | partly implemented | Chrome: Credit explains dated self-reported score and that it is not checked; card matches only when numbers support them | Backend card-value engine missing; card calculation not built |
| 12 | Portfolio, health, stocks: scope and copy | Claude | partly implemented | Chrome: Stocks says general education, not recommendations, and shows the no-capacity gate; Portfolio shows the saved-profile plan; Health page loads | Populated Health and Portfolio states not yet inspected |
| 13 | Chat source receipt, fallback, consent, draft recovery and timeout retry | Claude + Codex review | verified within scope | UI states/timeout/API/consent tests; live and reopened receipt in Chrome; phone composer | Real device keyboard not tested |
| 14 | Household/protection capability before creation | Earlier Claude work | partially verified | Household disabled endpoint and no creation action verified earlier | Populated sharing/protection flows excluded from this task |
| 15 | Reminders and settings grouped; destructive actions last | Claude | verified (settings) | Settings order: Appearance, sessions, password, privacy choices, notifications, support, export, delete last; tests/web/test_ui_settings_order.py (2 passed); theme choice tests (2 passed) | Reminder history states not yet verified |
| 16 | Landing and bounded follow-up acceptance | Claude + Codex review | verified within scope | 14 landing/width checks; 37 chat/plan/device/API checks; 6 report width checks; 58 Node checks; build passed | Full repository suite not rerun; taste gate error |
| - | Full browser suite | Claude | verified | 147 passed (final run) | Rerun before handoff |
| - | Backend suite | Claude | verified earlier | 1229 passed, 10 skipped (before frontend-only changes) | Rerun before handoff |
| - | Codex workers | Claude (orchestrator) | not used overnight | - | Available if needed for bounded work |
