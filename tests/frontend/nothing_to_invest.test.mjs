// Synthetic source-runtime probes. No bundle, browser, providers or database.
// Run: node --test tests/frontend/nothing_to_invest.test.mjs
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
const cache = new Map();
let fixture, hookNames = [], hookIndex = 0, hookValues = {};
const state = {};
const ui = new Proxy({}, { get: (_, name) => {
  if (name === 'useStepProgress') return () => ({});
  return (p) => h('div', null, p.title, p.subtitle, p.lead, p.children, p.action, p.actions,
    name === 'Ledger' ? p.rows?.map((r, i) => h('p', { key: i }, r.label, ': ', r.value)) : null,
    name === 'Table' ? [p.rows?.map((r, i) => h('div', { key: i }, p.columns?.map((c) => h('span', { key: c.key }, c.render ? c.render(r) : r[c.key])))), p.total ? h('div', { key: 'total' }, p.total.instrument, ': ', p.total.amount) : null] : null);
} });
const hooks = { ...React, useEffect() {}, useCallback: (fn) => fn, useRef: (v) => ({ current: v }),
  useState(initial) {
    const name = hookNames[hookIndex++];
    return [Object.hasOwn(hookValues, name) ? hookValues[name] : typeof initial === 'function' ? initial() : initial, () => {}];
  },
};

function load(file) {
  if (cache.has(file)) return cache.get(file);
  const exports = {};
  cache.set(file, exports);
  const source = readFileSync(file, 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: {
    module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022,
  }, fileName: file }).outputText;
  const localRequire = (id) => {
    if (id === 'react') return hooks;
    if (id === 'react/jsx-runtime') return require(id);
    if (id.endsWith('.css')) return {};
    if (id.endsWith('/ui')) return ui;
    if (id.endsWith('/charts')) return new Proxy({}, { get: (_, name) => () => h('div', null, `CHART:${String(name)}`) });
    if (id.endsWith('/money/common')) return new Proxy({ todayISO: () => '2026-11-09', useIsMounted: () => ({ current: true }) },
      { get: (target, name) => target[name] || ui[name] });
    if (id.includes('/legacy/')) return { state, api() {}, session: {}, loadProfile() {}, loadLast() {}, runAnalysis() {} };
    const base = path.resolve(path.dirname(file), id);
    let next;
    for (const ext of ['.ts', '.tsx']) {
      try { readFileSync(base + ext); next = base + ext; break; } catch (err) { if (err.code !== 'ENOENT') throw err; }
    }
    if (!next) throw new Error(`Unmocked dependency: ${id} from ${file}`);
    const result = load(next);
    return id.endsWith('/analysisShared') ? { ...result, useSaved: () => ({ data: fixture, refresh() {} }) } : result;
  };
  new Function('require', 'exports', code)(localRequire, exports);
  return exports;
}

const lib = load(path.join(src, 'lib.ts'));
const shared = load(path.join(src, 'views/analysisShared.tsx'));
const reason = 'A debt balance is recorded but the monthly payment is not. Add your monthly debt payment.';
const unknown = { available_contribution_paise: null, contribution_status: 'unavailable', shortfall_paise: 0, contribution_reason: reason };
const missing = { contribution_status: 'unavailable', shortfall_paise: 0, contribution_reason: reason };
const instruction = 'Start SIP immediately';
const inv = { contribution: { available_monthly_paise: null, reason },
  key_advice: instruction, monthly_sip_plan: [{ instrument: 'SIP_SENTINEL', amount: 100 }],
  portfolio_allocation: { equity: 100 }, lumpsum_suggestions: ['LUMP_SENTINEL'],
  named_products: { status: 'gated', reason: 'Pilot suitability approval is pending.' },
  stock_recommendations: [{ name: 'STOCK_SENTINEL', amount: 100 }], stock_strategy_note: instruction };

function setup(snap, investment = inv) {
  fixture = { profile: { age: 30, existing_investments: 0, risk_tolerance: 'moderate', investment_horizon: 'long' },
    last: { found: true, snapshot: snap, results: { investment,
      credit: { recommendations: [{ card_name: 'CARD_SENTINEL' }], strategy_note: instruction },
      summary: { executive_summary: 'SUMMARY_SENTINEL', quick_wins: ['STEPS_SENTINEL'], key_numbers: { recommended_sip: 1 } },
      simulation: { key_insight: 'PROJECTION_SENTINEL', optimized_trajectory: { corpus_10yr: 100 } },
    } } };
  Object.assign(state, { last: fixture.last, profile: fixture.profile, user: { name: 'Fictional' } });
}

