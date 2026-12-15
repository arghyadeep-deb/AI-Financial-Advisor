// Pins the shared exact paise formatter and proves it matches the per-screen formatters it replaced.
// Run: node --test tests/frontend/format_paise.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const require = createRequire(path.join(root, 'frontend/app/package.json'));
const ts = require('typescript');
const file = path.join(root, 'frontend/app/src/format.ts');
const code = ts.transpileModule(readFileSync(file, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 }, fileName: file,
}).outputText;
const mod = { exports: {} };
new Function('module', 'exports', 'require', code)(mod, mod.exports, require);
const { formatPaiseExact, formatPaise, formatINR, groupIndian } = mod.exports;

// The formatters that lived in the screens before they were merged, kept here as the reference.
const oldExact = (p) => (typeof p !== 'number' || !Number.isInteger(p) ? 'unknown' : formatPaise(p, { paise: true }));
const oldDeclared = (p) => (typeof p !== 'number' || !Number.isInteger(p) ? 'unknown' : formatPaise(p, { paise: p % 100 !== 0 }));
const oldPaiseText = (p) => (p === null || p === undefined || !Number.isInteger(p) ? 'unknown' : formatPaise(p, { paise: true }));
const oldPz = (p) => {
  if (typeof p !== 'number' || !Number.isSafeInteger(p)) return 'unknown';
  const amount = BigInt(p);
  const absolute = amount < 0n ? -amount : amount;
  return `${amount < 0n ? '−' : ''}₹${groupIndian(String(absolute / 100n))}.${String(absolute % 100n).padStart(2, '0')}`;
};
const oldDashboard = (paise) => (paise < 0 ? '−' : '') + formatINR(Math.abs(paise) / 100);
const oldImports = (value) => {
  if (value === null) return 'unknown';
  const digits = (value < 0n ? -value : value).toString().padStart(3, '0');
  return (value < 0n ? '−' : '') + '₹' + groupIndian(digits.slice(0, -2)) + '.' + digits.slice(-2);
};

const ints = [0, 1, 5, 9, 10, 49, 50, 51, 99, 100, 101, 149, 150, 199, 250, 12345, 123456789, 4320000, 6892189400,
  1e12, 1e13, 9007199254740, 99999999999999, 100000000000000];
const safe = [...ints, ...ints.map((n) => -n)].filter((n) => n !== 0 || true);
const bad = [null, undefined, 12.5, -0.5, 100.01, '100', '', NaN, Infinity, {}, [], true, Number.MAX_SAFE_INTEGER + 2];

test('pinned outputs of the shared formatter', () => {
  const table = [
    [0, '₹0.00', '₹0', '₹0'],
    [1, '₹0.01', '₹0.01', '₹0'],
    [99, '₹0.99', '₹0.99', '₹1'],
    [100, '₹1.00', '₹1', '₹1'],
    [123456789, '₹12,34,567.89', '₹12,34,567.89', '₹12,34,568'],
    [-1, '−₹0.01', '−₹0.01', '−₹0'],
    [-150, '−₹1.50', '−₹1.50', '−₹2'],
    [-123456789, '−₹12,34,567.89', '−₹12,34,567.89', '−₹12,34,568'],
    [Number.MAX_SAFE_INTEGER, '₹9,00,71,99,25,47,409.91', '₹9,00,71,99,25,47,409.91', '₹9,00,71,99,25,47,410'],
    [-Number.MAX_SAFE_INTEGER, '−₹9,00,71,99,25,47,409.91', '−₹9,00,71,99,25,47,409.91', '−₹9,00,71,99,25,47,410'],
  ];
  for (const [n, always, auto, none] of table) {
    assert.equal(formatPaiseExact(n), always, `always ${n}`);
    assert.equal(formatPaiseExact(n, { decimals: 'always' }), always);
    assert.equal(formatPaiseExact(n, { decimals: 'auto' }), auto, `auto ${n}`);
    assert.equal(formatPaiseExact(n, { decimals: 'none' }), none, `none ${n}`);
  }
  assert.equal(formatPaiseExact(123456789n), '₹12,34,567.89');
  assert.equal(formatPaiseExact(-5n), '−₹0.05');
  assert.equal(formatPaiseExact(12345678901234567890n), '₹1,23,45,67,89,01,23,45,678.90');
});

test('missing or inexact input is never shown as zero', () => {
  for (const v of bad) {
    assert.equal(formatPaiseExact(v), 'unknown', String(v));
    assert.equal(formatPaiseExact(v, { missing: '—' }), '—');
    assert.equal(formatPaiseExact(v, { decimals: 'none' }), 'unknown');
  }
});

test('matches the old exact(), declared() and paiseText() on every exact paise value', () => {
  for (const n of safe) {
    assert.equal(formatPaiseExact(n), oldExact(n), `exact ${n}`);
    assert.equal(formatPaiseExact(n), oldPaiseText(n), `paiseText ${n}`);
    assert.equal(formatPaiseExact(n, { decimals: 'auto' }), oldDeclared(n), `declared ${n}`);
  }
  for (const v of bad.filter((x) => typeof x !== 'number' || !Number.isInteger(x))) {
    assert.equal(formatPaiseExact(v), oldExact(v));
    assert.equal(formatPaiseExact(v), oldPaiseText(v));
    assert.equal(formatPaiseExact(v, { decimals: 'auto' }), oldDeclared(v));
  }
});

test('matches the old Portfolio pz() exactly, including unsafe integers', () => {
  for (const v of [...safe, ...bad, 2 ** 53, -(2 ** 53), 1e20]) assert.equal(formatPaiseExact(v), oldPz(v), String(v));
});

test('matches the old Imports formatter for bigint and null', () => {
  for (const v of [...safe.map(BigInt), 12345678901234567890n, -12345678901234567890n, null]) {
    assert.equal(formatPaiseExact(v), oldImports(v), String(v));
  }
});

test('matches the old Dashboard rupees() on whole-rupee headline figures', () => {
  for (const n of safe) assert.equal(formatPaiseExact(n, { decimals: 'none', missing: '—' }), oldDashboard(n), String(n));
});

test('test_indianize_text_turns_lowercase_rs_into_rupee_sign', () => {
  const { indianizeText } = mod.exports;
  assert.equal(indianizeText('aim for rs 2,099 a month'), 'aim for ₹2,099 a month');
  assert.equal(indianizeText('now rs 150000 invested'), 'now ₹1,50,000 invested');
  assert.equal(indianizeText('Rs 1,50,000'), '₹1,50,000');
  assert.equal(indianizeText('hours 5'), 'hours 5');
  assert.equal(indianizeText('cars 2'), 'cars 2');
});
