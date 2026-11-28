from __future__ import annotations

from dataclasses import dataclass, field

from app.models import CandidateFinding


@dataclass
class PlantedBug:
    type: str
    category: str
    line: int
    alt_lines: list[int] = field(default_factory=list)

@dataclass
class MatchResult:
    true_positives: int
    false_positives: int
    false_negatives: int
    matched: list[tuple[PlantedBug, CandidateFinding]] = field(default_factory=list)
    unmatched_findings: list[CandidateFinding] = field(default_factory=list)
    unmatched_bugs: list[PlantedBug] = field(default_factory=list)

    @property
    def precision(self) -> float:
        denom = self.true_positives + self.false_positives
        return self.true_positives / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.true_positives + self.false_negatives
        return self.true_positives / denom if denom else 1.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return (2 * p * r / (p + r)) if (p + r) else 0.0


def match_findings(
    bugs: list[PlantedBug],
    findings: list[CandidateFinding],
    file_path: str,
    line_tolerance: int = 2,
) -> MatchResult:
    """Greedily matches planted bugs to detected findings for the same file:
    a bug is considered caught if some not-yet-claimed finding's
    diff_position is within `line_tolerance` lines of the bug's planted
    line. Each finding can satisfy at most one bug. Findings for other files
    are ignored (out of scope for this fixture). Category/type are not part
    of the match criterion since the model's free-text `category` field has
    no fixed taxonomy to compare against ours.
    """
    remaining = [f for f in findings if f.file_path == file_path]
    matched: list[tuple[PlantedBug, CandidateFinding]] = []
    unmatched_bugs: list[PlantedBug] = []

    for bug in bugs:
        best: CandidateFinding | None = None
        best_distance: int | None = None
        for f in remaining:
            distance = min(abs(f.diff_position - l) for l in [bug.line, *bug.alt_lines])
            if distance <= line_tolerance and (best_distance is None or distance < best_distance):
                best = f
                best_distance = distance
        if best is not None:
            matched.append((bug, best))
            remaining.remove(best)
        else:
            unmatched_bugs.append(bug)

    return MatchResult(
        true_positives=len(matched),
        false_positives=len(remaining),
        false_negatives=len(unmatched_bugs),
        matched=matched,
        unmatched_findings=remaining,
        unmatched_bugs=unmatched_bugs,
    )
