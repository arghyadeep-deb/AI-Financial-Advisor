"""Analysis orchestration (T105 / T106; FR-001..FR-005, FR-007).

* Every run is an ``Analysis`` row: owner, kind, status, profile revision,
  rule version, timestamps and per-section provenance.
* Inputs come from ONE canonical ``FinanceSnapshot``; ``output_guard``
  enforces it on whatever agents/models returned.
* Scenario runs (``scenario`` overrides) never write the saved profile.
* A run that finishes after the saved profile moved to a newer revision is
  stored as ``superseded`` and never becomes current state.
* "Latest" is chosen per section by recency, not by preferring full runs.
"""
import logging
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from agents.graph_executor import GraphExecutor
from backend.core.money import paise_to_float
from backend.models.models import Analysis, FinancialProfile, FinancialState
from backend.services import output_guard
from backend.services.profile_service import (ProfileService, assumed_zero_inputs, input_notes,
                                              snapshot_for, to_agent_dict)
from engines.cashflow import RULE_VERSION
from engines.advice import contribution_eligibility, saved_contribution_eligibility
from engines.financial_health_engine import FinancialHealthEngine

log = logging.getLogger("advisor.analysis")


def section_summary(section_status: dict) -> str:
    """One short line per run for the server log: each section's status, source and reason. No figures."""
    parts = []
    for name, v in sorted((section_status or {}).items()):
        if name == "_meta" or not isinstance(v, dict):
            continue
        why = v.get("reason") or (v.get("narrative") or {}).get("narrative_rejected")
        parts.append(f"{name}={v.get('status')}/{v.get('source')}" + (f"({why})" if why else ""))
    return " ".join(parts)


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)



# "37/100 (D)", "37.0/100", "37 / 100 (B+)": the score phrase inside a saved summary.
_SCORE_PHRASE = re.compile(r"\b\d+(?:\.\d+)?\s*/\s*100(?:\s*\((?:[A-F][+-]?|N/A)\))?")

