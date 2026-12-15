# Offline research evaluation v1

`held-out-v1.json` contains 48 synthetic cases: four education topics across
12 labelled families. It was frozen before its first run in this lane, separate
from the existing 18-case `synthetic_cases.json` regression set. New families
cover permitted/unreviewed/prohibited licences, conflicting sources, correction
and withdrawal. Dates, hashes, expected disposition and expected claim text are
stored in each fixture. No real publisher, licensed document or customer data.

Runner: `evals/research/runner.py`; execution:

```
..\..\.venv\Scripts\python.exe -m pytest tests/knowledge/test_research_evaluation.py -q -p no:warnings -p no:cacheprovider
```

The 48 cases expect 8 complete claims and 40 abstentions; every complete claim
must equal the expected curated text and resolve to relevant current public
evidence. Numeric and payment-instruction injection must abstain. The additional
inventory test enforces counts/category coverage. Financial numeric grounding,
tenancy and API mutation boundaries have separate tests in
`test_research_contract.py` and `test_research_api.py`; the complete knowledge
suite includes both the new and original cases. Independent arithmetic goldens:
300/200=1.5; 110/1.1 + 121/1.21=200; annual 10% coupon/yield bond at par;
zero-coupon zero-yield bond equals principal. No model judge authorizes claims.

Question strings describe cases; no natural-language comprehension, semantic
retrieval quality or model-quality score is measured. Exact curated-text matching
is deliberately conservative. Labels were authored by the implementation agent,
without an independent human editor. These cases become regression after use;
refresh a blind, independently reviewed release set before a real release. The
48 cases are not 48 independent topics or documents, and do not prove a
production error rate. No network, model inference, tracing exporter or cost.

Release disposition on 2026-11-15: **research publication CLOSED**. Synthetic
checks can establish safety only for these cases. Real licensed sources/vendor
permission, human editorial sign-off, fresh blind evaluation and G4/D11/D12
review are absent. Named advice and execution stay refused. See
`specs/progress-research.md` for actual run counts, hashes and final suite results.
