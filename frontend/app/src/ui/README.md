# Shared UI catalogue

Import components from `../ui`, charts from `../charts`, text formatting from `../format`. Class prefixes: `ui-` (components), `ch-` (charts).
All colours, spacing, radii and motion come from `src/styles/tokens.css`. Light and dark are automatic.

## Rules for screen files
- **No `style={{...}}` props.** `tests/web` asserts there is no `[style]` attribute in the DOM. Put values in classes, SVG attributes (`width="73%"`) or the components below.
- One `PageHeader` per screen (it renders the only `<h1>`). Cards use `<h2>`; inside a section that has an h2 use `as="h3"`. Never skip a level.
- Money: `formatINR(rupees)`, `formatPaise(paise)`, `formatINR(v,{compact:true})` for chart labels, `formatPercent`, `formatDate`, `indianizeText(modelText)`. Never `toLocaleString`.
- Do not nest a Card in a Card. Inside use `Ledger`, `Table`, rules.
- Views render inside `<main><div class="ui-page">`. No outer wrapper or padding needed.
- Wide tables: `Table` scrolls inside its own box. In a Card use `<Card flush><Table bare .../></Card>`.
- Toast: `toast("Profile saved.")` from anywhere.

## ui
| Component | Props |
|---|---|
| `Button` | `variant` primary/secondary(default)/ghost/danger, `size` md/sm, `block`, `loading`, `loadingLabel`, `icon`, plus button props. One primary per view. |
| `LinkButton` | same look as Button for an `<a href>` |
| `IconButton` / `IconLink` | `label` (required, the aria-label), `pressed`; children = `<Icon/>` |
| `Icon` | `name` (home calendar doc plan bars health pie trend card chat people shield bell more user gear moon sun menu close logout check info warning problem done arrow chevron upload plus), `size` |
| `BrandMark`, `Spinner` | `size` |
| `Field` | `label`, `hint`, `error`, `optional`, `required`, `id` (control id, set it when a test needs one). Wraps one control. |
| `TextInput`, `Textarea`, `Select` | normal input props; wired to the surrounding Field (id, aria-describedby, aria-invalid). `Select` takes `options=[{value,label}]` or children. |
| `MoneyInput` | `value: number\|null`, `onChange(n\|null)`, `decimals`, `allowNegative`, `max`. Shows ₹ and live Indian grouping. Blank stays `null`. |
| `Checkbox` | `label`, `hint`, input props |
| `Card` | `title`, `as` h2/h3, `action`, `flush`, `footer`, `id` |
| `StatBlock` | `label`, `value`, `note`, `size` hero/lg/md, `strong`, `status` |
| `Ledger` | `rows=[{label,value,op:"−"\|"+"\|"=",kind:"row"\|"sub"\|"total"}]`, `caption` (screen reader) |
| `StatusDot` | `status` ok/close/warn/bad/neutral; default words On track, Close, Check this, Needs work, Not provided; children override |
| `StatusLine` | `status`, `title`, children. The quiet "Partly automatic." line: `<StatusLine title="Partly automatic.">Fixed rules only.</StatusLine>` |
| `Banner` | `kind` info/warn/bad/ok, `lead`, `action`, children. `bad` is `role="alert"`. |
| `EmptyState` | `title`, `as`, children, `actions`, `illustration` ledger/calendar/apartment, `framed` |
| `Table` | `caption`, `captionHidden`, `columns=[{key,header,align,rowHeader,render}]`, `rows`, `getKey`, `total={key:node}`, `minWidth`, `bare` |
| `Skeleton`, `SkeletonRows` | `w` (percent), `h` text/title/figure, `pulse` |
| `LoadingSteps`, `useStepProgress(running)` | `current` index, `steps`, `title`, `note`. Default four analysis steps. |
| `PageHeader` | `title`, `subtitle`, `action` (one), `status` (a StatusLine) |
| `toast(msg)` / `ToastHost` | host is mounted in App |

## charts
| Component | Props |
|---|---|
| `ProjectionChart` | `plan=[{year,value}]`, `current`, `start`, `planLabel`, `currentLabel`, `caption`, `ariaLabel`. Values in rupees; axis in L/Cr. |
| `StackedBar` | `items=[{label,value,tone,percent?}]`, `ariaLabel`, `formatAmount`. 100% bar plus legend list. |
| `QuotaMeter` | `value`, `total`, `format`, `summary`, `left`, `right` |
| `ScoreScale` | `score\|null`, `grade`. Bands D<50, C 50–64, B 65–74, B+ 75–84, A 85+. `gradeFor(score)` helper. |
| `TargetBar` | `value`, `target`, `max`, `status`, `tone` status/neutral, `targetLabel`, `ariaLabel` |
| `TargetRow` | TargetBar props plus `name`, `valueText`, `word`. One line of a breakdown. |

## format.ts
`formatINR`, `formatPaise`, `compactInr`, `formatPercent`, `formatNumber`, `formatDate`, `groupIndian`, `parseINR`, `indianizeText`, `MINUS`.

## Shell and routes
`routes.tsx` holds every screen (`views/<Name>.tsx`), its title, nav group, "Soon" feature key and phone tab. `shell/useShellStatus` derives the sidebar "Soon" labels and the AI status line. Views still on the old bridge are marked `// STUB`.
