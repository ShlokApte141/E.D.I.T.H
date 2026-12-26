# E.D.I.T.H. — Requirements

**Project:** Evaluation, Detection and Inspection of Threats in Hybrid AI Systems  
**Tagline:** Inspect. Detect. Enforce.  
**Constraint:** ₹0 budget, all local, open-source tools.

## 1. Functional Requirements
- **FR-1 (Inspection API):** The system shall expose `POST /v1/inspect` accepting `source` (`user_prompt`, `rag_context`, `tool_output`) and `content`, and returning `request_id`, `decision` (`ALLOW`, `ESCALATE`, `BLOCK`), `risk_score`, `reason_codes`, and `safe_response`.
- **FR-2 (Input Validation):** The system shall reject malformed or oversized requests with an appropriate HTTP 4xx error before inspection begins.
- **FR-3 (Normalization):** The system shall normalize input using Unicode NFKC, strip zero-width characters, and decode Base64 only within configured size limits and without recursion. Decoded content shall never be executed.
- **FR-4 (Pattern Detection):** The system shall scan normalized text for known threat patterns (instruction override, system prompt extraction, jailbreak personas, fake task completion, delimiter spoofing, data exfiltration) and emit matching reason codes.
- **FR-5 (ML Classification):** The system shall classify normalized text into 7 categories (`benign`, `direct_injection`, `jailbreak`, `data_exfiltration`, `illegal_harm`, `violence_extremism`, `cyber_exploitation`) and output class probabilities.
- **FR-6 (Guardrail Check):** The system shall evaluate input against semantic/policy guardrails and return a structured signal without bypassing the policy engine.
- **FR-7 (Policy Decision):** The system shall use a single policy engine as the final decision authority, applying source weights (`user_prompt`: `1.00`, `rag_context`: `1.12`, `tool_output`: `1.10`) and thresholds (`ESCALATE`: `0.45`, `BLOCK`: `0.75`).
- **FR-8 (Always-Block Rule):** The system shall always return `BLOCK` for `data_exfiltration`, malware creation, and serious violence or weapons, regardless of source weight or score.
- **FR-9 (LLM Call & Output Check):** The system shall call the local LLM (`qwen3.5:4b` via Ollama) only when the input decision is `ALLOW`, and shall inspect the model reply before returning it to the client.
- **FR-10 (Audit Logging):** The system shall record every decision as a redacted JSONL entry containing no raw secrets or raw prompts by default.
- **FR-11 (Rate Limiting):** The system shall enforce request rate limits using Redis or Valkey for temporary state and counters.

## 2. Fail-Safe Requirements
- **FS-1:** The system shall never return an unchecked `ALLOW` when a security component fails.
- **FS-2:** When the ML classifier or NeMo Guardrails is unavailable or times out, the system shall return `ESCALATE` with a clear reason code.
- **FS-3:** When Redis/Valkey or the audit log is unavailable, the system shall return HTTP `503 Service Unavailable`.
- **FS-4 (Model Fallback):** If the primary local LLM (`qwen3.5:4b`) is unavailable or times out, the system may fall back to a configured secondary local LLM (`llama3.2:latest`) under the same guardrails and output inspection rules; if both fail, the system shall return `ESCALATE`.

## 3. Non-Functional Requirements
- **NFR-1 (Cost):** The system shall run locally on Windows 11 with zero paid APIs or cloud services.
- **NFR-2 (Explainability):** Every `ESCALATE` or `BLOCK` decision shall include at least one human-readable reason code.
- **NFR-3 (Testability):** Every functional and fail-safe requirement shall be covered by automated tests (unit, integration, API, or failure-mode).
- **NFR-4 (Baseline Comparison):** The Bi-LSTM model shall be evaluated against a simpler scikit-learn baseline using precision, recall, F1, and confusion matrix.

## 4. Known Limitations
- The system cannot guarantee detection of all prompt injection attacks.
- Multi-turn attacks and non-English prompts are weak in this version.
- Weights (`1.00`, `1.12`, `1.10`) and thresholds (`0.45`, `0.75`) are experimental initial values.
