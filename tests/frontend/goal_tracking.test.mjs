// Goal tracking (pilot preview) on Plan > Goals. Synthetic source-runtime probes: no bundle, browser or server.
// Run: node --test tests/frontend/goal_tracking.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const src = path.join(root, 'frontend/app/src');
const require = createRequire(path.join(root, 'frontend/app/package.json'));
const ts = require('typescript');
const React = require('react');
const { renderToStaticMarkup } = require('react-dom/server');
const h = React.createElement;

// Hooks that can be driven by hand: useState returns `hookState`, setters record, effects are collected.
let hookState = null, setCalls = [], effects = [], responses = {}, calls = [];
const hooks = { ...React,
  useState: (initial) => [hookState ?? initial, (v) => setCalls.push(v)],
  useEffect: (fn) => { effects.push(fn); },
};
const ui = new Proxy({}, { get: (_, name) => (p) => h('span', { 'data-ui': String(name) }, p.children) });
const common = { Section: (p) => h('section', { id: p.id }, h('h2', null, p.title), h('p', null, p.hint), p.children) };
const lib = { api: async (p) => { calls.push(p); return responses[p] ?? { ok: false, status: 500, data: null, error: 'x' }; } };

const cache = new Map();
function load(file) {
  if (cache.has(file)) return cache.get(file);
  const exports = {};
  cache.set(file, exports);
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 }, fileName: file }).outputText;
  const localRequire = (id) => {
    if (id === 'react') return hooks;
    if (id === 'react/jsx-runtime') return require(id);
    if (id.endsWith('/ui')) return ui;
    if (id.endsWith('/lib')) return lib;
    if (id.endsWith('/money/common')) return common;
    if (id.endsWith('/format')) return load(path.join(src, 'format.ts'));
    throw new Error(`Unmocked dependency: ${id} from ${file}`);
  };
  new Function('require', 'exports', code)(localRequire, exports);
  return exports;
}
const mod = load(path.join(src, 'views/planning/GoalTracking.tsx'));

const RS = 100;
const base = { priority: 1, saved_paise: 0, target_paise: null, remaining_paise: null, months_left: null, required_monthly_paise: null,
  room_for_goal_paise: null, more_needed_monthly_paise: null, reason: null, maths: [] };
const goals = [
  { ...base, id: 'car', label: 'Car', target_date: '2028-12-13', status: 'on_track', status_label: 'On track', required_monthly_paise: 20_000 * RS,
    target_paise: 600_000 * RS, remaining_paise: 480_000 * RS, months_left: 24, note: 'CAR_NOTE', maths: ['₹4,80,000 ÷ 24 = ₹20,000 a month (rounded up to whole rupees).'] },
  { ...base, id: 'house', label: 'House', priority: 2, target_date: '2028-12-13', status: 'needs_more', status_label: 'Needs more each month',
    required_monthly_paise: 2_72_000 * RS, more_needed_monthly_paise: 2_67_000 * RS, note: 'HOUSE_NOTE' },
  { ...base, id: 'phone', label: 'Phone', target_date: '2027-06-13', status: 'on_track', status_label: 'On track', reason: 'target_set_aside', required_monthly_paise: 0, note: 'PHONE_NOTE' },
  { ...base, id: 'trip', label: 'Trip', target_date: '2026-11-01', status: 'date_passed', status_label: 'Target date passed', remaining_paise: 40_000 * RS, note: 'TRIP_NOTE' },
  { ...base, id: 'bike', label: 'Bike', target_date: null, status: 'missing_details', status_label: 'Missing details', target_paise: 100_000 * RS, note: 'BIKE_NOTE' },
];
const tracking = { state: 'data', as_of: '2026-12-13', monthly_room_paise: 25_000 * RS, combined_required_monthly_paise: 2_92_000 * RS,
  combined_gap_monthly_paise: 2_67_000 * RS, goals, notes: ['No investment growth is assumed (0% return). This is an educational estimate, not a promise.'],
  summary: '5 goals: 2 on track, 1 needs ₹2,67,000 more a month in total, 1 past the target date, 1 with missing details.' };

test('test_view_shows_every_state_in_its_own_words_with_indian_rupees', () => {
  const html = renderToStaticMarkup(h(mod.GoalTrackingView, { data: tracking }));
  for (const word of ['On track', 'Needs more each month', 'Target date passed', 'Missing details']) assert.ok(html.includes(word), word);
  assert.ok(html.includes('₹2,72,000 a month needed'));
  assert.ok(html.includes('Gap ₹2,67,000 a month'));
  assert.ok(html.includes('₹0 a month needed') && html.includes('Target amount already set aside'));
  assert.ok(html.includes('₹40,000 still to set aside'));
  assert.ok(html.includes('Estimated amount left each month') && html.includes('₹25,000'));
  assert.ok(html.includes('All goals together need each month') && html.includes('₹2,92,000'));
  assert.ok(html.includes('Combined gap each month'));
  assert.ok(html.includes('₹4,80,000 ÷ 24 = ₹20,000 a month'));
  assert.ok(html.includes('not a promise'));
  assert.doesNotMatch(html, /\.\d\d\b|you will|guarantee/i);   // no paise, no promises
});

test('test_view_without_goals_asks_for_one', () => {
  const html = renderToStaticMarkup(h(mod.GoalTrackingView, { data: { ...tracking, state: 'empty', goals: [], notes: [], summary: null } }));
  assert.match(html, /Add a goal with a target amount and a date/);
});

test('test_unchecked_safe_to_invest_says_so', () => {
  const html = renderToStaticMarkup(h(mod.GoalTrackingView, { data: { ...tracking, monthly_room_paise: null, combined_gap_monthly_paise: null,
    goals: [{ ...goals[0], status: 'missing_details', status_label: 'Missing details', reason: 'monthly_room_unknown' }] } }));
  assert.ok(html.includes('Not checked yet') && html.includes('Safe-to-invest amount not checked yet'));
});

async function runLoader(serverResponses) {
  responses = serverResponses; calls = []; setCalls = []; effects = []; hookState = null;
  const out = mod.GoalTracking({ refreshKey: 'car:1' });
  for (const fn of effects) fn();
  await new Promise((r) => setTimeout(r, 0));
  return out;
}

test('test_section_hidden_while_loading', async () => {
  assert.equal(await runLoader({}), null);
});

test('test_section_hidden_when_server_says_disabled', async () => {
  await runLoader({ '/capabilities/goal-tracking': { ok: true, status: 200, data: { state: 'disabled', notice: 'Goal tracking is not available in this build.' } } });
  assert.deepEqual(calls, ['/capabilities/goal-tracking']);
  assert.deepEqual(setCalls, [null]);
});

test('test_section_hidden_when_tracking_404s', async () => {
  await runLoader({ '/capabilities/goal-tracking': { ok: true, status: 200, data: { state: 'data' } },
    '/goal-tracking': { ok: false, status: 404, data: null, error: 'Resource not found.' } });
  assert.deepEqual(setCalls, [null]);
});

test('test_section_shown_when_available', async () => {
  await runLoader({ '/capabilities/goal-tracking': { ok: true, status: 200, data: { state: 'data' } },
    '/goal-tracking': { ok: true, status: 200, data: tracking } });
  assert.deepEqual(calls, ['/capabilities/goal-tracking', '/goal-tracking']);
  assert.equal(setCalls[0], tracking);
  hookState = tracking;
  assert.ok(renderToStaticMarkup(mod.GoalTracking({ refreshKey: 'car:1' })).includes('Goal tracking (preview)'));
});
