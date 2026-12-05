"""Editorial helpers for signal scoring and draft selection."""

from typing import TYPE_CHECKING

from src.editorial.approval import ApprovalPolicy
from src.editorial.candidates import CandidateBundle, CandidateScore, DraftCandidate

if TYPE_CHECKING:
    from src.editorial.scoring import EditorialScore

__all__ = [
    "ApprovalPolicy",
    "CandidateBundle",
    "CandidateScore",
    "DraftCandidate",
    "EditorialScore",
]


def __getattr__(name: str) -> type["EditorialScore"]:
    if name == "EditorialScore":
        # Preview readers use the saved score without importing the bot's scorers.
        from src.editorial.scoring import EditorialScore

        return EditorialScore
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
