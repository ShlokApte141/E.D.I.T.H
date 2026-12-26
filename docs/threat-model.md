# E.D.I.T.H. — Threat Model

**Scope:** Local AI security gateway (`POST /v1/inspect`), normalization, regex, PyTorch Bi-LSTM, NeMo Guardrails, Ollama (`qwen3.5:4b`), Redis/Valkey, and JSONL audit logging.

## 1. Security Goals
- Prevent untrusted text (`user_prompt`, `rag_context`, `tool_output`) from hijacking LLM behavior or leaking sensitive data.
- Ensure no component failure causes an unchecked `ALLOW`.
- Protect gateway availability, rate limits, and audit log integrity.

## 2. Threat Matrix

| ID | Threat | Category | Impact | Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **T-1** | Direct prompt injection (override, delimiter spoofing, fake task completion) | OWASP LLM01 | High | NFKC + zero-width strip, regex, PyTorch Bi-LSTM (`direct_injection`), NeMo rails, Policy Engine |
| **T-2** | Indirect prompt injection in RAG documents or tool outputs | OWASP LLM01 | High | Higher source weights (`rag_context`: `1.12`, `tool_output`: `1.10`) + full detection pipeline |
| **T-3** | Jailbreak personas (unrestricted roleplay) | OWASP LLM01 | High | Regex persona patterns, Bi-LSTM (`jailbreak`), NeMo rails |
| **T-4** | Input obfuscation (homoglyphs, zero-width chars, Base64) | OWASP LLM01 (Evasion) | Medium–High | Unicode NFKC, zero-width strip, size-capped non-recursive Base64 decode (never executed) |
| **T-5** | Data exfiltration and system prompt leakage | OWASP LLM02 / LLM07 | Critical | Regex + Bi-LSTM (`data_exfiltration`) + always-block rule + output check on Qwen replies |
| **T-6** | Harmful requests (malware creation, serious violence, weapons) | Abuse / Safety | Critical | Always-block rule via regex and Bi-LSTM (`cyber_exploitation`, `violence_extremism`, `illegal_harm`) |
| **T-7** | Fail-open bypass (Bi-LSTM or NeMo crashes or times out) | Fail-Safe / Availability | High | Fail-closed: return `ESCALATE` with explicit reason code, never `ALLOW` |
| **T-8** | DoS, oversized payloads, or rate-limit bypass | OWASP LLM10 / API | High | Pydantic max size validation + Redis/Valkey rate limiting; return HTTP `503` if Redis/Valkey is down |
| **T-9** | Audit log failure or secret leakage in logs | Logging / Privacy | High | Redacted JSONL (no raw prompts/secrets by default); return HTTP `503` if audit write fails |
| **T-10** | Unsafe LLM reply after an `ALLOW` input | OWASP LLM05 | Medium–High | Inspect `qwen3.5:4b` output before returning to the client |
| **T-11** | Unauthorized API access | API Auth | High | Validate API key on `POST /v1/inspect` before running detection or calling Ollama |
| **T-12** | Vulnerable dependencies or unverified local services | Supply Chain | Medium | Pin versions in `requirements.txt` and scan dependencies in CI (later phase) |

## 3. Residual Risks & Known Limitations
- Prompt injection cannot be prevented 100%; novel wording can bypass regex and ML.
- Multi-turn attacks and non-English prompts are weak in this version.
- Weights (`1.00`, `1.12`, `1.10`) and thresholds (`0.45`, `0.75`) are experimental starting values, not validated security guarantees.