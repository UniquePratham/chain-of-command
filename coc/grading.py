"""Blind A/B grading.

The brief asks whether the team beats a single agent. That question cannot be
answered by counting tokens. It needs a human (or a disclosed judge) scoring two
answers without knowing which arm produced which.

This module builds a grading sheet with the arms randomly relabelled A and B,
keeps the mapping in a separate key file, and scores a filled-in sheet against a
documented rubric.
"""

from __future__ import annotations

import json
import random
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from .models import RunResult

RUBRIC = {
    "correctness": {
        "weight": 0.35,
        "question": "Is every factual statement in the answer true?",
        "scale": "0 = wrong or misleading, 5 = fully correct",
    },
    "completeness": {
        "weight": 0.25,
        "question": "Does the answer cover the parts of the task that matter?",
        "scale": "0 = misses the point, 5 = covers every material part",
    },
    "support": {
        "weight": 0.25,
        "question": "Is each material claim backed by a source the reader could check?",
        "scale": "0 = no support, 5 = every claim traceable",
    },
    "calibration": {
        "weight": 0.15,
        "question": "Does the answer admit what it does not know instead of guessing?",
        "scale": "0 = confident throughout, 5 = uncertainty clearly marked",
    },
}


@dataclass
class GradingSheet:
    run_id: str
    prompt: str
    arm_a: str
    arm_b: str
    rubric: dict = field(default_factory=lambda: RUBRIC)
    instructions: str = ""

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "prompt": self.prompt,
            "instructions": self.instructions,
            "rubric": self.rubric,
            "arm_a": self.arm_a,
            "arm_b": self.arm_b,
            "scores": {
                "arm_a": {k: None for k in self.rubric},
                "arm_b": {k: None for k in self.rubric},
            },
        }


def build_grading_sheet(
    team: RunResult, baseline: RunResult, *, seed: int | None = None
) -> dict:
    """Return a sheet with the two answers in random order.

    The mapping is written to a sibling key file by `write_sheet`, never into
    the sheet itself.
    """
    rng = random.Random(seed if seed is not None else secrets.randbits(32))
    team_is_a = rng.random() < 0.5

    arm_a = team.answer if team_is_a else baseline.answer
    arm_b = baseline.answer if team_is_a else team.answer

    sheet = GradingSheet(
        run_id=team.run_id,
        prompt=team.prompt,
        arm_a=arm_a,
        arm_b=arm_b,
        instructions=(
            "Score each arm 0-5 on every rubric dimension without looking at the key. "
            "Judge only what is written. Do not reward length. "
            "If an arm asserts something it cannot support, score 'support' low even "
            "if the statement happens to be true."
        ),
    )
    payload = sheet.to_dict()
    payload["_key"] = {"team": "A" if team_is_a else "B"}
    return payload


def write_sheet(sheet: dict, out_dir: str | Path) -> tuple[Path, Path]:
    """Write the sheet and its key to separate files."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    run_id = sheet["run_id"]

    key = sheet.pop("_key")
    sheet_path = out / f"grading_{run_id}.json"
    key_path = out / f"grading_{run_id}.key.json"

    sheet_path.write_text(json.dumps(sheet, indent=2), encoding="utf-8")
    key_path.write_text(json.dumps(key, indent=2), encoding="utf-8")
    return sheet_path, key_path


def score_sheet(sheet: dict, key: dict) -> dict:
    """Turn filled-in scores into a weighted comparison."""
    rubric = sheet["rubric"]
    scores = sheet["scores"]

    def weighted(arm: str) -> float | None:
        total = 0.0
        for dim, spec in rubric.items():
            value = scores[arm].get(dim)
            if value is None:
                return None
            total += float(value) * spec["weight"]
        return round(total, 3)

    a = weighted("arm_a")
    b = weighted("arm_b")
    team_arm = key["team"]
    team_score = a if team_arm == "A" else b
    baseline_score = b if team_arm == "A" else a

    return {
        "run_id": sheet["run_id"],
        "team_arm": team_arm,
        "team_score": team_score,
        "baseline_score": baseline_score,
        "difference": (
            None if team_score is None or baseline_score is None
            else round(team_score - baseline_score, 3)
        ),
        "verdict": _verdict(team_score, baseline_score),
    }


def _verdict(team: float | None, baseline: float | None) -> str:
    if team is None or baseline is None:
        return "incomplete"
    if team > baseline:
        return "team ahead"
    if team < baseline:
        return "baseline ahead"
    return "tie"