function renderView(name, values = {}) {
  const file = path.join(src, `views/${name}.tsx`);
  const source = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  // The mocked useState hands out values by call order. React renders the view's own
  // hooks first and its child components after, so list the view function's hooks
  // first and the other components' hooks after them, each in source order.
  const own = [], others = [];
  const visit = (n, inView) => {
    const here = inView || (ts.isFunctionDeclaration(n) && n.name?.text === name);
    if (ts.isVariableDeclaration(n) && n.initializer && ts.isCallExpression(n.initializer)
        && n.initializer.expression.getText(source) === 'useState') (here ? own : others).push(n.name.elements[0].name.text);
    ts.forEachChild(n, (c) => visit(c, here));
  };
  visit(source, false);
  hookNames = [...own, ...others];
  hookIndex = 0;
  hookValues = { data: fixture, ready: true, p: fixture.profile, last: fixture.last, ...values };
  return renderToStaticMarkup(h(load(file)[name]));
}
const render = (Component, props) => renderToStaticMarkup(h(Component, props));
const noInstructions = (html) => {
  for (const text of [instruction, 'SIP_SENTINEL', 'LUMP_SENTINEL', 'STOCK_SENTINEL', 'CARD_SENTINEL', 'PROJECTION_SENTINEL', 'CHART:ProjectionChart']) assert.ok(!html.includes(text), text);
};
const noZeroClaim = (html) => assert.doesNotMatch(html, /nothing spare|nothing to invest|no money to invest|close the gap/i);

// RN-01's explicit status is separate from the legacy suppression predicate.
for (const [label, snap, expected] of [
  ['missing_contribution_is_unknown', missing, 'unknown'], ['null_contribution_is_unknown', unknown, 'unknown'],
  ['explicit_zero', { available_contribution_paise: 0, shortfall_paise: 0 }, 'none'],
  ['known_positive', { available_contribution_paise: 100, shortfall_paise: 0 }, 'available'],
  ['known_shortfall', { ...unknown, shortfall_paise: 100 }, 'none'], ['empty_snapshot', {}, 'unknown'],
]) test(`test_contribution_state_${label}`, () => assert.equal(lib.contributionState(snap), expected));

