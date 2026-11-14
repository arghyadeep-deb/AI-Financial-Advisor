# Codex design brief: landing page (split of the remaining design work)

Source of truth: `claude-frontend-brief.md` (section 4 and section 16) and `followup/review.md` (Priority 3, landing bullets).
Working tree: `.worktrees/ui2`. Serve with `frontend/app` build and `backend.main:app` on port 8800. Do not deploy, push, or commit.

## Scope: Codex owns only these files
- `frontend/app/src/views/Landing.tsx`
- `frontend/app/src/views/landing.css`
- `frontend/app/src/views/landing/LandingStory.tsx`
- `frontend/app/src/views/landing/StoryScreens.tsx`
- `frontend/app/src/views/landing/storyScenario.ts`
- `frontend/app/src/assets/landing/*` (images only if replacing the desk photo with product evidence)

Claude owns everything else (Dashboard, Chat, shell, theme, Settings, Reports, Reminders, Plan, Portfolio, Health, Credit, backend, tests outside the landing set). Do not edit those. If a landing change needs them, write the request in the handoff and stop.

## Tasks
1. **Headline and copy.** Current headline: "See where your month goes, and what you can plan." Keep it short and about the user's outcome. Reduce repeated pilot and mechanism copy above and below the preview to one trust/limits block. Keep every sample label ("fictional", "synthetic", "not verified").
2. **Richer reconciled scenario.** Replace the two-aggregate-bar product visual with a reconciled synthetic month: income, categorised spending (at least 4 categories), a debt payment, a transfer or refund distinction, and the source reference per figure. Use the same fixture everywhere on the page. Numbers must agree with the deficit rule: income 80,000, expenses 35,000, debt 5,000 gives 40,000 before reserves and 29,250 safe to invest (see `tests/finance/test_chat_fallback_question.py`). Do not invent returns or savings.
3. **Upload and report labels.** Upload is not live. Every upload or report step must read as a sample or preview, consistently, in both the hero and the story. The primary action opens the sample month.
4. **Story.** Keep four steps. Each step pairs with its own screen in DOM order on phones and reduced motion. Desktop keeps one pinned screen, with a visually hidden paired copy for assistive technology. Do not add focusable content inside `aria-hidden` or `inert` subtrees.
5. **Desk photo.** Replace the generic desk image with product evidence (a rendered month screen), or reduce it to a compact editorial bridge with its existing credit. No new stock photos, no glows, no decorative effects.
6. **Mobile hero.** Reduce top spacing. Put the first product view inside the first phone screen (390 x 844). Keep the accessible sample labels.
7. **Trust and next action.** One trust/limits block. End with one clear action and a footer.

## Constraints
- Keep the cream/rust light theme and the deliberate dark theme. Check both.
- No new dependencies. No external fonts or scripts (CSP).
- No focusable element inside `aria-hidden`. Keep the reduced-motion static reading order.
- Money uses the same formatting helpers as the app (`format.ts`); Indian grouping (1,20,000).
- Do not add tests that only mirror styling. Tests should check content, order, labels and absence of restricted claims.

## Acceptance (run and report each)
- `cd frontend/app && npx tsc --noEmit && npm run build`
- `pytest tests/web/test_landing_journey.py tests/web/test_ui_phone_landing.py tests/web/test_ui_widths.py tests/web/test_ui_issue20_devices.py tests/web/test_ui_accessibility.py -q`
  Update the expected landing copy in these tests only where your copy changes; say which lines changed and why.
- Chrome check of the served build: light and dark desktop (1440), phone (390), and reduced motion. Screenshot before and after. Inspect each screenshot after transitions settle.

## Handoff
Write `docs/codex-design-handoff.md`: files changed, copy changed (old and new), test results, screenshots, and anything blocked. Claude will review it before merging.
