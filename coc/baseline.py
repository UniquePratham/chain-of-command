"""Single-agent baseline.

Same prompt, same model profile, same declared tool access. One call, no team.
This exists so the comparison the brief asks for is reproducible rather than
asserted.
"""

from __future__ import annotations

import time

from .models import RunMetrics, RunResult, RunStatus
from .providers import Provider, redact

BASELINE_SYSTEM = """You are a single assistant answering the user's task in one pass.
Be accurate and complete. Where you are unsure, say so explicitly.
"""


async def run_baseline(
    provider: Provider, prompt: str, run_id: str, *, model_profile: str = "mock"
) -> RunResult:
    started = time.perf_counter()
    result = RunResult(run_id=run_id, prompt=prompt, model_profile=model_profile)
    metrics = RunMetrics()
    try:
        completion = await provider.complete(BASELINE_SYSTEM, prompt)
        metrics.model_calls = 1
        metrics.prompt_tokens = completion.prompt_tokens
        metrics.completion_tokens = completion.completion_tokens
        result.answer = completion.text.strip()
        result.status = RunStatus.COMPLETED
    except Exception as exc:  # noqa: BLE001
        result.status = RunStatus.FAILED
        result.error = redact(f"{type(exc).__name__}: {exc}")
    finally:
        metrics.wall_clock_seconds = round(time.perf_counter() - started, 6)
        result.metrics = metrics
    return result


def compare(team: RunResult, baseline: RunResult) -> dict:
    """Paired comparison. Reports resource cost honestly, including when the
    team used more of it.
    """
    return {
        "prompt": team.prompt,
        "model_profile": team.model_profile,
        "team": {
            "status": team.status.value,
            "claims_total": team.metrics.claims_total,
            "claims_accepted": team.metrics.claims_accepted,
            "claims_unresolved": team.metrics.claims_unresolved,
            "evidence_coverage": round(team.metrics.evidence_coverage, 3),
            "model_calls": team.metrics.model_calls,
            "total_tokens": team.metrics.total_tokens,
            "wall_clock_seconds": team.metrics.wall_clock_seconds,
            "agents_created": team.metrics.agents_created,
            "messages_sent": team.metrics.messages_sent,
            "review_rounds": team.metrics.review_rounds,
        },
        "baseline": {
            "status": baseline.status.value,
            "model_calls": baseline.metrics.model_calls,
            "total_tokens": baseline.metrics.total_tokens,
            "wall_clock_seconds": baseline.metrics.wall_clock_seconds,
        },
        "cost_ratio": {
            "model_calls": _ratio(team.metrics.model_calls, baseline.metrics.model_calls),
            "tokens": _ratio(team.metrics.total_tokens, baseline.metrics.total_tokens),
            "wall_clock": _ratio(
                team.metrics.wall_clock_seconds, baseline.metrics.wall_clock_seconds
            ),
        },
        "note": (
            "The baseline produces no claim/evidence records, so evidence coverage is "
            "not comparable across the two arms. Quality must be scored blind by a "
            "rubric, not inferred from these counters."
        ),
    }


def _ratio(a: float, b: float) -> float | None:
    if not b:
        return None
    return round(a / b, 2)
