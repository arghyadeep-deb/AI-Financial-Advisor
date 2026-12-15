// Add a holding form: amount and units parsing. No bundle, browser or server.
// Run: node --test tests/frontend/add_holding.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(root, 'frontend/app/package.json'));
const ts = require('typescript');

// Take just the two helpers out of Portfolio.tsx, so the test needs none of the page's imports.
const source = readFileSync(path.join(root, 'frontend/app/src/views/Portfolio.tsx'), 'utf8');
const pick = (name) => {
  const start = source.indexOf(`export function ${name}(`);
  assert.ok(start >= 0, name + ' not found');
  const end = source.indexOf('\n}\n', start);
  return source.slice(start, end + 2).replace('export ', '');
};
const js = ts.transpileModule(pick('rupeesToPaise') + pick('cleanUnits') + 'return { rupeesToPaise, cleanUnits };',
  { compilerOptions: { target: ts.ScriptTarget.ES2020 } }).outputText;
const { rupeesToPaise, cleanUnits } = new Function(js)();

test('rupees to whole paise', () => {
  assert.equal(rupeesToPaise(''), null);
  assert.equal(rupeesToPaise('  '), null);
  assert.equal(rupeesToPaise('1,250.50'), 125050);
  assert.equal(rupeesToPaise('₹ 1,00,000'), 10000000);
  assert.equal(rupeesToPaise('250.5'), 25050);
  assert.equal(rupeesToPaise('0.07'), 7);
  assert.equal(rupeesToPaise('12.345'), undefined);   // more than paise
  assert.equal(rupeesToPaise('-5'), undefined);
  assert.equal(rupeesToPaise('abc'), undefined);
});

test('units: positive exact decimal, up to 8 places', () => {
  assert.equal(cleanUnits('10'), '10');
  assert.equal(cleanUnits('1,234.5678'), '1234.5678');
  assert.equal(cleanUnits('0.12345678'), '0.12345678');
  assert.equal(cleanUnits('0.123456789'), undefined);
  assert.equal(cleanUnits('0'), undefined);
  assert.equal(cleanUnits('-2'), undefined);
  assert.equal(cleanUnits(''), undefined);
});

test('holdings card takes the Current values card prices after an add', () => {
  // The Current values card shares what it loaded; the holdings card listens and uses it.
  const cv = source.slice(source.indexOf('function CurrentValues('));
  assert.match(cv.slice(0, 1500), /shareCurrentValues\(r\.data\)/);
  const obs = source.slice(source.indexOf('export function ObservedHoldings('), source.indexOf('function CurrentValues('));
  assert.match(obs, /addEventListener\(CURRENT_VALUES_EVENT/);
  assert.match(obs, /removeEventListener\(CURRENT_VALUES_EVENT/);
});