class AnalysisService:

    VALID_TYPES = [
        "full", "quick", "health", "investment",
        "credit", "optimizer", "simulation",
        "rebalance", "summary",
    ]

    def __init__(self, db: Session):
        self.db = db
        self.executor = GraphExecutor()

    # ── run ───────────────────────────────────────────────────────────────
    def run(self, analysis_type: str, user_id: int, scenario: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if analysis_type not in self.VALID_TYPES:
            raise HTTPException(status_code=400,
                                detail=f"Invalid analysis_type. Must be one of: {self.VALID_TYPES}")
        profile = ProfileService(self.db).get(user_id)
        if not profile:
            raise HTTPException(status_code=400,
                                detail="Complete your financial profile at POST /profile before running analysis.")

        # Explicit null overrides mean "unknown"; only absent keys use saved values.
        overrides = dict(scenario or {})
        is_scenario = bool(overrides)
        snapshot = snapshot_for(profile, overrides)          # raises ProfileIncomplete (422) if unknown inputs
        if not is_scenario:
            from backend.services.finance_snapshot_service import current_snapshot
            snapshot = current_snapshot(self.db, user_id) or snapshot
        started_revision = profile.revision

        agent_profile = to_agent_dict(profile, overrides)
        if snapshot.coverage.startswith('observed_ledger'):
            agent_profile['monthly_income'] = paise_to_float(snapshot.income_paise)
            agent_profile['monthly_expenses'] = paise_to_float(snapshot.expenses_paise)
        agent_profile["available_monthly_contribution"] = (
            paise_to_float(snapshot.available_contribution_paise)
            if snapshot.available_contribution_paise is not None else None)
        agent_profile["monthly_shortfall"] = paise_to_float(snapshot.shortfall_paise)
        if "existing_investments" not in overrides:
            self._count_saved_funds(user_id, agent_profile)
        self._attach_tax_regime(user_id, agent_profile)

        record = Analysis(
            id=str(uuid.uuid4()), user_id=user_id, kind=analysis_type, status="running",
            profile_revision=started_revision, rule_version=f"{RULE_VERSION}/{output_guard.GUARD_VERSION}",
            is_scenario=is_scenario, started_at=_now(), snapshot=snapshot.to_dict())
        self.db.add(record)
        self.db.commit()

        log.info("analysis start id=%s kind=%s revision=%s scenario=%s",
                 record.id, analysis_type, started_revision, is_scenario)

        try:
            # Model-written wording leaves the app only with the user's model_inference choice;
            # otherwise every agent uses its rules-based fallback. The numbers are the same either way.
            from agents._llm_json import model_consent
            from backend.services.consent_service import allowed as consent_allowed
            with model_consent(consent_allowed(self.db, user_id, "model_inference")):
                if analysis_type == "full":
                    output = self.executor.execute_full_analysis(agent_profile)
                elif analysis_type == "quick":
                    output = self.executor.execute_quick_analysis(agent_profile)
                else:
                    output = self.executor.execute_single(analysis_type, agent_profile)
            results = output.get("results", {})
            errors = output.get("errors", {})
            engine_health = FinancialHealthEngine().calculate(agent_profile) if "health" in results else None
            results, section_status, status = output_guard.enforce(
                results, errors, snapshot, agent_profile, engine_health)
            if not is_scenario:
                results = output_guard.apply_goal_tracking(results, self._goal_tracking(user_id))
                if self._no_plan_goals(user_id):
                    results = output_guard.apply_no_plan_goals(results)
            log.info("analysis id=%s status=%s sections=%s", record.id, status, section_summary(section_status))
        except Exception as exc:                              # never leave a run "running"
            log.exception("analysis failed id=%s", record.id)
            record.status = "failed"
            record.completed_at = _now()
            record.errors = {"analysis": type(exc).__name__}
            self.db.commit()
            raise HTTPException(status_code=500, detail="Analysis failed. Please try again.")

        # Stale-completion check: re-read the CURRENT revision.
        self.db.expire_all()
        current = ProfileService(self.db).get(user_id)
        stale = (not is_scenario) and current is not None and current.revision != started_revision
        if not is_scenario:
            from backend.services.finance_snapshot_service import sources_changed
            stale = stale or sources_changed(self.db, user_id, snapshot.to_dict())
        if snapshot.coverage.startswith('observed_ledger') and status == 'complete':
            status = 'partial'
        record.status = "superseded" if stale else status
        record.completed_at = _now()
        record.results = results
        record.errors = {k: str(v)[:200] for k, v in errors.items()}
        record.section_status = section_status
        self.db.commit()

        if not stale and not is_scenario and "health" in results and not snapshot.coverage.startswith('observed_ledger'):
            h = results["health"]
            self._update_state(user_id, h.get("overall_score"), snapshot, started_revision)

        return {
            "analysis_id": record.id,
            "success": record.status == "complete",
            "status": record.status,
            "results": results,
            "errors": record.errors,
            "is_scenario": is_scenario,
            "profile_revision": started_revision,
            "stale": stale,
            "section_status": section_status,
            "snapshot": snapshot.to_dict(),
            # Blank optional balances counted as 0 for this run, and what each affects.
            "assumed_zero_inputs": input_notes(assumed_zero_inputs(profile, overrides)),
        }

    # ── read ──────────────────────────────────────────────────────────────
    def get_last(self, user_id: int) -> Dict[str, Any]:
        """Latest result per section (by recency) across non-scenario runs."""
        profile = ProfileService(self.db).get(user_id)
        current_rev = profile.revision if profile else None
        from backend.services.finance_snapshot_service import sources_changed, current_snapshot
        current_eligibility = contribution_eligibility(snapshot=current_snapshot(self.db, user_id))
        rows: List[Analysis] = (
            self.db.query(Analysis)
            .filter(Analysis.user_id == user_id, Analysis.is_scenario.is_(False),
                    Analysis.status.in_(["complete", "degraded", "partial", "superseded"]))
            .order_by(Analysis.completed_at.desc(), Analysis.started_at.desc())
            .all())
        if not rows:
            return {}
        # A late-finishing run for an old revision must not displace results for the current one.
        rows.sort(key=lambda r: (bool(current_rev is not None and r.profile_revision != current_rev)
                                 or sources_changed(self.db, user_id, r.snapshot)))
        merged: Dict[str, Any] = {}
        meta: Dict[str, Any] = {}
        sect_status: Dict[str, Any] = {}
        by_kind: Dict[str, Any] = {}
        for r in rows:                                      # newest first
            by_kind.setdefault(r.kind, {
                "analysis_id": r.id, "status": r.status, "profile_revision": r.profile_revision,
                "completed_at": r.completed_at.isoformat() if r.completed_at else None})
            for name, res in (r.results or {}).items():
                if name not in merged:
                    eligibility = saved_contribution_eligibility(r.snapshot)
                    if eligibility.eligible and not current_eligibility.eligible:
                        eligibility = current_eligibility
                    merged[name] = output_guard.saved_section_view(name, res, eligibility)
                    meta[name] = {"analysis_id": r.id, "profile_revision": r.profile_revision,
                                  "stale": (current_rev is not None and r.profile_revision != current_rev) or sources_changed(self.db, user_id, r.snapshot),
                                  "completed_at": r.completed_at.isoformat() if r.completed_at else None}
                    meta[name]["publication"] = {
                        "status": "withheld" if merged[name] != res else "checked",
                        "guard_version": output_guard.GUARD_VERSION,
                        "reason": eligibility.reason, "stored_record_unchanged": True}
                    sect_status[name] = (r.section_status or {}).get(name, {})
        self._sync_summary_score(merged, meta)
        # Goals can change after a run: the view follows the current goal check (stored record unchanged).
        merged = output_guard.apply_goal_tracking(merged, self._goal_tracking(user_id))
        if self._no_plan_goals(user_id):
            merged = output_guard.apply_no_plan_goals(merged)
        newest = rows[0]
        return {
            "results": merged,
            "analysis_id": newest.id,
            "status": newest.status,
            "profile_revision": newest.profile_revision,
            "current_revision": current_rev,
            "stale": any(m["stale"] for m in meta.values()),
            "completed_at": newest.completed_at,
            "section_status": {**sect_status, "_meta": meta},
            "by_kind": by_kind,
            "snapshot": newest.snapshot or {},
            "assumed_zero_inputs": input_notes(assumed_zero_inputs(profile)) if profile else [],
        }

    def _attach_tax_regime(self, user_id: int, agent_profile: Dict[str, Any]) -> None:
        """The lower regime from the saved Tax (preview) estimate, so the Portfolio plan
        never pushes 80C products when the new regime (no 80C deduction) is lower."""
        try:
            from backend.services import tax_suggestions_service
            est = tax_suggestions_service.saved_estimate(self.db, user_id)
        except Exception:                                   # the plan never fails on the tax preview
            log.warning("tax estimate unavailable for plan rules", exc_info=True)
            return
        if not est or est.get("status") != "estimate":
            return
        agent_profile["tax_regime"] = est.get("lower_regime")
        diff = est.get("difference_old_minus_new_paise")
        if isinstance(diff, int):
            agent_profile["tax_regime_saving_rupees"] = abs(diff) // 100

    def _no_plan_goals(self, user_id: int) -> bool:
        """Goal tracking is on and no goal is saved in Plan, so the summary must not speak of goals as set up."""
        from backend.services import goal_tracking_service
        return goal_tracking_service.no_saved_goals(self.db, user_id)

    def _goal_tracking(self, user_id: int):
        """The checked goal tracking while it is switched on (pilot preview), else None."""
        from backend.services import goal_tracking_service
        return goal_tracking_service.checked_summary(self.db, user_id)

    @staticmethod
    def _sync_summary_score(merged: Dict[str, Any], meta: Dict[str, Any]) -> None:
        """Keep the Summary's score in step with a newer health-only run.

        Running "Analyse saved profile" on Health saves only the health section, so the
        merged report could say 37/100 in Summary and 59/100 in Financial health. The
        stored record is left as it was; only the merged view takes the newer score.
        """
        summary, health = merged.get("summary"), merged.get("health")
        s_meta, h_meta = meta.get("summary"), meta.get("health")
        if not (isinstance(summary, dict) and isinstance(health, dict) and s_meta and h_meta):
            return
        if s_meta.get("analysis_id") == h_meta.get("analysis_id"):
            return
        if (h_meta.get("completed_at") or "") <= (s_meta.get("completed_at") or ""):
            return
        score, grade = health.get("overall_score"), health.get("grade")
        if score is None:
            return
        shown = str(round(score)) if isinstance(score, (int, float)) else str(score)
        label = f"{shown}/100 ({grade})" if grade else f"{shown}/100"
        summary = dict(summary)
        text = summary.get("executive_summary")
        if isinstance(text, str):
            new_text, count = _SCORE_PHRASE.subn(label, text, count=1)
            summary["executive_summary"] = new_text if count else f"Your financial health score is {label}. {text}".strip()
        summary["health_score"], summary["grade"] = score, grade
        merged["summary"] = summary
        s_meta["score_from_analysis_id"] = h_meta.get("analysis_id")

    def get_state(self, user_id: int) -> Dict[str, Any]:
        profile = ProfileService(self.db).get(user_id)
        state = self.db.query(FinancialState).filter(FinancialState.user_id == user_id).first()
        current_rev = profile.revision if profile else None
        declared = paise_to_float(profile.existing_investments_paise) if profile else None
        if not state or state.health_score_known is None:
            return {
                "health_score": None, "portfolio_value": declared, "monthly_savings_rate": None,
                "last_updated": None, "profile_revision": current_rev, "health_score_revision": None,
                "stale": False,
                "message": "No analysis run yet. Run POST /analysis first.",
            }
        known = bool(state.health_score_known)
        return {
            "health_score": state.health_score if known else None,
            "portfolio_value": declared,
            "monthly_savings_rate": state.monthly_savings_rate,
            "last_updated": state.last_updated,
            "profile_revision": current_rev,
            "health_score_revision": state.health_score_revision,
            "stale": state.health_score_revision is not None and state.health_score_revision != current_rev,
            "message": None,
        }

    # ── internals ─────────────────────────────────────────────────────────
    def _count_saved_funds(self, user_id: int, agent_profile: Dict[str, Any]) -> None:
        """Pilot preview: let "investments so far" include the priced value of saved holdings (Current values:
        AMFI NAV for funds, else the owner's dated price). The larger of the typed profile figure and that value
        is used, never the sum, because people often type a total that already includes those funds."""
        try:
            from backend.services import current_values_service
            values = current_values_service.current_values(self.db, user_id)
        except Exception:                                      # preview off, no holdings or no prices: profile only
            return
        known = values.get("known_value_paise")
        if type(known) is not int or known <= 0:
            return
        held = paise_to_float(known)
        if held > (agent_profile.get("existing_investments") or 0):
            agent_profile["existing_investments"] = held
            agent_profile["investments_source"] = "saved_holdings"

    def _update_state(self, user_id: int, score: Optional[float], snapshot, revision: int) -> None:
        """Persist the latest health score.  ``portfolio_value`` is NOT written:
        observed holdings are read from the profile, projections never land here."""
        if self.db.query(FinancialState).filter(FinancialState.user_id == user_id).first() is None:
            self.db.add(FinancialState(user_id=user_id, portfolio_value=0))
            self.db.commit()
        known = isinstance(score, (int, float))
        rate = (snapshot.surplus_paise / snapshot.income_paise * 100) if snapshot.income_paise else 0.0
        current_rev = (select(FinancialProfile.revision)
                       .where(FinancialProfile.user_id == user_id).scalar_subquery())
        # ONE statement: only write if the profile is still at this run's revision and no newer run
        # already wrote state.  Validation and write cannot be separated by another request.
        self.db.execute(
            update(FinancialState)
            .where(FinancialState.user_id == user_id,
                   current_rev == revision,
                   or_(FinancialState.health_score_revision.is_(None),
                       FinancialState.health_score_revision <= revision))
            .values(health_score=round(float(score), 1) if known else None,
                    health_score_known=known, health_score_revision=revision,
                    monthly_savings_rate=round(rate, 2),     # signed: a deficit stays negative
                    last_updated=_now()))
        self.db.commit()
