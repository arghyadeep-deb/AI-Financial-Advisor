export type Kind = "budgets" | "obligations" | "goals" | "debts";
export type Ctl = "text" | "month" | "date" | "money" | "int" | "optint" | "select" | "check" | "account";
export type Def = { key: string; label: string; ctl: Ctl; options?: { value: string; label: string }[]; fallback?: number; hint?: string; list?: "accounts" | "obligations" };

const cadence = [{ value: "once", label: "Once" }, { value: "monthly", label: "Monthly" }, { value: "annual", label: "Every year" }];

// Field contracts follow backend/schemas/planning.py. Amounts are typed in rupees and sent as integer paise.
export const DEFS: Record<Kind, Def[]> = {
  budgets: [
    { key: "month", label: "Month", ctl: "month" },
    { key: "rollover", label: "Rollover", ctl: "select", options: [{ value: "none", label: "None" }, { value: "positive", label: "Carry unspent amounts forward" }] },
  ],
  obligations: [
    { key: "label", label: "Label", ctl: "text" },
    { key: "amount_paise", label: "Amount", ctl: "money" },
    { key: "due_date", label: "Due date", ctl: "date" },
    { key: "cadence", label: "Cadence", ctl: "select", options: cadence },
    { key: "variable", label: "Variable amount", ctl: "check" },
    { key: "paused", label: "Paused", ctl: "check" },
    { key: "reminder_opt_in", label: "In-app reminder", ctl: "check" },
  ],
  goals: [
    { key: "label", label: "Label", ctl: "text" },
    { key: "target_paise", label: "Target", ctl: "money" },
    { key: "allocated_paise", label: "Allocated", ctl: "money", fallback: 0 },
    { key: "target_date", label: "Target date", ctl: "date" },
    { key: "value_basis", label: "Value basis", ctl: "select", options: [{ value: "future", label: "Future rupees" }, { value: "present", label: "Today's rupees" }] },
    { key: "inflation_bps", label: "Yearly inflation, in hundredths of a percent", ctl: "int", fallback: 0, hint: "Type 600 for 6%." },
    { key: "priority", label: "Priority", ctl: "int", fallback: 1, hint: "1 to 100. Lower numbers come first." },
    { key: "funding_account_id", label: "Account that pays for this goal (optional)", ctl: "account", list: "accounts", hint: "Optional. Choose one of your statement accounts, or leave it blank." },
    { key: "reminder_opt_in", label: "In-app reminder", ctl: "check" },
  ],
  debts: [
    { key: "label", label: "Label", ctl: "text" },
    { key: "obligation_id", label: "Confirmed obligation ID", ctl: "text", list: "obligations", hint: "The bill this debt is paid through. Pick one or paste its ID." },
    { key: "principal_paise", label: "Principal", ctl: "money" },
    { key: "annual_rate_bps", label: "Yearly rate, in hundredths of a percent (blank if unknown)", ctl: "optint", hint: "Type 750 for 7.5%." },
    { key: "rate_type", label: "Rate type", ctl: "select", options: [{ value: "fixed", label: "Fixed" }, { value: "floating", label: "Floating" }] },
    { key: "minimum_payment_paise", label: "Minimum payment", ctl: "money", hint: "Must equal the amount of the linked obligation." },
    { key: "monthly_fee_paise", label: "Monthly fee", ctl: "money", fallback: 0 },
    { key: "prepayment_fee_paise", label: "Prepayment fee", ctl: "money", fallback: 0 },
    { key: "term_months", label: "Term in months (blank means unknown)", ctl: "optint" },
    { key: "evidence_date", label: "Evidence date", ctl: "date", hint: "The date of the statement or letter this comes from." },
  ],
};

export const SINGULAR: Record<Kind, string> = { budgets: "budget", obligations: "obligation", goals: "goal", debts: "debt" };
