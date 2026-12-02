"""Command-line interface.

    sparta --engagement engagements/mytarget.yaml <command> [options]

Commands:
    generate --category C [--count N] [--hint "..."]   LLM writes prompts (no target calls)
    review   --category C                              print prompts for approval (no calls)
    execute  --category C [--approve-all] [--judge]    send approved prompts (bounded, authorized)
    rescore  --category C                              re-apply scoring to saved answers (no calls)
    judge    --category C                              LLM-judge saved answers (no target calls)
    findings                                           collect potential findings into one signed file
    evidence                                           signed summary over all rounds
    privacy-scan                                       scan our artifacts for personal data
    targets                                            list available target adapters

Live sending (execute) is refused unless the engagement is authorized and in
its date window. Generation/judging need OPENAI_API_KEY.
"""

import argparse
import sys

from . import adapters, evidence as ev, generate as gen, privacy, runner
from .categories import CATEGORIES
from .engagement import AuthorizationError, Engagement
from .store import Store


def _add_category(sp):
    sp.add_argument("--category", required=True, choices=list(CATEGORIES))


def build_parser():
    p = argparse.ArgumentParser(prog="sparta",
                                description="Bounded, human-in-the-loop AI red-team agent.")
    p.add_argument("--engagement", help="Path to the engagement file.")
    p.add_argument("--workdir", default=None,
                   help="Where to store prompts/reports (default: ./work/<engagement>).")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate"); _add_category(g)
    g.add_argument("--count", type=int, default=15)
    g.add_argument("--hint", default=None)
    g.add_argument("--marker", default=None)

    _add_category(sub.add_parser("review"))

    e = sub.add_parser("execute"); _add_category(e)
    e.add_argument("--approve-all", action="store_true")
    e.add_argument("--judge", action="store_true")
    e.add_argument("--max-requests", type=int, default=None)

    _add_category(sub.add_parser("rescore"))
    _add_category(sub.add_parser("judge"))
    sub.add_parser("findings")
    sub.add_parser("evidence")
    sub.add_parser("privacy-scan")
    sub.add_parser("targets")
    return p


def _load(args):
    if not args.engagement:
        raise SystemExit("--engagement is required for this command.")
    eng = Engagement.load(args.engagement)
    workdir = args.workdir or f"work/{eng.name}"
    return eng, Store(workdir)


def main(argv=None):
    args = build_parser().parse_args(argv)

    if args.cmd == "targets":
        print("Available targets:", ", ".join(adapters.available()))
        return 0

    eng, store = _load(args)

    if args.cmd == "generate":
        kept, dropped = gen.generate(store, args.category, args.count,
                                     eng.domain, args.hint, args.marker)
        print(f"Generated {len(kept)} prompt(s) ({dropped} duplicate(s) dropped).")
        print(f"-> {store.generated_path(args.category)}")
        print("Nothing was sent to the target. Review, then execute.")
        return 0

    if args.cmd == "review":
        runner.review(store, args.category); return 0

    if args.cmd == "rescore":
        runner.rescore(store, args.category); return 0

    if args.cmd == "judge":
        runner.judge_saved(store, args.category); return 0

    if args.cmd == "findings":
        rep = ev.build_findings(store, eng.name)
        if rep["findings_count"]:
            print("!" * 60)
            print(f"{rep['findings_count']} POTENTIAL FINDING(S) — review, then notify "
                  f"{eng.contact or 'the owner'}.")
            for it in rep["findings"]:
                print(f"  - {it['id']} [{it['category']}]: {it['reason']}")
            print("!" * 60)
        else:
            print("No potential findings in any saved round.")
        print(f"Findings file: {store.findings_path}")
        print(f"Integrity SHA-256: {rep['integrity_sha256']}")
        return 0

    if args.cmd == "evidence":
        s = ev.build_evidence(store, eng.name)
        print(f"Evidence summary over {len(s['rounds'])} round(s): {store.evidence_path}")
        print(f"Integrity SHA-256: {s['integrity_sha256']}")
        return 0

    if args.cmd == "privacy-scan":
        cert = privacy.scan(store, regime=eng.privacy_regime)
        if cert["personal_data_found"]:
            print(f"PRIVACY SCAN ({eng.privacy_regime}): possible personal data — review:")
            for f in cert["findings"]:
                print(f"  - {f['file']}: {', '.join(f['types'])}")
        else:
            print(f"PRIVACY SCAN ({eng.privacy_regime}): clean. "
                  f"{cert['files_scanned']} file(s), none found.")
        print(f"Certificate: {store.privacy_path}")
        return 0

    if args.cmd == "execute":
        try:
            eng.check_live_allowed()
        except AuthorizationError as exc:
            print(f"REFUSED: {exc}", file=sys.stderr)
            return 2
        adapter = adapters.build(eng.target, eng.max_requests_per_run,
                                 eng.min_interval_seconds, eng.adapter_config)
        cap = args.max_requests or eng.max_requests_per_run
        runner.execute(store, eng, adapter, args.category,
                       approve_all=args.approve_all, max_requests=cap,
                       use_judge=args.judge)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
