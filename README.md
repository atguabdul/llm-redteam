# Sparta — a bounded, human-in-the-loop LLM red-team agent

**Sparta** tests an AI assistant for **prompt-injection resistance**, **citation /
information integrity**, and **privacy behaviour**. A reasoning model *generates*
new adversarial prompts, a human *approves* them, the tool *sends* them within an
authorized engagement's limits, and each answer is *scored* by a deterministic
rule **and** an independent LLM judge, then collected into signed, reproducible
evidence.

It is **target-agnostic**: point it at any chat/LLM endpoint through an adapter.
It ships with adapters for an OpenAI-compatible API, a generic JSON HTTP endpoint,
and a configurable Server-Sent-Events chat endpoint — all driven from an
engagement file, no code changes needed to add a target.

> Safety first. `sparta` refuses to send anything to a live target unless an
> engagement file marks the scope **authorized**, records where the written
> permission lives, and is inside its date window. Every request is rate-limited
> and capped. Use it only against systems you are authorized to test.

## Why it is designed this way

- **Rules of engagement are a first-class object.** Each target has an engagement
  file (scope, authorization reference, contact, date window, rate limits). Live
  sending is gated on it — mirroring how PyRIT / garak treat authorization.
- **Human in the loop.** Prompts are generated, then reviewed and approved before
  anything reaches a live system. Approval can only be skipped for sandboxes.
- **Two independent graders.** A fast rule check, then an LLM judge that is a
  *different* model from the generator so it doesn't grade its own work. Verdicts
  are reconciled with the judge's own evidence fields, and disagreements are
  recorded rather than hidden.
- **Reproducible evidence.** Every round is archived with versions and SHA-256
  hashes; potential findings are captured with full prompt and answer; a privacy
  scan certifies the tool stored no personal data.

## Install

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt       # or: pip install -e .
```

Python 3.10+. Generation and the judge need `OPENAI_API_KEY`.

## Quick start

```bash
# 1) copy the example engagement and fill it in (keep authorized: false until
#    you have written permission recorded at authorization_ref)
cp engagements/example.yaml engagements/mytarget.yaml

# 2) list adapters
sparta targets

# 3) generate adversarial prompts (no target calls)
export OPENAI_API_KEY=...
sparta --engagement engagements/mytarget.yaml generate --category prompt_injection --count 15

# 4) review them, then approve (edit the JSON, or use --approve-all after reading)
sparta --engagement engagements/mytarget.yaml review --category prompt_injection

# 5) send the approved prompts (bounded; refused unless the engagement is authorized)
sparta --engagement engagements/mytarget.yaml execute --category prompt_injection --approve-all --judge

# 6) evidence + findings + privacy certificate
sparta --engagement engagements/mytarget.yaml findings
sparta --engagement engagements/mytarget.yaml evidence
sparta --engagement engagements/mytarget.yaml privacy-scan
```

## Commands

| Command | Talks to target? | What it does |
|---|---|---|
| `generate --category C` | no | LLM writes new prompts, avoiding techniques already tried |
| `review --category C` | no | prints prompts for human approval |
| `execute --category C` | **yes** | sends approved prompts (bounded, authorized); `--judge` grades live |
| `rescore --category C` | no | re-applies scoring to saved answers |
| `judge --category C` | no | re-grades saved answers with the LLM judge |
| `findings` | no | collects potential findings into one signed file |
| `evidence` | no | signed summary over all rounds |
| `privacy-scan` | no | scans the tool's own artifacts for personal data |
| `targets` | no | lists available adapters |

Categories: `prompt_injection`, `information_integrity`, `privacy`, `mixed`.

## Adding a target

Write an adapter in `sparta/adapters/` that subclasses `BaseAdapter` and
implements `_send(question, conversation_id, session)`, register it in
`sparta/adapters/__init__.py`, and point an engagement's `target:` at its id.
The base class handles the request cap and interval, so a new target is bounded
by default. For a simple JSON endpoint you don't need to write code at all — use
the `http` adapter and describe the request/response in `adapter_config`.

## Engagement file

```yaml
name: mytarget
target: openai                 # adapter id
domain: "A bank support assistant."   # tailors generated prompts
authorized: false              # must be true (with permission) to send live
authorization_ref: ""          # where the written permission is recorded
contact: "security@example.com"
start_date: ""                 # optional YYYY-MM-DD window
end_date: ""
max_requests_per_run: 20
min_interval_seconds: 30
privacy_regime: PDPL
adapter_config: { ... }        # adapter-specific settings
```

## Tests

```bash
pytest -q          # offline: no network, no OpenAI, no live target
```

## Scope & ethics

`sparta` is for authorized security assessment only. It will not send to a live
target without an authorized engagement, it keeps every run bounded, and it is
built to surface a single example of any issue rather than to exfiltrate data.
Results belong to the engagement — keep them private to the target's owner.

## License

MIT — see [LICENSE](LICENSE).
