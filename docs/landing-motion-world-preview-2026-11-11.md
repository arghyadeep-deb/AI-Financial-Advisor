# MotionSites visual worlds: historical owner-selection preview

**Superseded:** Halo was selected on 12 November 2026. See
`landing-halo-approved.md`. All landing URLs now show Halo; the alternatives below
describe the earlier exploration.

This is the current landing preview. It supersedes the visual direction in
`landing-reference-preview-2026-11-11.md`. The owner explicitly rejected preserving
the previous cream/rust identity and asked to try the supplied designs, palettes,
videos, scenes and motion more directly. All non-landing pages remain outside scope
until the owner approves a direction.

## Three working variants

| URL query | Visual world | Implemented media and motion |
|---|---|---|
| `?look=halo#/` (default) | Pale silver/lilac, black type and pill actions, substantial rounded video stage | The supplied USD Halo coin video; line entrance; interactive perspective card stage with reference videos |
| `?look=drift#/` | Peach/brown in light mode, forest in dark mode, large serif/italic centred composition | The actual supplied Drift portrait video (not a landscape); Instrument Serif italic; warm cinematic overlay |
| `?look=koi#/` | Pale periwinkle in light mode, midnight violet in dark mode, pond scene and crystalline object | Supplied Nectarline pond video, real GLB koi, Three.js swim deformation and scroll poses, WebGL pointer ripple/chromatic lens, night-pond footer |

Each uses Advisor's actual fictional financial scenario rather than the reference
company's product promises. Hero media is decorative reference material: there is
no assertion that the portrait represents the team or a customer, that Advisor
issues cards or coins, or that it offers a stablecoin product.

## Reference inspection

MotionSites was opened through Windows Computer Use in the user's Chrome window.
The USD Halo detail preview was visually inspected at
`https://motionsites.ai/?prompt=halo-usd-landing`; the Crystal Koi detail at
`https://motionsites.ai/?prompt=crystal-koi` showed the matching Nectarline scene.
The gallery search located the exact Intelligent Performance card. The Nexora
Automation preview was also visible below the Crystal Koi detail. The Drift
search returned broader content matches, not a confirmed exact gallery match;
its supplied prompt and video are the source for that variant.

The supplied Atlas Lab layout remains the feature chapter: theme-adapted panels,
wide mirrored rows and paired middle cards, with drawn financial SVGs. The
Intelligent Performance media supplies the pink/lilac/coral card treatments.
The cylinder-card prompt supplies the spatial movement and thickness treatment.
The content is monthly spending, reserves, debt and buffer figures, not fake
payment credentials or unvalidated credit-card recommendations.

## Behaviour and scope

Theme correction after owner feedback: feature panels now follow light/dark mode.
The hero videos and ripple lens share theme-aware media grading. Halo darkens its
purple scene and uses light text; Koi has distinct day/night hero and footer
treatments. Switching themes preserves the sample calculator values. Verified by
10 motion/theme browser tests and desktop/phone captures of all three variants.

- Explicit Pause/Play motion control stops video and koi movement. Reduced motion
  uses still posters, disables the motion control and leaves every action usable.
- Hero videos pause offscreen and while the document is hidden. Carousel video
  loads/plays only for the selected card; the other cards use WebP posters.
- The carousel supports dragging, touch scrolling, arrow buttons and keyboard
  arrows. Only the selected card is exposed to assistive technology.
- Pointer hover effects are restricted to mouse input. No cursor lens or tilt on touch.
- Koi Three.js code is a lazy chunk, loaded only for that variant. Its canvas is
  capped at 1.25 device pixel ratio. Rendering stops when later opaque sections
  cover it, when motion is paused, and when the document is hidden.
- The ripple canvas falls back to ordinary video when WebGL is unavailable. The
  koi failure path leaves the pond/video and all content intact.
- Source entries, manual tab selection, paise-exact savings calculator, sample
  explanations, pilot notice, signup navigation and existing restrictions remain.
- The first phone screen now prioritises the cinematic scene and primary action;
  the complete ledger follows in a dedicated proof section. Tests reflect this
  intentional composition change rather than demanding the former hero layout.

## Assets and files

The owner-provided reference media and fonts are local review assets in
`frontend/app/public/motion-media/`. `provenance.json` records source URLs, sizes,
and how WebP still fallbacks were derived. No reference logos, partner marquees,
fictional customer claims or credit-card details were copied.

Main implementation: `MotionWorld.tsx`, `KoiScene.tsx`, `RippleLens.tsx` and
`motion-world.css`, integrated from `Landing.tsx`. Three.js and its type package
are pinned to the 0.170 series used by the reference. The authenticated UI's
global design tokens and backend code were not changed.

## Verification

- TypeScript/Vite production build passed.
- 17 browser tests passed: financial journeys, paise formatting, keyboard/menu,
  responsive layouts, feature links, all three reduced-motion concepts in both
  themes at 320px, media pause and pointer-driven card rotation.
- Separate live-browser captures/checks verified video readiness, actual WebGL koi
  model readiness, pause behaviour, card selection and no horizontal overflow for
  all three variants at 1440 and 390, in both themes.
- Visual evidence is named `motion-world-<look>-<width>-hero[-dark].png` and
  `motion-world-<look>-<width>-cards[-dark].png` in the local review folder.
- Independent visual review: **ship for owner preview and selection**, not a full
  performance/accessibility certification. Card-source clipping, carousel/fish
  stacking and the covered-canvas render loop were corrected after review.
- Taste remains the previously recorded **GATE: ERROR** (checker Chrome startup);
  it was not rerun or represented as a pass. Impeccable context was previously
  unavailable; existing project context and supplied prompts were read directly.
- These are media-heavy visual experiments: hero movies range from about 5 to
  12MB; the koi GLB is about 6.2MB. The default route does not load the koi bundle
  or model. Still fallbacks are compressed WebP. This is an owner-choice preview,
  not a claim of a completed production media/performance budget.

No production deployment, commit or push was performed. Await owner selection
before removing alternatives or extending a visual world to the rest of the app.
