// Run: node --test tests/frontend/suggest_category.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(root, 'frontend/app/package.json'));
const ts = require('typescript');
const source = readFileSync(path.join(root, 'frontend/app/src/views/statements/suggest.ts'), 'utf8');
const js = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 } }).outputText;
const mod = { exports: {} };
new Function('module', 'exports', js)(mod, mod.exports);
const { suggestCategory } = mod.exports;

test('typical Indian bank descriptions get a sensible suggestion', () => {
  const cases = [
    ['SALARY CREDIT ACME TECH PVT LTD', 8500000n, 'income'],
    ['SAVINGS ACCOUNT INTEREST', 12345n, 'income'],
    ['UPI REFUND', 50000n, 'refund'],
    ['RENT TRANSFER LANDLORD', -2200000n, 'purchase'],
    ['HOME LOAN EMI', -800000n, 'unsplit_debt'],
    ['SIP MUTUAL FUND INDEX FUND', -500000n, 'investment'],
    ['CREDIT CARD BILL PAYMENT', -675425n, 'card_settlement'],
    ['ATM CASH WITHDRAWAL', -300000n, 'withdrawal'],
    ['UPI GROCERY STORE', -204090n, 'purchase'],
    ['LIC PREMIUM', -180000n, 'purchase'],
    ['SMS CHARGES', -1770n, 'fee'],
    ['NEFT TO SELF HDFC', -1000000n, 'transfer'],
  ];
  for (const [text, amount, want] of cases) assert.equal(suggestCategory(text, amount), want, text);
});

test('no guess when the description or sign gives nothing to go on', () => {
  assert.equal(suggestCategory('NEFT RAMESH K', 100000n), null);
  assert.equal(suggestCategory('SALARY', null), null);
  assert.equal(suggestCategory(undefined, -100n), null);
  assert.equal(suggestCategory('ATM CASH WITHDRAWAL', 300000n), null);
});
