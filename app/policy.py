from dataclasses import dataclass
from app.schemas import ShipmentPayload


@dataclass
class Decision:
    status: str
    recommendation: str
    context: list[str]


def evaluate(payload: ShipmentPayload, context: list[str]) -> Decision:
    """Illustrative rules only; real thresholds must come from approved product SOPs."""
    product = payload.product_type.lower()
    if product in {"vaccine", "biologic", "vaccines", "biologics"}:
        low, high = 2.0, 8.0
        product_label = "vaccine/biologic"
    elif product == "insulin":
        # Simplified demonstration threshold, not an insulin product label or release criterion.
        low, high = 2.0, 8.0
        product_label = "insulin"
    else:
        # Unknown product classes are escalated instead of silently assumed safe.
        return Decision(
            status="REVIEW_REQUIRED",
            recommendation=f"Product type '{payload.product_type}' has no configured demo policy. Quarantine/hold and request qualified human review; do not release based on this demo.",
            context=context,
        )

    if payload.temperature < low or payload.temperature > high:
        return Decision(
            status="CRITICAL_ALERT",
            recommendation=(
                f"Temperature {payload.temperature:.1f}°C is outside the illustrative "
                f"{low:.1f}–{high:.1f}°C range for {product_label}. Place shipment on hold "
                "and escalate to the responsible quality team for assessment. This demo does not authorize product release."
            ),
            context=context,
        )
    return Decision(
        status="NORMAL",
        recommendation=(
            f"Temperature {payload.temperature:.1f}°C is within the illustrative "
            f"{low:.1f}–{high:.1f}°C range for {product_label}. Continue monitoring and follow the approved SOP."
        ),
        context=context,
    )
