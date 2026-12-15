# Owner decisions for the free pilot (2026-12-12)

These are the owner's choices. None of them has had legal or tax review.

| Topic | Decision | Where it lives |
|---|---|---|
| Bank statements | The owner's own account. A redacted 2 to 3 month CSV (and PDF for reference) comes later. The app reads CSV and text, not PDF. | Not started |
| Testing | 3 to 5 friends or family, 30 minutes each | `docs/testing/pilot-test-script.md` |
| Tax | Off for the pilot | Already closed outside tests (`backend/services/tax_service.py`) |
| Moderate risk | No suggested split, percentages or monthly plan | `engines/advice.py` |
| Retention | 30 days for statement files and backups, 5 minutes for download links | `backend/core/config.py`, `render.yaml` |
| Privacy notice | Owner as an individual, with a support email and city; owner handles complaints | `docs/legal-drafts/` (placeholders to fill) |
| Hosting | Render, paid plan | `render.yaml`, `docs/operations/render-deployment.md` |
| Support | The owner, by email, reply within 1 to 2 days | `docs/legal-drafts/` |
| Price and access | Free and invite-only until March 2027; an educational tool, not advice | `SIGNUP_INVITE_ONLY`, sign-up screen |

Still open:

* Low and high risk levels still show a suggested split. Only moderate was decided.
* A lawyer or college legal cell must check the SEBI question before any public launch.
* The March 2027 end date is a promise in text. The code does not switch anything off on that date.
