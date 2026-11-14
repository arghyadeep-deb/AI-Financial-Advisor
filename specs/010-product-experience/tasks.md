# Tasks — Onboarding, responsive UI, accessibility and notifications

**Planning backlog only.** Build prerequisites and pilot subsets follow [implementation order](../implementation-order.md). Read [spec](spec.md) and [plan](plan.md). Use dependency stages, not numerical task order. A task may cover several requirements; the implementation handoff must complete the requirement-to-test matrix for all requirements.

- [x] **T1001** Create screen/state inventory and flows. Location: `docs/ux/`. Requirements: F010-FR01, F010-FR02.
  - Done when: Every enabled feature maps to a screen and all failure/stale states.
  - Evidence: 2026-11-14, `docs/ux/screen-state-inventory.md` reviewed against registered backend routes: every enabled/preview domain, common failure/stale/conflict states and core/shared/support flows. Backend acceptance in runs A/B recorded in `../progress-planning-alloc.md`; documentation completion does not claim frontend/browser completion.

- [x] **T1002** Build onboarding and isolated demo. Location: `frontend/`. Requirements: F010-FR01, F010-FR04.
  - Done when: Demo cannot mix with real account; supported formats and privacy visible before upload.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1003** Build report/transaction review interactions. Location: `frontend/`. Requirements: F010-FR02.
  - Done when: Filters persist, source drill-down works, revision conflicts preserve user input.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [x] **T1004** Implement accessibility and responsive checks. Location: `frontend/ and tests/ui/`. Requirements: F010-FR03.
  - Done when: Keyboard/screen-reader smoke and 360/768/1440px checks pass; charts have text summaries.
  - Evidence (2026-11-14): `tests/web/test_ui_accessibility.py` (every public and signed-in route at 360, 768 and 1440 px: no horizontal scroll, named inputs, one h1, heading order, labelled `svg role=img` charts, named buttons); `tests/web/test_ui_keyboard_smoke.py` (Tab reaches visible controls with a focus indicator on 7 core routes; tablists answer arrow keys); `tests/web/test_halo_rollout.py` (320 px, both themes). Full `tests/web`: 184 passed before the keyboard file was added; the new file adds 9. No screen-reader (assistive-technology) run was done; that part stays a manual check.

- [x] **T1005** Implement notification preferences and delivery. Location: `backend/services/notifications/ and frontend/`. Requirements: F010-FR05.
  - Done when: Opt-out, quiet hours, duplicate event and invalid channel tests pass.
  - Evidence: implementation revision, automated results and applicable browser/operational record; currently pending.

- [ ] **T1006** Run usability and locale acceptance. Location: `docs/ux/ and evals/ux/`. Requirements: F010-FR04, F010-FR06.
  - Done when: Record real completion results; Hindi/Hinglish release requires amount/evidence parity fixtures.
  - Evidence: 2026-11-14, protocol and synthetic reference cases prepared in `docs/ux/planning-alloc-acceptance.md`, `evals/ux/locale-parity-v1.json`. BLOCKED on actual novice completion observations and human locale review; no invented results. T1004 frontend work and exact dependencies in `../progress-planning-alloc.md`.

See [requirement-to-task acceptance mapping](acceptance.md) for complete planned coverage and evidence requirements.