for (const [label, value] of [['blank', ''], ['numeric_string', '100'], ['false', false], ['fractional', 0.5],
  ['negative', -1], ['nan', NaN], ['infinite', Infinity], ['unsafe_integer', Number.MAX_SAFE_INTEGER + 1]]) {
  test(`test_contribution_state_rejects_${label}`, () => assert.equal(lib.contributionState({ available_contribution_paise: value }), 'unknown'));
  test(`test_safe_amount_rejects_${label}`, () => assert.equal(shared.safeAmount({ available_contribution_paise: value }, { contribution: { available_monthly_paise: 100 } }), null));
}
test('test_legacy_predicate_keeps_unknown_advice_suppressed_pending_caller_migration', () => {
  for (const snap of [unknown, missing]) assert.equal(lib.nothingToInvest(snap), true);
});
test('test_unknown_banner_preserves_unknown_wording', () => assert.match(render(shared.NothingToInvest, { snap: unknown }), /safe amount yet/));
test('test_unknown_banner_does_not_claim_zero', () => noZeroClaim(render(shared.NothingToInvest, { snap: unknown })));
test('test_unknown_investment_hides_sip_and_instructions', () => noInstructions(render(shared.InvestmentResults, { inv, snap: unknown })));
test('test_safe_amount_unknown_without_fallback', () => assert.equal(shared.safeAmount(unknown), null));
test('test_safe_amount_authoritative_unknown_beats_stored_contribution', () => {
  assert.equal(shared.safeAmount(unknown, { contribution: { available_monthly_paise: 100 } }), null);
});
test('test_safe_amount_missing_canonical_field_beats_stored_contribution', () => {
  assert.equal(shared.safeAmount(missing, { contribution: { available_monthly: 1 } }), null);
});
test('test_safe_amount_absent_or_empty_snapshot_cannot_authorize_legacy_amount', () => {
  for (const snap of [undefined, null, {}]) assert.equal(shared.safeAmount(snap, { contribution: { available_monthly_paise: 100 } }), null);
});
test('test_safe_amount_known_canonical_beats_fallback', () => {
  for (const value of [0, 100, 1182465700]) assert.equal(shared.safeAmount({ available_contribution_paise: value }, { contribution: { available_monthly_paise: 999 } }), value / 100);
});
test('test_safe_amount_is_cut_to_whole_rupees_never_rounded_up', () => {
  // Local e2e run, 14 Dec 2026: ₹21,749.99 safe showed as ₹21,750 here and ₹21,749 on Goals.
  assert.equal(shared.safeAmount({ available_contribution_paise: 2174999 }), 21749);
  assert.equal(shared.safeAmount({ available_contribution_paise: 99 }), 0);
  const rows = shared.ledgerRows({ income_paise: 6000000, expenses_paise: 3500000, reserve_funding_paise: 83334,
    flow_capacity_paise: 2416666, available_contribution_paise: 2174999 });
  const value = (label) => rows.find((r) => r.label === label).value;
  assert.equal(value('Estimated amount left'), '\u20B921,749');
  // ₹24,167 left − ₹2,418 buffer = ₹21,749: the rows still add up.
  assert.equal(value('Left after debt payments and top-up'), '\u20B924,167');
  assert.equal(value('Kept back as buffer'), '\u20B92,418');
});
test('test_absent_and_invalid_snapshot_banner_never_claims_zero', () => {
  for (const snap of [undefined, null, {}, { available_contribution_paise: '' }, { available_contribution_paise: -1 }]) {
    const html = render(shared.InvestmentResults, { snap, inv }); noZeroClaim(html); noInstructions(html);
  }
});
test('test_empty_snapshot_hides_credit_and_stock_recommendations', () => {
  setup({});
  for (const name of ['Credit', 'Stocks']) { const html = renderView(name, { tab: 'cards' }); noInstructions(html); noZeroClaim(html); assert.match(html, /unknown/i); }
});
test('test_absent_or_empty_snapshot_withholds_advice_across_analysis_views', () => {
  for (const snap of [undefined, null, {}]) {
    setup(snap);
    for (const name of ['Dashboard', 'Portfolio']) {
      const html = renderView(name, { tab: 'cards' }); noInstructions(html); noZeroClaim(html);
      assert.doesNotMatch(html, /SUMMARY_SENTINEL|STEPS_SENTINEL/);
    }
    for (const tab of ['Investment', 'Projection']) {
      const html = renderView('Reports', { tab }); noInstructions(html); noZeroClaim(html);
    }
  }
});
test('test_indian_grouping_survives_canonical_capacity_display', () => {
  setup({ available_contribution_paise: 1182465700, shortfall_paise: 0 });
  assert.match(renderView('Dashboard'), /₹1,18,24,657/);
});

for (const [label, snap] of [['null', unknown], ['missing', missing]]) {
  for (const returned of [false, true]) test(`test_credit_${label}_${returned ? 'result' : 'saved'}_does_not_claim_nothing_spare`, () => {
    setup(snap);
    const html = renderView('Credit', returned ? { tab: 'cards', result: { ...fixture.last, is_scenario: true } } : { tab: 'cards' });
    noZeroClaim(html); assert.match(html, /unknown/i); assert.ok(html.includes(reason)); noInstructions(html);
  });
  test(`test_stocks_${label}_does_not_claim_nothing_to_invest`, () => {
    setup(snap); const html = renderView('Stocks');
    noZeroClaim(html); assert.match(html, /unknown/i); assert.ok(html.includes(reason)); noInstructions(html);
    assert.match(html, /switched off in the pilot/); assert.match(html, /Pilot suitability approval is pending/);
  });
  test(`test_dashboard_${label}_shows_not_worked_out_and_hides_summary_and_steps`, () => {
    setup(snap, { ...inv, contribution: { available_monthly_paise: 100 } }); const html = renderView('Dashboard');
    assert.match(html, /Not worked out yet/); assert.ok(html.includes(reason)); assert.ok(html.includes('—'));
    assert.doesNotMatch(html, /SUMMARY_SENTINEL|STEPS_SENTINEL/); noInstructions(html); noZeroClaim(html);
  });
  test(`test_portfolio_${label}_shows_unknown_banner`, () => {
    setup(snap); const html = renderView('Portfolio'); assert.ok(html.includes(reason)); noInstructions(html); noZeroClaim(html);
  });
  test(`test_reports_summary_${label}_omits_safe_row_pending_owner_copy_fix`, () => {
    setup(snap); const html = renderView('Reports'); assert.match(html, /Estimated amount left each month/);
    assert.match(html, /Not available/); assert.ok(html.includes(reason));
    assert.doesNotMatch(html, /SUMMARY_SENTINEL/); assert.doesNotMatch(html, /STEPS_SENTINEL/);
  });
  for (const tab of ['Investment', 'Projection']) test(`test_reports_${tab.toLowerCase()}_${label}_shows_unknown_banner`, () => {
    setup(snap); const html = renderView('Reports', { tab }); assert.ok(html.includes(reason)); noInstructions(html); noZeroClaim(html);
  });
}

