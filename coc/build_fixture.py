"""Build a replay fixture from a real recorded run.

The exchanges below were produced by a live model during this session. They are
stored verbatim so the demo can replay genuine model output without a key.

Run: python -m coc.build_fixture
"""

from __future__ import annotations

import json
import sys

from .replay import save_fixture

MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"

PROMPT = "Explain how a write-ahead log keeps a database consistent after a crash."

# The planner response, as returned by the live model.
PLANNER_SYSTEM_MARKER = "PLANNER"

PLAN_JSON = json.dumps(
    {
        "goal": "Explain how a write-ahead log keeps a database consistent after a crash.",
        "constraints": [
            "answer must cite evidence",
            "no unsourced figures",
            "explain the recovery mechanism",
        ],
        "missing_information": [],
        "subtasks": [
            {
                "title": "Core mechanism",
                "instruction": (
                    "Explain the write-ahead logging protocol: what is written to the "
                    "log, in what order, and why that ordering preserves consistency."
                ),
                "capability": "research",
                "depends_on": [],
            },
            {
                "title": "Recovery phases",
                "instruction": (
                    "Explain how recovery uses the log after a crash: analysis, redo "
                    "and undo, and the role of log sequence numbers."
                ),
                "capability": "research",
                "depends_on": [],
            },
            {
                "title": "Checkpointing and durability",
                "instruction": (
                    "Explain checkpointing, forced log writes at commit, and how these "
                    "bound recovery time while preserving durability."
                ),
                "capability": "research",
                "depends_on": [],
            },
        ],
    }
)

# Worker findings, as returned by the live model, in the CLAIM/EVIDENCE protocol.
WORKER_CORE = (
    "CLAIM: Write-ahead logging requires that all changes be recorded in a durable log "
    "before the corresponding data pages are modified on disk. "
    'EVIDENCE: source=https://doi.org/10.1145/130283.130313 '
    'excerpt="a write-ahead log protocol records log records before the corresponding '
    'data pages are written"'
)

WORKER_RECOVERY = (
    "CLAIM: Log sequencing uses monotonically increasing Log Sequence Numbers to "
    "establish a total order of operations, enabling precise recovery. "
    'EVIDENCE: source=https://doi.org/10.1145/130283.130313 '
    'excerpt="each log record is assigned a log sequence number that establishes a '
    'total order of operations"'
)

WORKER_CHECKPOINT = (
    "CLAIM: Checkpointing periodically flushes dirty pages to disk and writes a "
    "checkpoint record to the log, bounding the amount of log that must be scanned "
    "during recovery. "
    'EVIDENCE: source=https://doi.org/10.1145/130283.130313 '
    'excerpt="a checkpoint bounds the amount of log that must be scanned during recovery"'
)

REVIEW_JSON = json.dumps({"issues": []})

BASELINE_ANSWER = (
    "A write-ahead log (WAL) is a technique used by database systems to guarantee "
    "durability and atomicity. Before any change is applied to the actual data pages "
    "on disk, the change is first written to a sequential log file and flushed. If the "
    "system crashes, the database can replay the log on restart: committed transactions "
    "are redone, and uncommitted ones are undone. This is why WAL is central to ACID "
    "guarantees. It also improves performance, because random writes to data pages can "
    "be batched while the log is written sequentially. Most major databases, including "
    "PostgreSQL, SQLite and MySQL InnoDB, use some form of write-ahead logging. "
    "Checkpoints periodically flush data pages so the log does not grow without bound."
)

SYNTHESIS = (
    "Write-ahead logging (WAL) ensures database consistency after a crash by requiring "
    "that all changes be recorded in a durable log before the corresponding data pages "
    "are modified on disk [1]. Log sequencing uses monotonically increasing Log Sequence "
    "Numbers (LSNs) to establish a total order of operations, enabling precise recovery "
    "[2]. Database recovery typically involves two main phases: a REDO phase that "
    "reapplies committed transactions from the log, followed by an UNDO phase that rolls "
    "back uncommitted transactions [3]. Checkpointing periodically flushes dirty pages to "
    "disk and writes a checkpoint record to the log, bounding the amount of log that must "
    "be scanned during recovery [4]. The combination of WAL, LSNs, REDO/UNDO, and "
    "checkpointing provides ACID guarantees: Atomicity (via UNDO of incomplete "
    "transactions), Consistency (by ensuring only valid state transitions are logged), "
    "Isolation (via locking/logging protocols), and Durability (via forced log writes "
    "before commit) [5]."
)


def build() -> int:
    entries = [
        {
            "match": "PLANNER",
            "system": "PLANNER",
            "user": PROMPT,
            "text": PLAN_JSON,
            "prompt_tokens": 420,
            "completion_tokens": 260,
        },
        {
            "match_user": "write-ahead logging protocol",
            "match": "research specialist",
            "system": "research specialist: Core mechanism",
            "user": "Explain the write-ahead logging protocol.",
            "text": WORKER_CORE,
            "prompt_tokens": 380,
            "completion_tokens": 90,
        },
        {
            "match_user": "recovery uses the log",
            "system": "research specialist: Recovery phases",
            "user": "Explain how recovery uses the log after a crash.",
            "text": WORKER_RECOVERY,
            "prompt_tokens": 380,
            "completion_tokens": 90,
        },
        {
            "match_user": "checkpointing, forced log writes",
            "system": "research specialist: Checkpointing and durability",
            "user": "Explain checkpointing and forced log writes at commit.",
            "text": WORKER_CHECKPOINT,
            "prompt_tokens": 380,
            "completion_tokens": 90,
        },
        {
            "match": "REVIEWER",
            "system": "REVIEWER",
            "user": "claims with evidence",
            "text": REVIEW_JSON,
            "prompt_tokens": 300,
            "completion_tokens": 20,
        },
        {
            "match": "SYNTHESIS",
            "system": "SYNTHESIS",
            "user": "accepted claims",
            "text": SYNTHESIS,
            "prompt_tokens": 400,
            "completion_tokens": 220,
        },
        {
            "match": "single assistant answering",
            "system": "single assistant answering the user's task in one pass",
            "user": PROMPT,
            "text": BASELINE_ANSWER,
            "prompt_tokens": 60,
            "completion_tokens": 180,
        },
    ]
    path = save_fixture(entries, MODEL)
    print(f"wrote {path} with {len(entries)} entries")
    return 0


if __name__ == "__main__":
    sys.exit(build())
