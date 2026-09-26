# config

Configuration surfaces for `process_tracing`.

Keep model choices, thresholds, and operational policy here rather than
hardcoding them in `pt/`. Config changes are behavioral changes because they
alter the inference pipeline and evaluation conditions.

`llm_client_runtime.json` selects the exact clean shared-client Git revision
required by governed CLI, workbench-server, and assistant execution. Changing
it requires deterministic runtime-binding tests and a fresh live E2E whose
result and traces retain the new provenance and run policy.