for (const [label, snap] of [['zero', { available_contribution_paise: 0, shortfall_paise: 0 }], ['shortfall', { ...unknown, shortfall_paise: 100 }]]) {
  test(`test_${label}_keeps_all_investment_instructions_suppressed`, () => {
    setup(snap);
    for (const name of ['Credit', 'Stocks', 'Dashboard', 'Portfolio']) noInstructions(renderView(name, { tab: 'cards' }));
    for (const tab of ['Investment', 'Projection']) noInstructions(renderView('Reports', { tab }));
  });
}
test('test_known_positive_does_not_receive_unknown_banner_and_keeps_pilot_gate', () => {
  setup({ available_contribution_paise: 100, shortfall_paise: 0 }, { ...inv, stock_recommendations: [] });
  for (const name of ['Credit', 'Stocks']) assert.doesNotMatch(renderView(name, { tab: 'cards' }), /capacity is unknown/i);
  assert.match(renderView('Credit', { tab: 'cards' }), /CARD_SENTINEL/);
  assert.match(renderView('Stocks'), /switched off in the pilot/);
});
test('test_unknown_without_reason_explains_missing_inputs', () => {
  setup({ available_contribution_paise: null, missing_inputs: ['monthly_debt_payment'], shortfall_paise: 0 });
  for (const name of ['Credit', 'Stocks']) assert.match(renderView(name, { tab: 'cards' }), /monthly debt payment/i);
});

test('test_unavailable_cached_projection_withholds_chart_and_insight', () => {
  setup({ available_contribution_paise: 101, shortfall_paise: 0 });
  fixture.last.results.simulation.projection = { status: 'unavailable', missing_inputs: ['retirement_age'], reason: 'Retirement age is required.' };
  const html = renderView('Reports', { tab: 'Projection' });
  assert.doesNotMatch(html, /CHART:ProjectionChart|PROJECTION_SENTINEL/);
  assert.match(html, /retirement age/i); assert.match(html, /Retirement age is required/);
});
test('test_null_sip_total_is_unknown', () => {
  const html = render(shared.SipTable, { inv: { monthly_sip_plan: [{ instrument: 'Partial', monthly_amount: null }] }, safe: null });
  assert.doesNotMatch(html, /Total[^<]*₹0/);
});
test('test_split_apportions_whole_paise', () => {
  assert.deepEqual(shared.splitItems({ equity: 70, debt: 20, gold: 10 }, 1.01).map(x => x.value), [0.71, 0.20, 0.10]);
});

// Dec 14: Portfolio said "Tax saving: Not available" while Summary showed the Tax tab's ₹80,600.
// With a saved Tax (preview) estimate, the Investment card shows the same figure, worded as on Summary.
const tax = load(path.join(src, 'views/taxSaving.ts'));
const available = { contribution_status: 'available', available_contribution_paise: 209900, shortfall_paise: 0 };
const taxInv = { contribution: { available_monthly_paise: 209900 }, monthly_sip_plan: [], portfolio_allocation: {},
  tax_saving_plan: { status: 'unavailable', reason: 'Tax-saving estimates need your tax profile; income-band guesses were removed.', total_tax_saved_annually: null } };
const est = { status: 'estimate', lower_regime: 'new', difference_old_minus_new_paise: 8060000 };

test('test_investment_tax_card_matches_summary_when_tax_estimate_saved', () => {
  const html = render(shared.InvestmentResults, { inv: taxInv, snap: available, taxEstimate: est });
  const summary = tax.taxSavingText(null, est, true);
  assert.equal(summary, '₹80,600 a year by choosing the new regime (Tax tab estimate)');
  assert.ok(html.includes(summary), html);
  assert.ok(!html.includes('Not available'), html);
});

test('test_investment_tax_card_keeps_not_available_without_estimate', () => {
  for (const taxEstimate of [undefined, null, { status: 'outside_scope' }]) {
    const html = render(shared.InvestmentResults, { inv: taxInv, snap: available, taxEstimate });
    assert.ok(html.includes('Not available'), html);
    assert.ok(!html.includes('Tax tab estimate'), html);
  }
});

test('test_investment_tax_card_same_regime_shows_zero', () => {
  const html = render(shared.InvestmentResults, { inv: taxInv, snap: available, taxEstimate: { status: 'estimate', lower_regime: 'same', difference_old_minus_new_paise: 0 } });
  assert.ok(html.includes('₹0: both regimes come to about the same (Tax tab estimate)'), html);
});

