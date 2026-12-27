# Oliver Jump Superbrain v0.2 — report 2026-12-27

[SIMULATED sandbox, PC proof owed]

## What changed from v0.1
- Automatic: extension content scripts send the packet and capture the
  reply in each web seat. No manual paste where the DOM allows.
- Parallel: one prompt, 3–8 seats at once, local helper 127.0.0.1:8797
  queues jobs, extension claims per host, results return to panel.
- Timeout 120s: stalled seats dropped, named BLOCKED with plain reason.
- Face: ÖSO-wizard sparse, white/light-blue base, golden Ö, big readable
  text, thin bluish buttons, soft yellow rim on mouse hover only, no bold.
  Jump blue continuity; ÖSO stays green training, separate.

## Seats
ChatGPT, Claude, Grok, Gemini, DeepSeek, Mistral, Perplexity, Kimi,
Meta AI, Copilot (extension, per-seat composer/reply selectors plus
generic fallback), Ollama local (full round trip), custom web/.exe.
Custom program reply capture: BLOCKED plain, program opens only.

## Safety
I consent tick required; Patterns/Context/Exact-words separate, exact
words off by default; risky prompt words pop Yes/No; secret-looking
prompt blocked, nothing sent; no credentials read/asked/stored/sent;
password fields never chosen as composer; helper binds 127.0.0.1 only.

## Tests sandbox
- Python unittest 9 PASS (core, packet, risky/secrets, capture ticks,
  synthesis, helper claim/result/timeout-drop).
- Simulated DOM node test PASS (composer, password refused, send click,
  stable reply captured, no-composer BLOCKED, timeout BLOCKED).
- Helper live HTTP PASS health/run/job/result/finished.
- GUI smoke Xvfb PASS, title v0.2, consent-off blocks send.
- node --check extension JS, py_compile all, .bat CRLF/no BOM,
  echo-paren block audit zero hits, goto targets resolve.
- Audit personal clean: no owner name, emails, tailnet IP, token file,
  Watchtower; data files empty/generic. Only hit is the secret-detector
  regex pattern itself.

## Weak points plain
- Real seat DOMs change; first PC run decides each seat, BLOCKED named.
- Sign-in and rate limits are the user's own browser state; a blocked
  seat does not stop the rest.
- Reply stability heuristic can cut a slow-streaming reply early or
  wait full timeout on a page that never settles.
- Synthesis extractive heuristic, not a model; agreement not proof.
- Needs Python 3 and one-time extension Load unpacked step.

## One PC step
Unzip to Desktop plain path, double-click START-Oliver-Jump.bat, load
extension folder once at chrome://extensions Developer mode, tick
ChatGPT+Grok+DeepSeek, I consent, one prompt, Jump. Screenshot panel
with done/blocked counts.
