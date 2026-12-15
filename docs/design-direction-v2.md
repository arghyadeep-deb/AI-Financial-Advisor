# Advisor V2: committed design direction

Status: adopted for the V2 frontend (brief sections 2 and 3). Applies to landing and the signed-in app.

## Product
Indian personal-finance software that helps a person understand a month and make one practical next decision.

## Character
Calm, exact, approachable. Plain words for money. Numbers first, explanations next.

## World
A statement becoming a checked personal ledger. Two expressive moments only:
1. Transactions becoming a monthly summary (landing story; monthly report).
2. A decision card with traceable assumptions (dashboard "Safe to invest", plan).

## Signature
Every derived figure carries a small source action ("Source" or "How calculated") beside it.

## Colour (60 / 30 / 10)
- 60 %: base surface. Cream `--page` in light, warm charcoal `--page` in dark.
- 30 %: secondary surfaces and text: cards, borders, `--ink-2`, warm tint `--accent-soft`, deep bands `--deep` / `--on-deep` (dark in both themes).
- 10 %: accent `--accent` (rust) only on primary actions and one active highlight per screen.
- Status colours are semantic and separate from the accent: `--pos`, `--warn`, `--neg`. Never convey meaning by colour alone.
- Dark theme keeps the same roles with its own values (`:root[data-theme="dark"]`); nothing is hard-coded per screen.

## Type
- Serif (Newsreader) for landing headlines and a few section titles.
- Readable sans (Geist) for controls, body, tables and figures.
- Figures use tabular numerals. Indian grouping everywhere: Rs 1,20,000 (not 1,20,000 with Western grouping).

## Components
Shared tokens in `frontend/app/src/styles/tokens.css`. Shared components in `frontend/app/src/ui/`. App screens use compact, task-based layouts; marketing sections are for the landing only.

## Theme
Light / Dark / System. New users default to System. An explicit choice is remembered. The theme is applied before first paint (`theme-init.js`).

## Non-negotiables
- Unknown is not zero. Blank inputs stay blank and say so.
- Advice matches the numbers. Zero eligible contribution removes every investment instruction and says why.
- Sample and demo data are labelled. No invented testimonials, logos, returns or claims.
- Restricted capabilities stay restricted. Unavailable features say so plainly.