test('test_reports_reexports_tax_saving_text', () => {
  const reports = readFileSync(path.join(src, 'views/Reports.tsx'), 'utf8');
  assert.match(reports, /export \{ taxSavingText \}/);
  assert.match(reports, /taxEstimate=\{taxEstimate\}/);
  assert.match(readFileSync(path.join(src, 'views/Portfolio.tsx'), 'utf8'), /taxEstimate=\{taxEstimate\}/);
});

test('test_moderate_risk_without_picks_explains_level_not_switched_off', () => {
  const moderate = { ...inv, named_products: { status: 'available' }, stock_recommendations: [],
    allocation_status: { status: 'gated', reason: 'No suggested split is shown for the moderate risk level in this pilot.' } };
  setup({ available_contribution_paise: 100, shortfall_paise: 0 }, moderate);
  const html = renderView('Stocks');
  assert.doesNotMatch(html, /switched off in the pilot/);
  assert.match(html, /No stock ideas at the Moderate risk level/);
  assert.match(html, /Low or High risk/);
});

// Observed holdings uses the Current values prices when both describe the same holdings revision (Dec 15 live flaw:
// the card said Unknown / 0 of 1 priced while Current values showed the fund's AMFI value).
function renderPart(viewFile, fn, values) {
  const file = path.join(src, `views/${viewFile}.tsx`);
  const source = ts.createSourceFile(file, readFileSync(file, 'utf8'), ts.ScriptTarget.Latest, true, ts.ScriptKind.TSX);
  const own = [], others = [];
  const visit = (n, inFn) => {
    const here = inFn || (ts.isFunctionDeclaration(n) && n.name?.text === fn);
    if (ts.isVariableDeclaration(n) && n.initializer && ts.isCallExpression(n.initializer)
        && n.initializer.expression.getText(source) === 'useState') (here ? own : others).push(n.name.elements[0].name.text);
    ts.forEachChild(n, (c) => visit(c, here));
  };
  visit(source, false);
  hookNames = [...own, ...others]; hookIndex = 0; hookValues = { ready: true, ...values };
  return renderToStaticMarkup(h(load(file)[fn]));
}
const obsVal = { holdings_revision: 3, status: 'unavailable', as_of: '2026-12-15', priced_positions: 0, total_positions: 1,
  known_subtotal_paise: 0, total_value_paise: null, missing_price_observations: ['0'], asset_class_paise: {},
  position_valuations: [{ account_ref: 'Test folio', instrument_id: 'Test fund', status: 'unavailable', value_paise: null,
    missing_inputs: ['missing_price', 'missing_price_date', 'missing_versioned_source', 'missing_expiry'] }],
  observations: [{ account_ref: 'Test folio', instrument_id: 'Test fund', units: '1', currency: 'INR', observation_date: '2026-12-15' }] };
const obsCv = { holdings_revision: 3, status: 'complete', total_value_paise: 18268, known_value_paise: 18268, priced_holdings: 1, total_holdings: 1,
  holdings: [{ account_ref: 'Test folio', instrument_id: 'Test fund', basis: 'amfi_nav', nav: '182.6760', price_date: '2026-12-14',
    scheme_name: 'Sample Index Fund - Direct Plan - Growth', label: 'AMFI NAV on 14 Dec 2026', value_paise: 18268 }] };

test('test_observed_holdings_uses_current_values_price_for_same_revision', () => {
  const html = renderPart('Portfolio', 'ObservedHoldings', { v: obsVal, cv: obsCv });
  assert.match(html, /Complete: every holding has a dated price/);
  assert.match(html, /This holding&#x27;s value: ₹183 • AMFI NAV on 14 Dec 2026/);
  assert.match(html, /strict valuation, which counts only prices you entered/);
  assert.match(html, /NAV ₹182\.6760/);
  assert.ok(!html.includes('Holdings missing information'));
  assert.ok(!html.includes('Not available: no holding'));
});

test('test_observed_holdings_keeps_strict_valuation_when_revision_differs_or_no_current_values', () => {
  for (const cv of [null, { ...obsCv, holdings_revision: 2 }]) {
    const html = renderPart('Portfolio', 'ObservedHoldings', { v: obsVal, cv });
    assert.match(html, /Not available: no holding has a dated price yet/);
    assert.match(html, /This holding&#x27;s value: unknown/);
    assert.match(html, /Holdings missing information/);
    assert.ok(!html.includes('AMFI NAV on'));
  }
});
