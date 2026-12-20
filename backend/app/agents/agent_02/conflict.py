"""Bounded conflict resolution: enumerate feasible allocations, score, select.

The deterministic engine defines the allowed decision space and computes a
reproducible ranking. The LLM may choose only from that space; its choice is
validated again before execution. No optimization dependency is required for
the bounded team sizes supported here.
"""

from __future__ import annotations

from datetime import date, timedelta
from itertools import combinations
from typing import Any, Optional

from app.agents.agent_02.schemas import CandidateView
from app.repositories.leave_repository import LeaveRepository, get_leave_repository

DEFAULT_WEIGHTS = {
    "submission_time": 0.4,
    "historical_fairness": 0.3,
    "flexibility": 0.2,
    "coverage_impact": 0.1,
}


class ConflictResolutionEngine:
    def __init__(self, repository: Optional[LeaveRepository] = None) -> None:
        self.repository = repository or get_leave_repository()

    def _dates(self, request: Any) -> list[date]:
        start, end = request.start_date, request.end_date
        days: list[date] = []
        current = start
        while current <= end:
            days.append(current)
            current += timedelta(days=1)
        return days

    def feasible_allocations(
        self,
        requests: list[Any],
        capacity_per_day: int,
        weights: Optional[dict[str, float]] = None,
    ) -> list[dict[str, Any]]:
        """Enumerate subsets of requests that fit coverage on every date."""
        if capacity_per_day < 0:
            return []
        active = [r for r in requests if getattr(r, "status", "SUBMITTED") != "CANCELLED"]
        best: list[dict[str, Any]] = []
        for size in range(len(active), 0, -1):
            for subset in combinations(active, size):
                counts: dict[date, int] = {}
                for request in subset:
                    for day in self._dates(request):
                        counts[day] = counts.get(day, 0) + 1
                if any(count > capacity_per_day for count in counts.values()):
                    continue
                best.append(
                    {
                        "request_ids": sorted(r.request_id for r in subset),
                        "requests": list(subset),
                    }
                )
            if best:
                break
        return best

    def score(
        self,
        allocation: dict[str, Any],
        weights: Optional[dict[str, float]] = None,
    ) -> float:
        w = dict(DEFAULT_WEIGHTS)
        if weights:
            w.update({k: float(v) for k, v in weights.items() if k in w})
        requests = allocation["requests"]
        sorted_by_time = sorted(requests, key=lambda r: (r.submitted_at, r.request_id))
        time_scores = {
            r.request_id: 1.0 - (index / max(1, len(sorted_by_time)))
            for index, r in enumerate(sorted_by_time)
        }
        score = 0.0
        for request in requests:
            fairness = self._fairness_score(request.employee_id, request.type_code)
            flexibility = 1.0 if getattr(request, "flexible", False) else 0.5
            score += (
                w["submission_time"] * time_scores.get(request.request_id, 0.5)
                + w["historical_fairness"] * fairness
                + w["flexibility"] * flexibility
                + w["coverage_impact"] * 1.0
            )
        # Prefer allocations that approve more requests by a small bonus.
        return round(score + 0.01 * len(requests), 6)

    def _fairness_score(self, employee_id: str, type_code: str) -> float:
        try:
            entries = self.repository.ledger_entries(employee_id, type_code)
            used = sum(
                e.get("delta_consumed", 0.0)
                for e in entries
                if e.get("entry_type") == "CONSUME"
            )
        except Exception:
            return 0.5
        return round(max(0.0, 1.0 - used / 30.0), 4)

    def rank(
        self,
        allocations: list[dict[str, Any]],
        weights: Optional[dict[str, float]] = None,
    ) -> list[dict[str, Any]]:
        scored = []
        for allocation in allocations:
            item = dict(allocation)
            item["score"] = self.score(allocation, weights)
            scored.append(item)
        scored.sort(
            key=lambda item: (
                -item["score"],
                tuple(item["request_ids"]),
            )
        )
        return scored

    def candidate_views(self, ranked: list[dict[str, Any]]) -> list[CandidateView]:
        views: list[CandidateView] = []
        for index, allocation in enumerate(ranked, start=1):
            views.append(
                CandidateView(
                    candidate_id=f"cand_{index}",
                    employee_ref=f"employee_{index}",
                    requested_start=str(allocation["requests"][0].start_date),
                    requested_end=str(allocation["requests"][0].end_date),
                    deterministic_score=float(allocation["score"]),
                    reasons=[
                        f"feasible allocation of {len(allocation['request_ids'])} request(s)",
                        f"score={allocation['score']}",
                    ],
                )
            )
        return views

    @staticmethod
    def validate_selection(
        selected_candidate_id: str, candidates: list[CandidateView]
    ) -> bool:
        return any(c.candidate_id == selected_candidate_id for c in candidates)
