Kind: software / personal-finance controlled pilot for people in India.
Direction: retain Advisor's cream/rust Ledger tokens, Newsreader headings and Geist interface text; use the product's source rows and arithmetic as the visual material.

# Landing design handoff — issues 18 and 19

9 November 2026 · W2A-LANDING-PLAN · **Document only; proposed implementation.**

Issue 18 is the statement → checked transactions → monthly report → budget/goal narrative in this assignment. Issue 19 is addressed here through its composition, scroll-state, motion, accessibility and mobile architecture. The supplied historical review has ten findings, not original issue definitions numbered 18/19; this document uses the assignment's numbering and does not invent a separate issue description.

## 1. Evidence, boundaries and design intent

Read inputs: repository/ancestor instruction search; `specs/implementation-progress.md`, `specs/current-status.md`, `specs/decision-register.md`, `specs/release-gates.md`, `specs/financial-rules.md`, features 002/006/010; `docs/scenario-contract.md`; `docs/statements-reports-contract.md`; current `frontend/app/src/views/Landing.tsx`, `landing.css`, Statements/Monthly/Planning source, routing, shared UI and style tokens. No repository AGENTS.md or CLAUDE.md was found by the repository search. An ancestor CLAUDE.md was found and read; it contained no instructions.

The historical browser review at the supplied absolute path was read. Its cream/rust direction is preserved. Its findings are evidence from an earlier inspection, not current verification results.

Current re-check, without modifying the build:

