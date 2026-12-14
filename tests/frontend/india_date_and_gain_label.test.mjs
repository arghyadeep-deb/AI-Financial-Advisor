// Local end-to-end run, 14 Dec 2026: date fields and the Portfolio gain label.
// Run: node --test tests/frontend/india_date_and_gain_label.test.mjs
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

function load(file) {
  const exports = {};
  const code = ts.transpileModule(readFileSync(file, 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022 }, fileName: file }).outputText;
  const localRequire = (id) => {
    if (id === 'react') return React;
    if (id === 'react/jsx-runtime') return require(id);
    if (id.endsWith('/format')) return {};
    if (id.endsWith('.css')) return {};
    throw new Error(`Unmocked dependency: ${id} from ${file}`);
  };
  new Function('require', 'exports', code)(localRequire, exports);
  return exports;
}

function frozen(iso, fn) {
  const Real = Date;
  class Fixed extends Real {
    constructor(...args) { super(...(args.length ? args : [iso])); }
    static now() { return new Real(iso).getTime(); }
  }
  globalThis.Date = Fixed;
  try { return fn(); } finally { globalThis.Date = Real; }
}

test('test_today_is_indias_date_between_midnight_and_0530_ist', () => {
  const { todayISO } = load(path.join(src, 'views/money/common.tsx'));
  // 01:00 IST on 14 Dec 2026 is 19:30 UTC on 13 Dec: the date fields must offer 14 Dec, not 13 Dec.
  assert.equal(frozen('2026-12-13T19:30:00Z', todayISO), '2026-12-14');
  // 23:00 IST on 13 Dec is 17:30 UTC on 13 Dec.
  assert.equal(frozen('2026-12-13T17:30:00Z', todayISO), '2026-12-13');
  // 05:29 IST on 15 Dec is still 14 Dec by UTC; India's date is 15 Dec.
  assert.equal(frozen('2026-12-14T23:59:00Z', todayISO), '2026-12-15');
});

test('test_portfolio_gain_is_labelled_as_covering_holdings_with_a_cost', () => {
  const view = readFileSync(path.join(src, 'views/Portfolio.tsx'), 'utf8');
  assert.ok(view.includes('label="Gain or loss on holdings with a recorded cost"'));
  // The note under it still says how many holdings and how much cost the figure covers.
  assert.ok(view.includes('holdings with a cost'));
});
