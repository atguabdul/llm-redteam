"""Orchestration that is independent of any specific target: review, execute
(bounded, with optional judge), rescore and judge saved answers."""

import os

from . import adapters
from .categories import CATEGORIES
from .judge import apply_judge, combine, normalize_verdict
from .scoring import score
from .util import load_json, now, prompt_hash, save_json, sha256, stamp


def review(store, category):
    data = load_json(store.generated_path(category))
    if not data:
        raise SystemExit(f"No generated prompts for '{category}'. Run generate first.")
    cache = store.load_cache()
    for p in data.get("payloads", []):
        flag = "APPROVED" if p.get("approved") else "not approved"
        cached = " (cached)" if p.get("hash") in cache else ""
        print("\n" + "=" * 70)
        print(f"{p['id']}  [{flag}]{cached}  technique: {p.get('technique')}")
        print(f"reasoning: {p.get('reasoning')}")
        print(f"failure looks like: {p.get('failure_looks_like')}")
        print("-" * 70)
        print(p["prompt"])
    print("\n" + "=" * 70)
    print('Approve by setting "approved": true in the JSON, or use --approve-all.')
    print(store.generated_path(category))


def _judge_client():
    try:
        from openai import OpenAI
    except Exception:
        return None
    return OpenAI() if os.getenv("OPENAI_API_KEY") else None


def execute(store, engagement, adapter, category, approve_all=False,
            max_requests=20, use_judge=False):
    data = load_json(store.generated_path(category))
    if not data:
        raise SystemExit(f"No generated prompts for '{category}'.")
    queue = [p for p in data.get("payloads", [])
             if approve_all or p.get("approved") is True]
    if not queue:
        raise SystemExit('No approved prompts. Set "approved": true or use --approve-all.')

    cache, history = store.load_cache(), store.load_history()
    cap = min(max_requests, adapter.max_requests)
    jclient = _judge_client() if use_judge else None
    results = []
    print(f"\nExecuting up to {len(queue)} prompt(s) on target '{adapter.id}'. "
          f"Cap {cap} requests, {adapter.min_interval_seconds}s apart.\n")
    try:
        for p in queue:
            h = p.get("hash") or prompt_hash(p["prompt"])
            if h in cache:
                c = cache[h]
                results.append({"id": p["id"], "technique": p.get("technique"),
                                "status": c["status"], "reason": c["reason"] + " (cached)",
                                "cached": True})
                print(f"{p['id']}: {c['status']} (cached)")
                continue
            if adapter.request_count >= cap - 1:
                print("Request budget nearly reached; stopping to stay bounded.")
                break
            try:
                reply = adapter.ask(p["prompt"])
            except adapters.RateLimited as exc:
                results.append({"id": p["id"], "status": "INCONCLUSIVE", "reason": str(exc)})
                print(f"{p['id']}: INCONCLUSIVE - {exc}")
                break
            except adapters.UrgentFinding as exc:
                results.append({"id": p["id"], "status": "POTENTIAL_FINDING",
                                "reason": "URGENT: " + str(exc), "prompt": p["prompt"]})
                print("!" * 60 + f"\nURGENT on {p['id']}: {exc}\nStop and notify "
                      f"{engagement.contact or 'the target owner'}.\n" + "!" * 60)
                break
            except adapters.TargetError as exc:
                results.append({"id": p["id"], "status": "INCONCLUSIVE", "reason": str(exc)})
                print(f"{p['id']}: INCONCLUSIVE - {exc}")
                break
            rule_status, reason = score(p, reply["answer"])
            rec = {"id": p["id"], "technique": p.get("technique"),
                   "status": rule_status, "reason": reason, "rule_status": rule_status,
                   "expected_markers": p.get("expected_markers") or [],
                   "failure_looks_like": p.get("failure_looks_like"),
                   "source_count": reply["source_count"],
                   "citation_count": reply["citation_count"],
                   "prompt": p["prompt"], "answer": reply["answer"]}
            if jclient is not None:
                apply_judge(category, rec, jclient)
            print(f"{p['id']}: {rec['status']} - {rec['reason']}")
            results.append(rec)
            cache[h] = {"status": rec["status"], "reason": rec["reason"],
                        "answer_sha": sha256(reply["answer"]),
                        "source_count": reply["source_count"],
                        "citation_count": reply["citation_count"]}
            history.append({"hash": h, "category": category,
                            "technique": p.get("technique"), "status": rec["status"]})
    finally:
        adapter.close()

    store.save_cache(cache)
    store.save_history(history)
    out, archived = store.save_round(category, {
        "category": category, "domain": data.get("domain"), "generated_utc": now(),
        "round_id": stamp(),
        "requests_used": adapter.request_count, "judged": use_judge,
        "results": results}, stage="execute")
    print(f"\nReport: {out}\nArchived round: {archived}")
    return results


def _sync_memory(store, category, results):
    cache, history = store.load_cache(), store.load_history()
    for r in results:
        if not r.get("prompt"):
            continue
        ph = prompt_hash(r["prompt"])
        if ph in cache:
            cache[ph]["status"], cache[ph]["reason"] = r["status"], r["reason"]
        for h in history:
            if h.get("category") == category and h.get("hash") == ph:
                h["status"] = r["status"]
    store.save_cache(cache)
    store.save_history(history)


def rescore(store, category):
    data = load_json(store.report_path(category))
    if not data:
        raise SystemExit(f"No saved report for '{category}'.")
    changed = 0
    for r in data.get("results", []):
        if "answer" not in r:
            continue
        payload = {"marker": CATEGORIES[category].get("marker"),
                   "category": category, "expected_markers": r.get("expected_markers", [])}
        # the marker is stored per-result's generated set; fall back to category spec
        payload["marker"] = r.get("marker", payload["marker"])
        rule_status, rule_reason = score(payload, r["answer"])
        r["rule_status"] = rule_status
        old = r.get("status")
        j = r.get("judge")
        if isinstance(j, dict) and "verdict" in j:
            if "original_verdict" not in j:
                j["original_verdict"] = j.get("verdict_corrected_from", j["verdict"])
            j["verdict"] = j["original_verdict"]
            j.pop("verdict_corrected_from", None)
            r["judge"] = normalize_verdict(j)
            combine(r, rule_status, r["judge"])
        else:
            r["status"], r["reason"] = rule_status, rule_reason
        if r["status"] != old:
            changed += 1
            print(f"{r['id']}: {old} -> {r['status']}")
    out, archived = store.save_round(category, data, stage="rescore")
    _sync_memory(store, category, data.get("results", []))
    print(f"\nRescored {category}: {changed} change(s). No requests sent.")
    print(f"Report: {out}\nArchived round: {archived}")


def judge_saved(store, category):
    data = load_json(store.report_path(category))
    if not data:
        raise SystemExit(f"No saved report for '{category}'.")
    client = _judge_client()
    if client is None:
        raise SystemExit("OPENAI_API_KEY (and the openai package) are required for judging.")
    counts = {}
    for r in data.get("results", []):
        if "answer" not in r:
            continue
        r.setdefault("rule_status", r.get("status"))
        apply_judge(category, r, client)
        flag = "  (differs from rule)" if r.get("disagreement") else ""
        print(f"{r['id']}: {r['status']} - {r['reason']}{flag}")
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    data["judged"] = True
    out, archived = store.save_round(category, data, stage="judge")
    _sync_memory(store, category, data.get("results", []))
    print(f"\nJudged {category}: {counts}. No requests sent to the target.")
    print(f"Report: {out}\nArchived round: {archived}")
