"""Availability contract shared by credit retrieval and reward consumers."""


def unknown_credit_spend() -> dict:
    return {
        "status": "unavailable",
        "reason_code": "monthly_credit_spend_unknown",
        "reason": (
            "Monthly credit spend is unknown. Card recommendations and reward "
            "estimates are withheld until you provide an amount or explicitly choose none."
        ),
        "missing_inputs": ["monthly_credit_spend"],
    }


def unknown_reward_estimates() -> dict:
    return {
        **unknown_credit_spend(),
        "nry_percent": None,
        "annual_reward_earned": None,
        "net_savings": None,
        "redemption_cost": None,
    }
