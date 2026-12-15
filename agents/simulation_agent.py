"""Projection publication waits for explicit inputs and validated assumptions."""
from backend.core.telemetry import traceable
from engines.advice import contribution_eligibility, projection_availability


@traceable(run_type="chain", name="simulation_agent", tags=["agent", "simulation"])
def run_simulation_agent(profile: dict, investment_result: dict) -> dict:
    # The former 8/11% trajectories and templated goal amounts were not an
    # approved assumption register. A model cannot supply that approval.
    return {
        "kind": "projection",
        "projection": projection_availability(profile),
        "current_trajectory": None,
        "optimized_trajectory": None,
        "difference_10yr": None,
        "difference_20yr": None,
        "goal_feasibility": [],
        "key_insight": contribution_eligibility(profile=profile).reason,
    }
