import { formatPaise } from "../../format";

// Integer paise; one fictional ledger shared by every landing screen.
const entries = [
  { id: "SAL-1", row: 3, label: "Salary", amount: "8000000", kind: "income" },
  { id: "EXP-1", row: 4, label: "Rent", amount: "-1500000", kind: "expense" },
  { id: "EXP-2", row: 5, label: "Groceries", amount: "-900000", kind: "expense" },
  { id: "EXP-3", row: 6, label: "Utilities", amount: "-500000", kind: "expense" },
  { id: "EXP-4", row: 7, label: "Transport", amount: "-600000", kind: "expense" },
  { id: "DEBT-1", row: 8, label: "Debt payment", amount: "-500000", kind: "debt" },
  { id: "TRF-1", row: 9, label: "To own savings account", amount: "-1000000", kind: "transfer" },
] as const;
const sum = (kind: typeof entries[number]["kind"]) => entries.filter(e => e.kind === kind).reduce((n, e) => n + BigInt(e.amount), 0n);
const income = sum("income"), expenses = -sum("expense"), debt = -sum("debt");
const opening = 2000000n, savings = 12000000n;
const beforeReserves = income - expenses - debt;
const target = expenses * 6n, gap = target - savings;
const reserve = (gap + 11n) / 12n;
const capacity = beforeReserves - reserve;
const contribution = capacity * 9n / 10n;

export const LANDING_SCENARIO = {
  entries,
  opening: String(opening), income: String(income), expenses: String(expenses), debt: String(debt),
  transfer: String(-sum("transfer")), closing: String(opening + income - expenses - debt + sum("transfer")),
  surplus: String(income - expenses), beforeReserves: String(beforeReserves),
  savings: String(savings), debtBalance: "10000000", target: String(target), gap: String(gap),
  reserve: String(reserve), buffer: String(capacity - contribution), contribution: String(contribution),
  sources: {
    income: "SAL-1 · row 3", expenses: "EXP-1–4 · rows 4–7", debt: "DEBT-1 · row 8",
    transfer: "TRF-1 · row 9", opening: "Statement · opening", closing: "Statement · closing",
    savings: "P-1 · declared savings", debtBalance: "P-2 · declared debt balance",
    beforeReserves: "Income − expenses − debt", target: "6 × monthly expenses", gap: "Target − declared savings",
    reserve: "Reserve gap ÷ 12", buffer: "10% after reserve top-up", contribution: "Before reserves − top-up − buffer",
  },
} as const;
export type LandingScenario = typeof LANDING_SCENARIO;
export function money(value: string | null, decimals = false): string {
  return value === null ? "Not supplied" : formatPaise(value, { paise: decimals });
}
