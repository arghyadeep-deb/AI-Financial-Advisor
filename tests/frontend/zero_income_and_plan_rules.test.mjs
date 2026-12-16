// Source probes for two QA fixes. No bundle, browser or server.
// Run: node --test tests/frontend/zero_income_and_plan_rules.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const src = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../frontend/app/src/views');
const read = (f) => readFileSync(path.join(src, f), 'utf8');

test('onboarding accepts Rs 0 income (only blank income is refused)', () => {
  const s = read('Onboarding.tsx');
  assert.ok(!/monthly_income\)\s*\|\|\s*\/\^0\+/.test(s), 'zero-income rejection is gone');
  assert.match(s, /draft\.monthly_income === null \|\| draft\.monthly_expenses === null/);
  assert.match(s, /Enter 0 if you have no income/);
  assert.match(s, /blank savings, investments or debt amount is counted as 0/);
});

test('profile page accepts Rs 0 income and rejects only negatives', () => {
  const s = read('Profile.tsx');
  assert.match(s, /Number\(form\.income\) < 0/);
  assert.ok(!/Number\(form\.income\) <= 0/.test(s));
  assert.match(s, /assumed_zero_inputs/);
});

test('dashboard explains which results used 0 for blank balances', () => {
  assert.match(read('Dashboard.tsx'), /Estimated with 0 for blank balances/);
});

test('portfolio shows the plan rules and the new-regime line from the Tax estimate', () => {
  const s = read('analysisShared.tsx');
  assert.match(s, /inv\.plan_notes/);
  assert.match(s, /Why the split looks like this/);
  assert.match(s, /lower_regime === "new"/);
  assert.match(s, /The new regime gives no 80C or 80CCD\(1B\) deduction/);
});
