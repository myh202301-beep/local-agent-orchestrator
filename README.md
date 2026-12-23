# Local Agent Orchestrator

[中文文档](README.zh-CN.md)

A zero-dependency, crash-resilient **local multi-role AI agent task orchestrator** built with Python's standard library (`sqlite3`, `tkinter`, `subprocess`, `unittest`). It executes software tasks through a deterministic 5-stage pipeline (**Analysis → Breakdown → Development → Testing → Acceptance**), persists every checkpoint in SQLite, recovers cleanly from process crashes via OS file locking, and provides a guarded adapter for external CLI coding agents (`CodexCLIAdapter`).

## Key Features

- **SQLite Persistent Queue & Checkpointing (`scheduler.py`)**: Persists jobs, per-role stage state, attempt counters, and audit events in `queue.db`. Resuming after an interruption skips already-completed stages without re-running prior roles.
- **Crash Recovery & Bounded Retries**: Uses an OS-level lock file (`worker.lock`) to detect interrupted `running` jobs on restart, caps retries at 3 per role and 30 steps per batch (configurable up to 100), and enforces a 20 s timeout on generated code tests.
- **Deterministic Offline Mock Pipeline**: Runs end-to-end offline out of the box — generates real `solution.py` artifacts, executes real Python `unittest` subprocesses, and verifies real exit codes & handoff artifacts under `runs/<job_id>/`.
- **Guarded External Agent Adapter (`adapters.py`, `agent_api.py`)**: Integrates official Codex CLI parameters with strict safety defaults — real model execution is **denied by default**, requires explicit authorization, enforces input length limits (4,000 chars), read-only sandbox flags, process timeouts, and structured response validation (see [PHASE2.md](PHASE2.md)).
- **Tkinter Desktop Manager (`app.py`)**: Lightweight local GUI to enqueue tasks, switch between `mock` and `codex` modes, execute/resume queues, and inspect job states.

## Tech Architecture

```text
local-agent-orchestrator/
├── scheduler.py             # SQLite queue, 5-stage state machine, crash recovery & lock
├── adapters.py              # Local deterministic role handlers & guarded CodexCLIAdapter
├── agent_api.py             # Structured response parsing, safe code apply & call reservation
├── app.py                   # Tkinter desktop task manager GUI
├── real_demo.py             # CLI end-to-end demonstration script
├── test_scheduler.py        # 7 unit tests (GUI, crash recovery, checkpoint resume, retry cap, default-deny)
├── test_real_pipeline.py    # Real pipeline integration test
├── Start-Agent-Manager.cmd  # Windows launcher for Tk GUI
├── Run-Demo.cmd             # Windows launcher for CLI demo
├── PHASE2.md                # Phase 2 architecture & safety guardrails
└── TEST_REPORT.md           # Recorded verification report
```

## Quick Start & Testing

Requires **Python 3.10+** (standard library only — zero `pip install` needed).

### Run the Unit Test Suite (Verified: 7/7 Passing)
```bash
python -m unittest -v test_scheduler
```
Verified output:
- `test_gui_constructs` — ok
- `test_gui_dispatches_real_mock_workflow` — ok
- `test_interrupted_running_recovers` — ok
- `test_real_adapter_is_default_denied` — ok
- `test_real_files_test_acceptance` — ok
- `test_resume_checkpoint_without_redeveloping` — ok
- `test_retry_limit` — ok

### Run CLI Demo or Desktop GUI
```bash
python real_demo.py
python app.py
```

## Known Limitations

- The built-in offline `mock` role handler is deterministic and only implements the built-in demonstration task (summation); unsupported tasks fail explicitly by design.
- Real LLM inference via `CodexCLIAdapter` requires a locally installed and authenticated Codex CLI and explicit user opt-in; local process timeouts do not guarantee server-side token cancellation.
- Adapters for Ollama / LM Studio are not yet implemented.

## License

Licensed under the **MIT License** — see [LICENSE](LICENSE).
