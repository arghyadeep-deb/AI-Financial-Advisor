/**
 * Suggest a category for an imported row from its bank description and sign.
 * Only a suggestion: the person sees it on the review screen and confirms or changes it,
 * and the server still checks every category against the amount's direction.
 */
type Rule = [RegExp, string];

// Money coming in. Order matters: the first match wins.
const IN_RULES: Rule[] = [
  [/\b(REFUND|REVERSAL|REVERSED|CASHBACK|CHARGEBACK)\b/i, "refund"],
  [/\b(SALARY|SAL CR|SAL\b|PAYROLL|STIPEND|PENSION)\b/i, "income"],
  [/\b(INT(EREST)?\.? ?(CR|CREDIT|PD|PAID)|SAVINGS ACCOUNT INTEREST|FD INTEREST|DIVIDEND)\b/i, "income"],
  [/\b(REIMB|REIMBURSEMENT|EXPENSE CLAIM)\b/i, "reimbursement"],
  [/\b(SELF|OWN A\/?C|OWN ACCOUNT)\b/i, "transfer"],
];

// Money going out.
const OUT_RULES: Rule[] = [
  [/\b(ATM|CASH WDL|CASH WITHDRAWAL|CWDR|NWD)\b/i, "withdrawal"],
  [/\b(CREDIT ?CARD|CC BILL|CARD BILL|CARD PAYMENT)\b/i, "card_settlement"],
  [/\b(EMI)\b/i, "unsplit_debt"],
  [/\b(LOAN PRINCIPAL|PRINCIPAL REPAY)/i, "loan_principal"],
  [/\b(SIP|MUTUAL FUND|MF PURCHASE|ZERODHA|GROWW|NPS|PPF|RD INSTAL|FD BOOKING)\b/i, "investment"],
  [/\b(CHARGES?|CHG|FEE|GST|PENALTY|AMC)\b/i, "fee"],
  [/\b(SELF|OWN A\/?C|OWN ACCOUNT)\b/i, "transfer"],
  [/\b(UPI|POS|RENT|BILL|RECHARGE|PREMIUM|INSURANCE|LIC|GROCERY|PHARMACY|PETROL|FUEL|SWIGGY|ZOMATO|AMAZON|FLIPKART|SHOPPING|ELECTRICITY|BROADBAND|DTH|SCHOOL|FEES PAID|CAB|UBER|OLA)\b/i, "purchase"],
];

export function suggestCategory(description: unknown, amountPaise: bigint | null): string | null {
  if (typeof description !== "string" || amountPaise === null || amountPaise === 0n) return null;
  const rules = amountPaise > 0n ? IN_RULES : OUT_RULES;
  for (const [pattern, category] of rules) if (pattern.test(description)) return category;
  return null;
}
