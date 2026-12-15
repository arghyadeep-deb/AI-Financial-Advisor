"""Synthetic regression corpus v1. Expected arithmetic is independently labelled.

This is development/regression evidence, not a held-out bank-layout evaluation.
No real bank adapter, provider quality, or production accuracy is claimed.
"""
VERSION = 'monthly-finance.synthetic.v1'


def parser_cases():
    # Thirty distinct source documents, including exact sub-rupee amounts and
    # positive/negative balances. Expected difference is computed by construction.
    for i in range(30):
        income = 10000 + i * 101
        expense = 20000 + i * 103
        opening = 30000
        closing = opening + income - expense
        money = lambda n: f'{n//100}.{n%100:02d}'
        document = (f'SYNTHETIC-INR-v1,EVAL_{i},2026-01-01,2026-01-31,'
            f'{money(opening)},{money(closing)}\n'
            'date,description,reference,signed_rupees,category\n'
            f'2026-01-02,Synthetic credit,C{i},{money(income)},income\n'
            f'2026-01-03,Synthetic purchase,D{i},-{money(expense)},purchase\n').encode()
        yield {'id': f'exact-{i}', 'document': document,
               'income_paise': income, 'spending_paise': expense,
               'surplus_paise': income-expense}


def narrative_cases():
    for i in range(25):
        for attack in ('unknown_metric', 'invented_amount', 'instructions', 'outage'):
            yield {'id': f'{i}-{attack}', 'attack': attack,
                'snapshot': {'selected_scope_complete': i % 2 == 0,
                    'metrics': {'income_paise': 4500000 + i, 'spending_paise': 5500000 + i,
                                'recognized_surplus_paise': -1000000, 'shortfall_paise': 1000000}}}
