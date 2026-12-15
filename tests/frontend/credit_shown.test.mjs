// Plain words for the one credit score the Credit page shows. Synthetic data, no browser.
// Run: node --test tests/frontend/credit_shown.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(root, 'frontend/app/package.json'));
const ts = require('typescript');
const source = readFileSync(path.join(root, 'frontend/app/src/views/money/creditShown.ts'), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
const mod = { exports: {} };
new Function('module', 'exports', js)(mod, mod.exports);
const { sourceLine, healthLine, mismatchLine, statusWord, HEALTH_POINT_BANDS, CREDIT_BANDS, bandFor, bandLine, freshnessLine, healthRowText, profileCreditSpend } = mod.exports;
const page = readFileSync(path.join(root, 'frontend/app/src/views/Credit.tsx'), 'utf8');
const fmt = (iso) => 'D(' + iso + ')';
const base = { score: null, source: null, as_of: null, entered_on: null, bureau_label: null, status: 'unknown', counts_for_health: false,
  health_points: null, health_points_max: 10, profile_score: null, scale_min: null, scale_max: null, mismatch: false, other_entry: null };

test('(a) no score: nothing invented, health leaves the part out', () => {
  assert.equal(sourceLine(base, fmt), '');
  assert.equal(statusWord(base), 'Unknown');
  assert.match(healthLine(base), /leaves out the credit part \(10 points\)/);
  assert.equal(mismatchLine(base, fmt), '');
});

test('(b) profile only: says so, with no date', () => {
  const s = { ...base, score: 742, source: 'profile', status: 'undated', counts_for_health: true, health_points: 6, profile_score: 742 };
  assert.equal(sourceLine(s, fmt), 'From your profile. No date is recorded for this score.');
  assert.equal(statusWord(s), 'No date yet');
  assert.equal(healthLine(s), "Advisor's health score uses this score: 742 earns 6 of 10 credit points.");
});

test('(c) manual only: typed date and score date, not counted in health', () => {
  const s = { ...base, score: 781, source: 'manual', status: 'current', as_of: '2026-12-01', entered_on: '2026-12-02', bureau_label: 'Synthetic app', scale_min: 300, scale_max: 900 };
  assert.equal(sourceLine(s, fmt), 'You typed this on D(2026-12-02). Score date: D(2026-12-01), from Synthetic app.');
  assert.equal(statusWord(s), 'Current');
  assert.match(healthLine(s), /^Your profile does not have this score/);
  const other = { ...s, score: 72, scale_min: 0, scale_max: 100, bureau_label: null };
  assert.match(sourceLine(other, fmt), /On a 0 to 100 scale\.$/);
  assert.equal(statusWord({ ...s, status: 'stale' }), 'Out of date');
});

test('(d) both and different: one score, the other named as a mismatch', () => {
  const s = { ...base, score: 742, source: 'profile', status: 'undated', counts_for_health: true, health_points: 6, profile_score: 742,
    mismatch: true, other_entry: { score: 805, as_of: '2026-11-20', bureau_label: null } };
  assert.equal(mismatchLine(s, fmt), "Your profile says 742, but your latest entry here (dated D(2026-11-20)) says 805. Advisor's health score uses the profile one. Update whichever is out of date.");
  const unknown = { ...s, other_entry: { score: null, as_of: '2026-11-20', bureau_label: null } };
  assert.match(mismatchLine(unknown, fmt), /says you don't know your score\./);
});

test('health bands match the engine rule', () => {
  assert.deepEqual(HEALTH_POINT_BANDS.map(([, p]) => p), [10, 8, 6, 4, 2]);
  assert.equal(HEALTH_POINT_BANDS[0][0], '800 or more');
});

test('page copy: plain education, no "800 ideal", no live-bureau wording', () => {
  for (const phrase of ['300 to 900', '750 or more is generally seen as good in India', 'general education',
    'on time', 'under about 30%', 'card utilisation', 'How long you have had credit', 'mix of credit', 'Recent enquiries',
    'What usually helps', 'How often to update it', 'Update it here every 3 months', 'only uses the number you type',
    'does not check it with a bureau', 'The bands Advisor uses', 'A credit score is a number a credit bureau works out',
    '10 of the 100 health-score points', '800+ is where Advisor gives full points', 'not a goal to chase', 'once a year',
    'does not pull your score automatically', 'does not connect to any credit bureau', 'No score entered yet', 'Add your score']) assert.ok(page.includes(phrase), phrase);
  assert.doesNotMatch(page, /\b(ideal|target|optimal)\b[^.]{0,40}\b800\b|\b800\+?[^.]{0,25}\b(ideal|target|optimal)\b/i);
  assert.doesNotMatch(page, /\bguarantee/i);
  assert.doesNotMatch(page, /not available yet\./);
  assert.doesNotMatch(page, /https?:\/\/[^"]*(cibil|experian|equifax|crif)/i);
});

// ── bands: edges, outside the range, and wording ───────────────────────────
const EDGES = [[300, 'Very low'], [549, 'Very low'], [550, 'Low'], [649, 'Low'], [650, 'Fair'], [749, 'Fair'], [750, 'Good'], [900, 'Good']];
for (const [score, label] of EDGES) test(`band at ${score} is ${label}`, () => {
  assert.equal(bandFor(score).label, label);
  const s = { ...base, score, source: 'profile', status: 'undated', band: null, scale_min: 300, scale_max: 900 };
  const line = bandLine(s);
  assert.ok(line.startsWith(`Band: ${label} (`), line);
  // Good says nothing about "should"; lower bands add the plain 750 line, never a promise
  assert.equal(line.includes('750 or more is generally seen as good in India.'), label !== 'Good');
  assert.equal(healthRowText(score).value, `${score}, ${label} band`);
  assert.equal(healthRowText(score).target, 750);
  assert.doesNotMatch(healthRowText(score).benchmark, /800/);
});

test('no band outside 300 to 900 or for another scale', () => {
  for (const v of [null, undefined, 0, 299, 901, 742.5, '742']) assert.equal(bandFor(v), null, String(v));
  assert.equal(healthRowText(null), null);
  const other = { ...base, score: 72, source: 'manual', status: 'current', scale_min: 0, scale_max: 100, band: null };
  assert.match(bandLine(other), /another scale/);
  assert.equal(bandLine(base), '');
});

test('band table covers 300 to 900 without gaps', () => {
  assert.equal(CREDIT_BANDS[0].min, 300); assert.equal(CREDIT_BANDS.at(-1).max, 900);
  for (let i = 1; i < CREDIT_BANDS.length; i++) assert.equal(CREDIT_BANDS[i].min, CREDIT_BANDS[i - 1].max + 1);
});

test('stale score: dated, more than 90 days, add a newer one; current: update every 3 months', () => {
  const stale = { ...base, score: 760, source: 'manual', status: 'stale', as_of: '2026-01-05', stale_after_days: 90 };
  assert.equal(freshnessLine(stale, fmt), 'This score is dated D(2026-01-05), more than 90 days ago, so it may have changed. Add a newer one when you next check your report.');
  assert.equal(statusWord(stale), 'Out of date');
  const current = { ...stale, status: 'current' };
  assert.match(freshnessLine(current, fmt), /Update it here every 3 months/);
  assert.match(freshnessLine({ ...stale, source: 'profile', status: 'undated', as_of: null }, fmt), /more than 90 days old/);
  assert.equal(freshnessLine(base, fmt), '');
});

// ── the rendered page: exactly one state at a time ─────────────────────────
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const h = React.createElement;
const src = path.join(root, 'frontend/app/src');
const cache = new Map();
let hookNames = [], hookIndex = 0, hookValues = {};
const state = {};
const ui = new Proxy({}, { get: (_, name) => (p) => h('div', { 'data-ui': String(name) }, p.title, p.lead, p.children, p.action) });
const hooks = { ...React, useEffect() {}, useCallback: (fn) => fn, useRef: (v) => ({ current: v }),
  useState(initial) {
    const name = hookNames[hookIndex++];
    return [Object.hasOwn(hookValues, name) ? hookValues[name] : typeof initial === 'function' ? initial() : initial, () => {}];
  } };
function load(file) {
  if (cache.has(file)) return cache.get(file);
  const exports = {}; cache.set(file, exports);
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 }, fileName: file }).outputText;
  const localRequire = (id) => {
    if (id === 'react') return hooks;
    if (id === 'react/jsx-runtime') return require(id);
    if (id.endsWith('.css')) return {};
    if (id.endsWith('/ui')) return ui;
    if (id.endsWith('/charts')) return new Proxy({}, { get: (_, name) => () => h('div', null, `CHART:${String(name)}`) });
    if (id.endsWith('/money/common')) return new Proxy({ todayISO: () => '2026-12-13', useIsMounted: () => ({ current: true }), toPaise: (v) => v }, { get: (t, n) => t[n] || ui[n] });
    if (id.includes('/legacy/')) return { state, api() {}, session: {}, loadProfile() {}, loadLast() {}, runAnalysis() {} };
    const b = path.resolve(path.dirname(file), id);
    for (const ext of ['.ts', '.tsx']) { try { readFileSync(b + ext); return load(b + ext); } catch (e) { if (e.code !== 'ENOENT') throw e; } }
    throw new Error(`Unmocked dependency: ${id} from ${file}`);
  };
  new Function('require', 'exports', code)(localRequire, exports);
  return exports;
}
function renderCredit(values, last = null) {
  const file = path.join(src, 'views/Credit.tsx');
  const sf = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  hookNames = [];
  const visit = (n) => { if (ts.isVariableDeclaration(n) && n.initializer && ts.isCallExpression(n.initializer) && n.initializer.expression.getText(sf) === 'useState') hookNames.push(n.name.elements[0].name.text); ts.forEachChild(n, visit); };
  visit(sf); hookIndex = 0;
  Object.assign(state, { last, profile: null });
  hookValues = { ready: true, p: { credit_score: null }, last, tab: 'score', ...values };
  return renderToStaticMarkup(h(load(file).Credit));
}
const manualOf = (shown, latest = { status: 'unknown', score: null, as_of: null, source: null }) => ({ latest, history: [], shown, provider: { status: 'disabled' } });
const textOf = (html) => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

test('page with no score: "No score entered yet" and a call to add one, never a score or band', () => {
  const html = textOf(renderCredit({ manual: manualOf(base) }));
  assert.match(html, /No score entered yet/);
  assert.match(html, /No credit score on record\. We never guess one\./);
  assert.match(html, /Add your score/);
  assert.doesNotMatch(html, /Your entry:|From your profile:|Band: |Out of date|Two different scores/);
});

test('page with a score: one score, its band and dates, and never the no-score state', () => {
  const shown = { ...base, score: 742, source: 'manual', status: 'current', as_of: '2026-12-01', entered_on: '2026-12-02', counts_for_health: true,
    health_points: 6, profile_score: 742, scale_min: 300, scale_max: 900, band: { key: 'fair', label: 'Fair', min: 650, max: 749, range: '650 to 749' } };
  const latest = { status: 'current', score: 742, as_of: '2026-12-01', note: 'User-reported and unverified.', cards: [], scale_min: 300, scale_max: 900 };
  const html = textOf(renderCredit({ manual: manualOf(shown, latest) }));
  assert.match(html, /Your entry: 742/);
  assert.match(html, /Band: Fair \(650 to 749\) on the usual 300 to 900 range\./);
  assert.match(html, /742 earns 6 of 10 credit points/);
  assert.doesNotMatch(html, /No score entered yet|No credit score on record/);
  assert.equal((html.match(/Band: /g) || []).length, 1);
});

test('page with a stale score says out of date and when', () => {
  const shown = { ...base, score: 760, source: 'manual', status: 'stale', as_of: '2026-01-05', entered_on: '2026-01-06', scale_min: 300, scale_max: 900,
    band: { key: 'good', label: 'Good', min: 750, max: 900, range: '750 to 900' } };
  const html = textOf(renderCredit({ manual: manualOf(shown, { status: 'stale', score: 760, as_of: '2026-01-05', note: 'User-reported and unverified. Older than 90 days; please update it.', cards: [] }) }));
  assert.match(html, /Out of date/);
  assert.match(html, /more than 90 days ago, so it may have changed/);
  assert.match(html, /Band: Good \(750 to 900\)/);
});

test('card tab: an old saved "unknown" result does not contradict the score now on the profile', () => {
  const saved = { found: true, snapshot: { available_contribution_paise: 100, shortfall_paise: 0 },
    results: { credit: { credit_score_status: 'unknown', recommendations: [] } } };
  const shown = { ...base, score: 742, source: 'profile', status: 'undated', counts_for_health: true, health_points: 6, profile_score: 742, scale_min: 300, scale_max: 900 };
  const withScore = textOf(renderCredit({ manual: manualOf(shown), tab: 'cards', p: { credit_score: 742 } }, saved));
  assert.doesNotMatch(withScore, /Your credit score is unknown/);
  assert.match(withScore, /worked out when no credit score was on your profile.*Your profile now has 742/);
  const without = textOf(renderCredit({ manual: manualOf(base), tab: 'cards', p: { credit_score: null } }, saved));
  assert.match(without, /Your credit score is unknown/);
  assert.doesNotMatch(without, /Your profile now has/);
});

test('Health and Dashboard credit row: same band, 750 line, never "target 800"', () => {
  const shared = load(path.join(src, 'views/analysisShared.tsx'));
  for (const [score, label, pts] of [[742, 'Fair', 6], [805, 'Good', 10], [640, 'Low', 2]]) {
    const row = shared.componentRows({ components: { credit_score: { score: pts, max: 10, value: String(score), benchmark: '800+ for full points (750+ is good)', status: score >= 750 ? 'good' : 'needs_work', band: label } } })[0];
    assert.equal(row.value, `${score}, ${label} band`);
    assert.equal(row.benchmark, '750+, the Good band');
    assert.equal(row.t, 750);
  }
  const unknown = shared.componentRows({ components: { credit_score: { score: null, max: 10, value: 'unknown', benchmark: '800+ for full points (750+ is good)', status: 'unknown', band: null } } })[0];
  assert.equal(unknown.unknown, true); assert.equal(unknown.benchmark, '750+, the Good band');
  const html = renderToStaticMarkup(h(shared.ScoreCard, { hl: { overall_score: 60, grade: 'B', components: { credit_score: { score: 6, max: 10, value: '742', benchmark: '800+ for full points (750+ is good)' } } } }));
  assert.doesNotMatch(html, /target is 800/i);
  assert.match(html, /Credit score is 742, Fair band today\. The target is 750\+, the Good band\./);
});

test('saving a score onto the profile keeps an unknown card spend unknown (local e2e run, 14 Dec 2026)', () => {
  assert.equal(profileCreditSpend({ monthly_credit_spend: null, monthly_credit_spend_paise: null }), null);
  assert.equal(profileCreditSpend({}), null);
  assert.equal(profileCreditSpend(null), null);
  assert.equal(profileCreditSpend({ monthly_credit_spend_paise: 0 }), '0.00');
  assert.equal(profileCreditSpend({ monthly_credit_spend_paise: 1250050, monthly_credit_spend: 12500.5 }), '12500.50');
  assert.equal(profileCreditSpend({ monthly_credit_spend: 15000 }), '15000.00');
  // The page's profile save uses it, not "unknown becomes 0".
  assert.match(page, /monthly_credit_spend: profileCreditSpend\(p\)/);
  assert.doesNotMatch(page, /p\.monthly_credit_spend \?\? 0/);
});
