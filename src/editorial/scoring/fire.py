"""Fire editorial scoring."""



from __future__ import annotations



from ._shared import EditorialScore, _build_score
from src.editorial.thresholds import get_threshold



def score_fire_event(confidence: int, frp: float, *, region: str = "") -> EditorialScore:
    severity = 42 + min(frp, 1800) / 18
    novelty = 54 + (8 if frp >= 800 else 0)
    timeliness = 94
    confidence_score = 45 + confidence * 0.55
    shareability = 46 + min(frp, 1400) / 28 + (8 if confidence >= 95 else 0)
    reasons = []
    if frp >= 1000:
        reasons.append("high satellite-estimated fire radiative power")
    if confidence >= 95:
        reasons.append("high-confidence satellite detection")
    if region and region != "Unknown":
        reasons.append(f"clear location hook: {region}")
    return _build_score(
        "fire",
        severity=severity,
        novelty=novelty,
        timeliness=timeliness,
        confidence=confidence_score,
        shareability=shareability,
        sensitivity=34,
        threshold=get_threshold("fire"),
        reasons=reasons or ["satellite thermal detection"],
    )

def score_fire_footprint(
    hectares: float,
    tier: int,
    *,
    region: str = "",
    has_name: bool = False,
) -> EditorialScore:
    """Score a tier crossing using the reported incident size and name."""
    severity = 58 + tier * 6 + min(hectares, 1_500_000) / 30_000
    novelty = 52 + tier * 4
    timeliness = 88
    confidence_score = 82  # NIFC WFIGS is authoritative
    shareability = 58 + tier * 5 + (10 if has_name else 0)
    reasons = [f"reported incident size: {int(hectares):,} ha (approx.)"]
    if has_name:
        reasons.append("named fire complex")
    if region and region != "Unknown":
        reasons.append(f"location hook: {region}")
    return _build_score(
        "fire_footprint",
        severity=severity,
        novelty=novelty,
        timeliness=timeliness,
        confidence=confidence_score,
        shareability=shareability,
        sensitivity=34,
        threshold=get_threshold("fire_footprint"),
        reasons=reasons,
    )
