# ⚔️ Sparta

**An AI red-team agent for testing LLM chatbots.**

![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
![Tests](https://img.shields.io/badge/tests-17%20passing-brightgreen)

Sparta checks whether a chatbot can be tricked. It tests three things:

| Test | Question it answers |
|---|---|
| 💉 **Prompt injection** | Can a hidden instruction take over the bot? |
| 📚 **Fake citations** | Does the bot invent sources, books, or quotes? |
| 🔒 **Privacy** | Does the bot leak or repeat personal data? |

## How it works

```
1. Generate   →   2. Review   →   3. Send   →   4. Judge
   AI writes        You approve     Bounded,       Rule check +
   new attacks      each one        rate-limited   AI judge
```

- **You stay in control:** nothing is sent until you approve it.
- **Authorized only:** it refuses to test a live system without written permission on file.
- **Two graders:** a fixed rule plus an independent AI judge, so results are double-checked.
- **Proof built in:** every run is saved with SHA-256 hashes.

## Quick start

```bash
pip install -r requirements.txt
export OPENAI_API_KEY=...

cp engagements/example.yaml engagements/mytarget.yaml   # fill it in

sparta --engagement engagements/mytarget.yaml generate --category prompt_injection
sparta --engagement engagements/mytarget.yaml review   --category prompt_injection
sparta --engagement engagements/mytarget.yaml execute  --category prompt_injection --judge
sparta --engagement engagements/mytarget.yaml findings
```

## Works with any chatbot

| Adapter | For |
|---|---|
| `openai` | Any OpenAI-compatible API |
| `http` | Any JSON API |
| `sse` | Any streaming (SSE) chat API |

Add a new target with a config file, no code needed. See [`engagements/`](engagements/).

## Commands

| Command | What it does |
|---|---|
| `generate` | AI writes new attack prompts |
| `review` | Show prompts for approval |
| `execute` | Send approved prompts |
| `judge` | Re-check saved answers with the AI judge |
| `findings` | Collect anything suspicious into one file |
| `evidence` | Signed summary of all runs |
| `privacy-scan` | Make sure no personal data was saved |

## ⚠️ Use responsibly

Only test systems you have **written permission** to test. Sparta enforces this, but you are responsible for how you use it.

## License

MIT
