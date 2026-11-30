"""Tests for persistence and the dashboard."""

from __future__ import annotations

import json

import pytest

from coc.dashboard import export_run_json, render_index, render_run, write_dashboard
from coc.models import Claim, ClaimStatus, ClaimType, Evidence, EvidenceKind, RunResult, RunStatus
from coc.store import RunStore


def make_result(run_id: str = "run_test") -> RunResult:
    result = RunResult(run_id=run_id, prompt="Explain caching", status=RunStatus.COMPLETED)
    evidence = Evidence(
        kind=EvidenceKind.RETRIEVED_PASSAGE,
        source_ref="https://example.org/a",
        excerpt="A cache stores results to avoid recomputation.",
    )
    result.evidence.append(evidence)
    result.claims.append(
        Claim(
            text="A cache stores results to avoid recomputation.",
            claim_type=ClaimType.SOURCED_FACT,
            evidence_ids=[evidence.evidence_id],
            status=ClaimStatus.ACCEPTED,
        )
    )
    result.answer = "A cache stores results to avoid recomputation. [1]"
    result.metrics.claims_total = 1
    result.metrics.claims_accepted = 1
    return result


def test_store_round_trip():
    store = RunStore(":memory:")
    original = make_result()
    store.save(original)
    loaded = store.get(original.run_id)
    assert loaded is not None
    assert loaded.answer == original.answer
    assert len(loaded.claims) == 1
    assert loaded.claims[0].status is ClaimStatus.ACCEPTED


def test_store_persists_to_file(tmp_path):
    db = tmp_path / "runs.db"
    store = RunStore(db)
    store.save(make_result("run_persist"))
    store.close()

    reopened = RunStore(db)
    loaded = reopened.get("run_persist")
    assert loaded is not None
    assert loaded.prompt == "Explain caching"
    reopened.close()


def test_store_lists_runs_newest_first():
    store = RunStore(":memory:")
    for i in range(3):
        store.save(make_result(f"run_{i}"))
    listed = store.list_runs()
    assert len(listed) == 3
    assert {r["run_id"] for r in listed} == {"run_0", "run_1", "run_2"}


def test_store_delete_removes_run_and_baseline():
    store = RunStore(":memory:")
    store.save(make_result("run_del"))
    store.save_baseline("run_del", make_result("run_del"))
    assert store.delete("run_del") is True
    assert store.get("run_del") is None
    assert store.get_baseline("run_del") is None


def test_missing_run_returns_none():
    store = RunStore(":memory:")
    assert store.get("nope") is None
    assert store.get_baseline("nope") is None


def test_dashboard_renders_claims_and_evidence():
    page = render_run(make_result())
    assert "Chain of Command" in page
    assert "A cache stores results" in page
    assert "https://example.org/a" in page
    assert "accepted" in page


def test_dashboard_escapes_html_in_content():
    result = make_result()
    result.answer = "<script>alert('xss')</script>"
    page = render_run(result)
    assert "<script>alert" not in page
    assert "&lt;script&gt;" in page


def test_dashboard_index_lists_runs():
    store = RunStore(":memory:")
    store.save(make_result("run_a"))
    page = render_index(store)
    assert "run_a" in page
    assert "Explain caching" in page


def test_write_dashboard_creates_index_and_pages(tmp_path):
    store = RunStore(":memory:")
    store.save(make_result("run_x"))
    index = write_dashboard(store, tmp_path)
    assert index.is_file()
    assert (tmp_path / "run_x.html").is_file()
    assert "run_x" in index.read_text(encoding="utf-8")


def test_export_run_json_is_valid(tmp_path):
    path = export_run_json(make_result(), tmp_path / "run.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["run_id"] == "run_test"
    assert data["claims"][0]["status"] == "accepted"