- `GET http://127.0.0.1:8800/app/` returned **200**. The referenced `/app/assets/main-B_45MY0F.js` still contains the calculator headline, `Safe to invest` and `Try it with your numbers`; it does not contain the proposed `Read the sample month` CTA. Current Landing source still has the three-input calculator and crypto-bearing sample. This confirms that the proposed story is absent from the inspected source/served bundle; it is not a new browser walkthrough.
- The requested `design/v2/shots/` directory does not exist. Reviewed the existing `design/v2/shots-ledger/landing-light-1440.png`, `landing-light-390.png` and `landing-dark-1440.png`. They support keeping the typography, paper ground, restrained controls and ruled arithmetic. They are historical stills, not proof of current animation, responsive correctness or feature availability.
- The public [Taste Skill reference](https://www.tasteskill.dev/) was reachable through the web reader. Its single-subject sections and staged before/after presentation informed this plan. Browser access inventory reported its host unavailable; native Chrome selection was then rejected with `Computer Use was not approved to use Google Chrome`. Live composition and transition timing were **not visually verified**. No reference code, imagery or signature effect is copied.
- Applied the installed `.claude/skills/design-taste-frontend/SKILL.md` and its layout, system, copy and motion guidance. This is a constrained plan within an existing product system. No dealer/gate/build scripts were run: they produce artifacts outside this worker's sole owned file. No dealt layout/moment or `GATE: PASS` is claimed. Persistent fictional/preview labels and data provenance are task requirements even where the general skill discourages sample labels.

**One narrative:** show one fictional source, inspect its two entries, read the resulting shortfall, then use that finding to start a budget or reserve-goal draft. The product remains the subject at every stage. The final action is understandable even if all motion is disabled.

Voice card: an English-speaking pilot guide; concrete nouns and short explanations; evidence before interpretation; no invented speed, accuracy, security, customer or outcome claims.

## 2. Release labels and financial boundaries

Use these distinctions in visible copy and in the implementation handoff. Existing code does not establish public release approval.

| Capability | Status to communicate | Landing treatment |
| --- | --- | --- |
| Public landing, login and account creation routes | Existing public-facing entry surfaces; no new launch approval asserted | Keep existing shell and routes. Main page action reads the fictional example. |
| Manual profile, profile-based estimates and manual planning records | Existing controlled-pilot functionality, source-backed; not re-tested end-to-end by this worker | Closing secondary action may open `#/signup`. Describe entries as declared estimates. |
| Fictional statement import/review and monthly report | **Synthetic-only preview**; enabled only in an authorized non-production sandbox | Every relevant screen header says `Fictional example · Synthetic preview`. Never say a genuine bank layout is supported. |
| Mapped CSV | Existing explicit mapping path within gated scope; balances/coverage may remain unknown | Do not advertise unrestricted bank compatibility. It is not the balance-verified specimen used below. |
| Monthly CSV export | Existing backend capability within selected synthetic scope; browser delivery unverified here | Optional factual mention only; no dead download control in the story. |
| Real bank adapters, PDF imports/OCR and monthly PDF exports | Unavailable / gated | No bank logos, PDF document visual, upload-any-statement promise or PDF export button. |
| Personalised allocation, returns and wealth projections | D05/publication gates remain closed | No allocation chart, named product, return curve, retirement corpus or crypto sample. |
| Tax, household sharing, live providers, billing, execution and filing | Outside this landing brief; D04/D05/D06 and pilot gates unchanged | No capability or compliance claim added. |

Released public functionality and synthetic preview must never share an unlabeled success treatment. In particular, this design does **not** label the statement-to-report journey as released for real data. Promoting any preview to released requires the responsible owner to supply the applicable gate evidence; animation state cannot do that.

The AI only explains an already computed result. The landing uses a static, approved explanation and never calls a model. A fixed explanation must not carry a fake live-generation indicator. No money moves, profile saves, uploads, account creation, consent changes or report generation occur by scrolling.

## 3. One synthetic scenario across the whole page

Use **`fin-scenario.v1`, income ₹45,000 variant**, from `docs/scenario-contract.md`. For source visuals, use the already documented January 2026 fictional statement in `docs/statements-reports-contract.md`, rather than inventing a new household or allocation. Call the view fixture `landing-month.v1`; this is a proposed frontend representation, not a new financial rule or evidence of a completed import.

### Source specimen and transaction lineage

| Source fact | Exact value / meaning |
| --- | --- |
| Format | `synthetic-inr-v1`, fictional CSV/text; render as a CSV sheet, not a bank PDF |
| Account token | `SYNTH_A`, a fictional identifier, not a bank/account number |
| Statement interval | 1–31 Jan 2026 |
| Opening balance | `2000000` paise = ₹20,000.00 |
| Source row 3 | 2 Jan 2026 · Synthetic salary · `SAL-1` · `4500000` paise · income |
| Source row 4 | 5 Jan 2026 · Synthetic expenses · `EXP-1` · `-5500000` paise · purchase |
| Closing balance | `1000000` paise = ₹10,000.00 |
| Balance identity | ₹20,000.00 + ₹45,000.00 − ₹55,000.00 = ₹10,000.00 |
| Selected-account coverage in this specimen | 31/31 days, balance check matched; only this fictional account/month |
| Household coverage | Undeclared inventory; complete selected-account coverage does not establish complete household coverage |

Use `SAL-1`/`EXP-1` and source row numbers as the visual continuity device. Keep their dates, signed amounts, descriptions and classifications identical from statement to review to report. Real import/entry UUIDs are not available; omit them from the landing rather than minting IDs that appear resolvable.

### Report facts and profile-estimate facts stay distinct

| Fact | Exact value / presentation |
| --- | --- |
| Recognised income / spending in the sample report | ₹45,000 / ₹55,000 |
| Signed surplus / cash movement | −₹10,000 / −₹10,000 for these two source rows |
| Monthly shortfall | ₹10,000 |
| New eligible investment contribution | ₹0 for this deficit case; no investment instructions |
| Expense budget category from the backend specimen | `other`, displayed as `Other`; actual ₹55,000, **budget limit not supplied** |
| Declared monthly debt payment | Explicit ₹0, independently of unknown card spending |
| Declared savings | ₹30,000; profile estimate, not the statement closing balance |
| Profile reserve target / current gap | ₹3,30,000 / ₹3,00,000 |
| Affordable proposed reserve funding this month | ₹0; no posted top-up or saved commitment is implied |
| Reserve coverage | 6/11 months, displayed 0.5 months; six months is this profile-rule example's target, not a universal requirement |
| Credit score / card spending | Unknown; do not display ₹0 or a score |
| Budget limit / goal date / funding account | Not supplied; no default amount, deadline or account is selected |
| Returns, retirement amount, goal feasibility and wealth trajectories | Unavailable; omit numeric projections and chart scaffolding |

**Do not merge bases:** the statement's ₹10,000 closing balance is evidence about one account; ₹30,000 is the canonical profile's declared savings estimate. No complete account inventory explains the difference. Do not invent a second account, sum the two values, promote savings to verified liquid cash or use the report to claim verified household investment capacity. The final goal preview explicitly says `Profile estimate`.

Store money in the proposed frontend fixture as signed **integer-paise strings** with nullable fields for unknowns. Convert to `bigint` only for exact formatting/checks; use `groupIndian` on digit strings and split whole rupees/paise with integer operations. Source rows use two decimals; headline report amounts use whole rupees because these exact specimen values have zero paise. ES2022 is already the app target. Do not run fixture money through floating rupee conversion, `parseINR`, `formatPaise`, a percentage multiply or animated counters. No new financial calculation belongs in this view.

An explicit zero is evidence only in its stated scope. Blank draft values remain null through rendering and interactions. Formatting must produce Indian grouping, including ₹3,30,000 and a verification case of ₹1,18,24,657.00.

## 4. Narrative and composition, chapter by chapter

At 1440×900, use four screen-length chapters: source, checked transactions, report, plan. The middle two chapters share one contained two-screen visual stage. Closing actions and a short factual footer sit in the plan chapter; do not add generic feature grids between the cause and result. Content may grow on small/zoomed screens as specified below.

Use the existing 1120px content maximum, equal outside edges and spacing tokens. At desktop, copy occupies five of twelve columns, the product six, with one column of separation. Headings/copy stay on the left throughout; the app frame ends on the right content edge. At 1440 the full frame must be legible at actual interface text size, without a scaled-down full dashboard/sidebar. There is one shared card/frame recipe and no card inside another card.

### Chapter 1 — A fictional statement

**Idea:** the source is inspectable before the product interprets it.

**Copy outline:** h1 `Monthly money, explained for people in India.` Lead: `Follow a fictional statement through checked entries, a monthly report and a plan. Fixed rules calculate the figures. The AI explains them.` Primary button: `Read the sample month`. Secondary text action: `Create a pilot account` → `#/signup`. Fact line beside the actions: `Free controlled pilot. Statement imports are a synthetic-only preview.`

**Visual:** one upright CSV sheet within the existing Card frame. Its chrome reads `Statements` and `Fictional example · Synthetic preview`. Show the Jan 2026 interval, fictional token, opening and closing balances, the two dated signed rows, and a quiet `Awaiting review` status. This is source content, not a drag-and-drop zone. Row numbers 3/4 and references are visible. Render live HTML text and table rows, with a short accessible table caption. No decorative tilted stack, mouse-following tilt or bank branding.

**Real screen named:** `Statements`, `#/statements`, implemented in `frontend/app/src/views/Statements.tsx`, with source/review UI in `views/statements/Imports.tsx`. It is the preview's real destination, not a claim the landing mounted the authenticated screen.

The statement frame is visible from first paint. The optional one-time entrance introduces the heading/action hierarchy; it never delays access to the specimen. On phones, use a compact two-row specimen, without the surrounding unused desktop chrome, so the primary action and an intelligible piece of the actual source appear early.

### Chapter 2 — Checked transactions

**Idea:** confirmation and balance reconciliation have separate meanings.

**Copy outline:** h2 `Check the entries before they count.` Body: `Compare each entry with its source. In this fictional example, the two amounts reconcile to the closing balance.` Explain beside the product: `A checked statement covers its selected account and dates. Missing accounts still matter.`

**Visual:** the same two source rows in the real review-table language: date, description, signed amount and classification. The expense row is selected for inspection; a source-detail block shows `EXP-1 · source row 4` and the balance equation. The sample's settled state reads `2 confirmed sample entries` and `Balance check matched`. Its frame always retains `Fictional example · Synthetic preview` and `Household coverage not declared`.

The view shows a prewritten confirmed example, not a pretend user click. If both awaiting-review and confirmed states are illustrated, use explicit `Before review` / `After review — fictional example` text. Scroll progress never produces a toast, writes a transaction, calls resume, or announces that the visitor confirmed anything. A `Show source` disclosure may be the one interactive inspection control, using native details/summary and immediate open/close.

**Real screen named:** `Statements → Your imports → Review`, `#/statements`, from `views/statements/Imports.tsx`; account selection and explicit CSV mapping stay with the existing Statements workflow. Do not invent a new Transactions route. The eventual product navigation owner can rename routes independently.

### Chapter 3 — A monthly report with a visible limit

**Idea:** the totals explain the next action and retain their evidence scope.

**Copy outline:** h2 `The month has a ₹10,000 gap.` Body: `The sample has ₹45,000 coming in and ₹55,000 of spending. Start with that shortfall when planning the next month.` Scope line: `January 2026 · one fictional account. Household coverage is not declared.`

**Visual:** within the same upright app frame, header `Monthly report`. Use Ledger rows for income ₹45,000, spending −₹55,000 and signed surplus −₹10,000, then one shortfall callout of ₹10,000. Show `New eligible investment contribution: ₹0` as a subordinate result, with no empty allocation/wealth chart. Keep source references available under `Entries behind these numbers`. A distinct scope strip says `Selected account: 31/31 days checked · Household coverage not declared`.

A static explanation reads: `Spending is ₹10,000 above income in this example. Address the monthly gap before adding an investment contribution.` Label it `Explanation of the rules result`, not `AI is thinking`. The model is absent from this preview. Missing prior-month, net-worth and projection evidence remains unavailable; there are no invented trend arrows or comparison percentages.

**Real screen named:** `Monthly report`, `#/monthly`, implemented in `views/Monthly.tsx`. This is the ledger report, distinct from `#/reports`, which displays profile analysis sections. Do not mount Reports as a substitute for the missing monthly journey.

### Chapter 4 — A budget draft and a reserve goal

**Idea:** take the finding into an explicit plan without promising an affordable contribution or a deadline.

**Copy outline:** h2 `Start the plan with the monthly gap.` Body: `Choose a spending limit and a goal date when you have them. The reserve example uses declared savings, so it stays an estimate.` Closing primary button repeats `Read the sample month`; secondary action `Create a pilot account` → `#/signup`.

**Visual:** a Plan frame with two ruled regions, not two floating dashboard cards. `Budget draft`: `Other` actual ₹55,000 from the sample report; `Monthly limit: Not supplied`; `Budget comparison: Unavailable`. This does not call actual spending a budget or silently set a limit of ₹45,000. `Emergency reserve — Profile estimate`: declared savings ₹30,000, example target ₹3,30,000, remaining gap ₹3,00,000, affordable proposed funding this month ₹0; date/account not supplied. Keep `Draft example — nothing saved` visible. No progress animation, completed goal badge, investment action or date forecast.

**Real screens named:** `Plan → Budgets / Goals`, `#/planning`, implemented in `views/Planning.tsx` and `views/planning/RecordForm.tsx`; `Profile`, `#/profile`, is the source of the separate declared-savings basis. The visual is an explanatory composition of these existing concepts. Automatic report-to-goal creation, prefilled saved records and a linked reserve-goal calculation are **preview design**, not claimed existing integrations.

The closing copy can say `Unknown values stay marked as unknown` as a product contract, but cannot assert that every current persistence path already satisfies it. The separate profile/API owner must resolve the remaining optional-value work in `docs/scenario-contract.md` before that is advertised as verified behavior.

## 5. Scroll and pinned-state contract

The **only** scroll-linked moment is the middle `LandingStory`: checked transactions becoming the report inside one app frame. No other card, heading or section reveals on scroll. The source hero and Plan chapter scroll normally. No scroll snapping, wheel/touch interception, smooth-scroll library, document-position writes on scroll or parallax.

### Eligibility and geometry

- Enhancement is allowed only when `(min-width: 1100px) and (min-height: 800px) and (prefers-reduced-motion: no-preference)` matches and both middle screens fit at full text size. Use actual header height, not the mobile topbar token: the public header currently differs from the signed-in shell.
- Give the middle story a 2×`100svh` containing block; the visual stage is sticky inside it, top = measured public-header height plus `--s-5`, with enough bottom padding for its border/focus ring. Text chapters remain in ordinary document flow and each occupy one screen. The pin ends at that container's end and cannot overlap Plan or the footer.
- If either frame's measured natural height exceeds the available stage height, **disable pinning and use the complete static layout**. Do not shrink text, crop warnings or create a scroll trap. Height/width measurements choose a layout only; they never calculate money.
- All content initially renders in a complete linear layout. The hook adds an enhancement attribute only after successful measurements/media checks. Observer failure, unsupported APIs, disabled motion controller or hydration errors leave ordinary flow intact. No default opacity-zero content.

### Deterministic state model

Let `Y` be page scroll position, `T` the story's document top, and `D = storyHeight − stageHeight`. If `D <= 0`, use the static layout. Otherwise `p = clamp((Y − T) / D, 0, 1)`. These are layout pixels, not financial amounts. Use one passive scroll handler and one requestAnimationFrame at a time; read geometry after resize/font readiness, not on every row render.

| Position / event | Visual state | Reading and focus behavior |
| --- | --- | --- |
| Before the story, or `p < 0.45` | `transactions` | Complete checked-row screen; no fading text |
| `0.45 <= p <= 0.55` | One `transition` to report, direction-aware | Outgoing and incoming layers are non-interactive decoration; semantic chapter content remains present |
| `p > 0.55`, through story exit | `report` | Complete report screen; same amounts and references |
| Reverse scroll | Same thresholds in reverse | No accumulated counters, reset, new request or loss of disclosure state |
| Fast scroll / restored position / direct page entry | Compute state from the current position on first valid measurement | No waiting to play prior steps; render the destination state immediately |
| Resize, zoom, font load or media change | Recheck fit; recompute state or remove enhancement | Preserve page position and focused elements; never auto-scroll to compensate |
| Hook unmount | Remove listener, frame request, media listener and observers | No stale global styles or state on other routes |

Use the scroll-linked interval to change **only** app-frame presentation: a neutral divider/source connector resolves into the report total and a short crossfade replaces the screen as a single unit. Financial values appear fully formed; no ₹0→₹45,000 count or row-by-row movement. Respect one frame size sized to the taller middle view; no animated frame height or layout shift. The animated layers are `aria-hidden`, inert and have no focusable children. Hide them from accessibility from the outset.

Keep the full two chapter descriptions and data in reading order as the semantic source. In enhanced desktop mode their accessible tables may use the existing screen-reader-only technique while the visual duplicate is shown; static/mobile/reduced-motion mode shows those same semantic screens inline. Do not set `aria-hidden` on a focused subtree. If an inline interactive source disclosure has focus, hold the static presentation for that visit rather than switching/removing it. The decorative stage never receives focus.

Do not announce scroll updates in a live region. The visitor can read all chapter headings/tables without scrolling through every state. An optional chapter list is an ordinary ordered list with named buttons, not ARIA tabs; `aria-current="step"` may mark a settled chapter without live announcements.

The current app uses hash routing. Do **not** add `href="#report"` or replace `location.hash` for chapter navigation. The primary read button calls `scrollIntoView`, then focuses the target chapter heading with `preventScroll`; reduced motion uses `behavior: auto`. React route changes/Back remain owned by the existing router. No history entry is added for scroll progress.

## 6. Animation inventory and reduced-motion alternative

Every animation has a finite purpose and a complete static equivalent. Existing pointer tilt is removed from the landing design. Motion never communicates the only indication of status.

| Motion | Purpose and normal treatment | Reduced-motion / fallback |
| --- | --- | --- |
| Hero entrance, once per mount | Heading/lead/action hierarchy, at most `--dur-hero` 320ms with a small 8px translation; specimen visible immediately; no masked money | All content visible at rest from first paint; no transition/translation or replay |
| Middle chapter pin | Keep the same rows in view while their report is explained; native sticky only within the two-chapter container | Remove sticky positioning and reserved track height; render both complete views in flow |
| Transaction → report swap | One whole-screen opacity swap within the 0.45–0.55 interval; no rotation, zoomed text or monetary interpolation | No swap layer; transactions followed by report as separate full views |
| Source-to-total divider/connector | Briefly locate the origin of the total during that same contained transition; transform/opacity only | Static divider; source reference and total remain written out |
| Read/chapter navigation | A user-invoked smooth scroll, not scroll-driven page steering | Instant native jump and the same heading focus |
| Buttons and links | Existing UI hover/press/focus system; use existing `--dur-hover` and `--ease`; fine pointer only for displacement | Immediate color/border/underline feedback; no displacement, scale or animated underline; focus ring remains immediate |
| Source disclosure | Native details/summary, no animated height | Same immediate open/close behavior |
| Theme change | Existing theme control, no scroll-dependent palette change | Same immediate theme update |

No loops, auto-playing video, pulse, timed tabs, carousel, shader, WebGL or ticking financial counter is proposed. There is no continuous animation requiring a pause control. A runtime change to reduced motion removes the enhanced stage immediately, preserves the reading order and never leaves an opacity-hidden panel behind.

## 7. Responsive, keyboard and failure behavior

- **Desktop, 1440×900:** source 1 screen, middle story 2 screens, Plan/close 1 screen. Use the existing tokens: page `#F2EEE6`, card `#FBF9F5`, ink `#1C1915`, accent `#B4441C`; dark mode uses the existing corresponding tokens, never a new inverse palette. At 1024 or short windows the same composition becomes static.
- **Tablet, 768/820:** one column, text then the associated full view, no pin, no transform. Chapters grow to their natural height; no fixed-height overlap. Keep equal `--s-5` side padding and `--s-7` chapter spacing. At 1024 preserve readable split only if it fits; otherwise stack.
- **Phone, 390/360/320:** one column, `--s-4` outer gutters, 16px body/input text, 13px minimum meta text. Use existing 40px display scale; do not squeeze a heading to preserve a screen count. Chapter lengths grow with text/zoom. No empty sticky runway, duplicated decorative stage or sideways document scroll. Actions stack to full width, at least 44px high with 8px separation.
- **Mobile source/review:** render each of the same two transactions as a labeled row group: date/description, signed amount, classification and source reference. Preserve every fact in DOM order. Desktop tables retain semantic row/column headings; mobile groups use an equivalent definition-list structure. Do not clip the amount column or use `transform: scale` on desktop screenshots.
- **Mobile report/Plan:** Ledger rows may wrap labels, but each amount stays unbroken. Put `Profile estimate`, coverage and `Not supplied` beside the number they qualify. All information from the desktop appears inline; none depends on hover.
- **Keyboard:** retain the shell skip link/landmark, one h1 then chapter h2s and frame h3s. CTA moves focus only on explicit activation; scrolling never steals it. Source disclosure is operable with Enter/Space. No focusable imitation upload, confirm, save or export controls. Tab order follows the narrative; no positive tabindex.
- **Public shell dependency:** Log in must be visible or reachable in an accessible menu at 390/320, as well as Create account. Current shell source/historical screenshot hide login on a phone. This requires the shell owner's change, not a duplicate header inside Landing. Keep theme control and route behavior with that owner.
- **Availability/failure:** the landing is a static fictional specimen and makes no API calls. A backend outage cannot replace it with a spinner. If sandbox statement features are disabled, the preview remains clearly labeled and the primary read action still works. Authenticated workflow links, if later added, must land on the real gated/empty state; they cannot enable flags.
- **Sources and stale states:** real screens must retain existing unknown/coverage/stale banners; the landing must not extract a flattering figure while hiding its qualification. This specimen is fixed, not a current timestamped analysis. Do not add `Just updated`, model/provider status or a fake freshness receipt.

## 8. Exact frontend implementation handoff

These are **requests for the next authorized frontend owner**, not files edited in this task. Keep the public interfaces below local to Landing so concurrent statement/report/profile workers can proceed without a shared-screen refactor.

### Files to modify

| Exact path | Change / contract |
| --- | --- |
| `frontend/app/src/views/Landing.tsx` | Assemble statement hero, LandingStory, BudgetGoalScreen and close/footer. Replace existing calculator, tilt handlers, generic step/rule grids and crypto allocation sample with this narrative. Keep the existing exported `Landing()` route contract. No API/model calls. |
| `frontend/app/src/views/landing.css` | Own all page-scoped `.lp` layout, semantic-screen/static layout, one contained sticky stage, responsive rules and reduced-motion overrides. Consume existing tokens. No global token/reset/card override and no inline style attribute required. |

### Files to create

| Exact path | Exports and responsibility |
| --- | --- |
| `frontend/app/src/views/landing/storyScenario.ts` | Read-only `LANDING_SCENARIO`, `LandingScenario` type and exact string-money formatting helper. Contains only the specimen/version/provenance above, signed paise strings and null unknowns. Uses existing `groupIndian`; no rules engine or runtime financial recomputation. |
| `frontend/app/src/views/landing/StoryScreens.tsx` | Pure `StatementScreen`, `CheckedTransactionsScreen`, `MonthlyReportScreen`, `BudgetGoalScreen`, each accepting `{ scenario: LandingScenario }`. Reuse UI primitives and the actual screen vocabulary; do not import authenticated route components with fetch/save effects. Default semantic rendering; decorative mode, if exposed, is explicitly inert and aria-hidden. |
| `frontend/app/src/views/landing/LandingStory.tsx` | `LandingStory({ scenario })`: two middle chapters, complete semantic content, optional inert sticky visual duplicate and optional named navigation buttons. Own the one animation boundary and the source-disclosure presentation. |
| `frontend/app/src/views/landing/useStoryProgress.ts` | `useStoryProgress(containerRef, stageRef)` returns `{ enhanced, phase, transitionProgress }`; phase is `transactions | transition | report`. Handles fit, media queries, resize/font readiness, current scroll position and cleanup. All returned numbers describe layout only. Failure returns `enhanced: false`. |

No asset file, new font, animation dependency, shader, stock image or generated raster is required. Source specimens and product views are live HTML. No copy of the reference/skill runtime is needed for this scoped proposal; the existing React/UI system stays authoritative.

### Existing components and utilities reused without edits

| Path | Reuse |
| --- | --- |
| `frontend/app/src/ui/Card.tsx` | `Card` (frame, use `as="h3"` under chapter h2), `Ledger`, `StatBlock`; one frame recipe, ruled inner regions, no nested cards |
| `frontend/app/src/ui/Button.tsx` | `Button` for explicit in-page reading action; `LinkButton` for `#/signup`; existing variants and focus styling |
| `frontend/app/src/ui/Table.tsx` | `Table` for desktop source/review with captions and numeric alignment; it need not be forced into phone row groups |
| `frontend/app/src/ui/Status.tsx` | Existing status/notice primitives for fictional preview, matched balance and unknown scope; status always has words |
| `frontend/app/src/ui/Icons.tsx` | Existing `Icon`/BrandMark system only where already appropriate; no drawn bank/file-brand lookalike |
| `frontend/app/src/format.ts` | `groupIndian`, `formatDate` for display; money conversion functions that go through floating rupees are not used by the new fixture |
| `frontend/app/src/styles/{tokens,fonts,base,shell}.css` | Existing color/type/spacing/radius/focus vocabulary and theme behavior; no new system |
| `frontend/app/src/Shell.tsx`, `frontend/app/src/routes.tsx` | Existing public shell, theme control and hash routes; remain owned by their maintainers |

**Real-screen reuse is conceptual/presentational, not route mounting:** Statements/Imports, Monthly and Planning/RecordForm are the screen references. Their current data-fetching components are not safely embeddable public previews. This plan requires no extraction or edit to those owners' files. Future extraction must be agreed separately.

### Owner requests and sequencing

1. Frontend landing owner receives this document and ownership of the six exact implementation paths above; this document grants no present edit permission to another worker's files.
2. Sol/financial owner confirms the existing `fin-scenario.v1` + documented two-row statement specimen remain the source contract. No policy change, extra percentage, new balance or migration is requested. If either source contract changes, update the specimen before updating visuals.
3. Shell owner handles accessible mobile login in `frontend/app/src/Shell.tsx` / `styles/shell.css`; landing owner must not patch those files incidentally.
4. Demo owner handles `frontend/app/src/views/Demo.tsx` separately: its existing sample must meet `docs/scenario-contract.md` before a `See a sample` CTA routes there. This plan's primary action reads the on-page specimen, so no outdated demo is required to complete the narrative.
5. Statements/Monthly owner implements and browser-verifies the real journey using `docs/statements-reports-contract.md`. Do not infer release from this marketing preview. Public copy stays synthetic-only until gate evidence exists.
6. Planning/profile owners resolve optional values and any real report-to-budget/goal integration. The landing draft writes nothing and cannot stand in for that work.

## 9. Verification contract for the implementation wave

No application behavior changes in this document-only task, so **no behavior tests were added or run** and no red/green result is claimed. The implementation/test owners should write failing cases first; proposed exact names below are **not yet created or run**. Suggested new file: `tests/web/test_ui_landing_story.py`, subject to Sol assigning its ownership.

| Proposed test name | Behavior to prove |
| --- | --- |
| `test_landing_story_preserves_source_report_and_profile_bases` | Same two source amounts/rows feed the report, deficit is ₹10,000, savings basis stays separate from closing balance, no investment instruction/allocation/projection |
| `test_landing_story_marks_synthetic_preview_and_unknown_drafts` | Every specimen screen labeled fictional/preview; no unsupported bank/PDF/real-data claims; budget limit/date/account remain unknown and nothing is saved |
| `test_landing_story_scroll_is_reversible_and_has_no_writes` | Forward, reverse, fast scroll and restored position yield the defined views without network writes/history changes or mathematical interpolation |
| `test_landing_story_reduced_motion_shows_all_chapters` | Emulated reduced motion and a runtime change remove sticky/transition layers; full contents remain readable in order |
| `test_landing_story_static_fallback_survives_observer_failure` | Failed/unavailable enhancement APIs leave all four chapters visible, including source/coverage qualifiers |
| `test_landing_story_phone_layout_and_keyboard_read_action` | 320/360/390 no document overflow, intact signed amounts, 44px targets; explicit read action focuses the intended heading, scroll alone never steals focus |
| `test_landing_story_short_viewport_and_zoom_disable_pin` | Short desktop/large text/resize selects static layout with no clipped report, focus or Plan overlap |

Exact string formatting can be checked by the owner's existing test mechanism without duplicating financial-engine tests: negative integer paise, paise fractions, null, explicit zero and ₹1,18,24,657.00. These are display-contract cases, not an invitation to reimplement affordability.

Manual browser acceptance after the designated builder's build: light/dark at 1440×900, 1024×768, 820×1180, 768×1024, 390×844, 360 and 320; reduced motion; keyboard; source disclosure; reverse/fast scroll; resize while pinned; 200% zoom; current-route Back/Forward. Inspect all chapter boundaries, not just the hero. Check that the source-to-report relationship remains readable with motion disabled and that no hidden duplicate is read by assistive technology. No WCAG/performance/usability pass is asserted by this plan.

Only the orchestrator runs the full `pytest tests/web` suite and integration `npm run build`. Skill visual/performance gate execution belongs to the authorized implementation/verification owner and must respect workspace ownership. No kit artifacts or waiver files were created here.

## 10. W2A completion evidence and remaining limits

| Issue | Status in this document-only scope | Evidence / remaining delivery |
| --- | --- | --- |
| 18 | **Implemented (design contract); frontend pending** | Sections 3–4 define one exact synthetic narrative, each visual, its real screen and provenance. Section 8 fixes the component/file handoff. Source and served bundle still show the earlier landing. |
| 19 | **Implemented (design contract); visual verification partial** | Sections 5–7 define pin eligibility, deterministic/reversible states, reduced motion, static fallbacks, phone and keyboard behavior. Reference composition was readable online; live transitions and future implementation were not browser-verified. |

Commands/actions actually run by this worker:

- Read-only `rg --files`, `rg -n`, PowerShell `Get-Content`/`Select-String`/`Test-Path` over the listed guidance, specs, contracts, current views/styles/components and historical review. Initial inventory exited 1 because `design/v2/shots` was missing; corrected inventory of `design/v2/shots-ledger` exited 0. No local code behavior was inferred from that exit 1.
- `git status --short` (read-only): exit 0, many pre-existing/concurrent modified and untracked files, plus git warnings about an inaccessible global ignore file. None were reverted or reformatted.
- `Invoke-WebRequest -UseBasicParsing` on local `/app/` and its two referenced scripts: exit 0; HTTP 200; the main asset still contained the legacy headline/calculator strings listed in section 1. No authenticated/private API or provider was contacted.
- Web reader opened `https://www.tasteskill.dev/` successfully. Read-only Computer Use inventory and Chrome selection produced the availability/approval limits recorded in section 1; the computer-use attempt was closed with a completion summary. No browser setting, account or form was changed.
- `view_image` displayed the three existing landing screenshots named in section 1. No screenshot or other output file was created.
- A Python stdin document check using the repository `.venv/Scripts/python.exe` passed: all ten required sections, four narrative chapters, motion/preview/scenario markers, four proposed new-file contracts, existing referenced files, final newline, trailing whitespace and balanced code fences. Independent integer-paise checks passed for the statement balance, shortfall, reserve target/gap and zero affordable funding. These are document/example sanity checks, not application behavior tests.
- `git diff --check -- docs/landing-design.md` exited 0; because the document is untracked this is not its whitespace proof (the Python check above is). `git status --short -- docs/landing-design.md` showed only `?? docs/landing-design.md` within this file selection; global ignore warnings remained.

Only `docs/landing-design.md` is written by W2A. Application tests, failing/passing behavior tests, build, live scroll review, skill checker/gate and performance/accessibility certification: **not run**. The final response records the document checks actually performed after writing. No policy, authorization, migration, backend or shared architecture change is made. No commit, push, merge, stash, reset, deletion, public deployment, live provider, billing, trade or filing action occurs.

**Next-wave contract:** `docs/landing-design.md` owns the proposed narrative/layout/state/component plan; `docs/scenario-contract.md` owns the canonical financial example and unknown/projection/allocation boundaries; `docs/statements-reports-contract.md` owns source/report data and runtime gate semantics; `specs/decision-register.md` and `specs/release-gates.md` retain launch/policy authority. The only escalations to Sol are ownership/coordination of the implementation, shell mobile login, demo sample alignment and the outstanding real-workflow/release evidence, not a request to relax financial policy.
