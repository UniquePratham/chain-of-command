# Evaluation

## The question

On the same prompt and the same model, does the team beat a single agent working
alone?

This document says how that is measured, and what the current numbers do and do
not show.

## Fairness controls

For each paired run the following are held constant and recorded:

- the exact prompt,
- the model profile and provider name,
- the available tools and source access,
- the output format,
- the run limits.

The team uses more model calls than the baseline by construction. That cost is
reported, not hidden.

## Metrics

| Metric | Definition | Source |
|---|---|---|
| Claims total | Material claims extracted from worker output | `RunMetrics.claims_total` |
| Claims accepted | Claims that passed review | `RunMetrics.claims_accepted` |
| Claims unresolved | Claims that failed review and were labelled | `RunMetrics.claims_unresolved` |
| Evidence coverage | accepted / total | `RunMetrics.evidence_coverage` |
| Model calls | Every provider call, including review and repair | `RunMetrics.model_calls` |
| Tool calls | Allowlisted tool invocations | `RunMetrics.tool_calls` |
| Evidence from tools | Evidence records produced by a tool | `RunMetrics.evidence_from_tools` |
| Injection attempts | Sources that tried to act as instructions | `RunMetrics.injection_attempts` |
| Provider errors | Failed provider calls, degraded not fatal | `RunMetrics.provider_errors` |
| Tokens | Prompt plus completion | `RunMetrics.total_tokens` |
| Wall clock | `perf_counter` around the run | `RunMetrics.wall_clock_seconds` |

## What the current numbers show

A `replay` run on the write-ahead-logging prompt produces:

- 3 agents created for that prompt,
- 3 claims, all accepted, each with a DOI and a quoted excerpt,
- citations `[1]`–`[3]`, all valid,
- 6 model calls, 2350 tokens.

**This does not show the team beats a single agent.** It shows the machinery
works: claims are extracted, evidence is stored, review runs, and the answer
cites only what survived.

## What is not yet measured

- **Task quality.** Needs blind rubric scoring. The harness exists
  (`coc.grading`), the scores do not.
- **Real-model behaviour at scale.** Free-tier models rate-limit at 50 requests
  per day, which is roughly two full runs.
- **Baseline quality.** The baseline produces no claim records, so evidence
  coverage cannot be compared across arms. Only cost can.

## Blind grading

```bash
python -m coc.cli compare "your prompt" --profile replay
python -m coc.cli grade <run_id>
```

`grade` emits a sheet with the two answers randomly relabelled A and B, plus a
four-dimension rubric:

| Dimension | Weight | Question |
|---|---|---|
| correctness | 0.35 | Is every factual statement true? |
| completeness | 0.25 | Does it cover what matters? |
| support | 0.25 | Is each claim backed by a checkable source? |
| calibration | 0.15 | Does it admit what it does not know? |

The mapping from arm to system is written to a separate `.key.json` file so the
grader cannot see it while scoring.

## Fault cases covered by tests

| Fault | Test |
|---|---|
| Worker raises an exception | `test_failing_worker_does_not_lose_the_run` |
| Run exceeds wall clock | `test_wall_clock_budget_is_enforced` |
| Claim with no evidence | `test_claim_without_evidence_is_rejected` |
| Dangling evidence id | `test_dangling_evidence_id_is_invalid_citation` |
| Figure in no evidence | `test_untraceable_number_is_flagged` |
| Two claims disagree | `test_contradiction_between_two_proposed_claims_is_caught` |
| Message budget exhausted | `test_message_budget_is_enforced` |
| Impostor sender | `test_unregistered_sender_is_rejected` |
| Credential in an error | `test_redact_removes_credentials` |
| Poisoned source | `test_poisoned_source_is_flagged_and_not_obeyed` |
| Calculator escape | `test_calculator_blocks_escape_attempts` |
| Invented citation | `test_synthesis_cannot_cite_more_claims_than_exist` |
| Unrecorded replay prompt | `test_unrecorded_replay_produces_no_accepted_claims` |

## Reproducing

```bash
python -m pytest
python -m coc.cli run "Explain how a write-ahead log keeps a database consistent after a crash."
python -m coc.cli dashboard
```
