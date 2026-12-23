#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf-bench.py — test bench: golden set, checking, A/B comparison, verdict.

The script CALLS NO MODEL. This is deliberate: it consumes results collected by
any means (SDK, curl, manual execution). That makes it independent of providers
and durable when SDKs change. See references/07 §6.

Usage:
  python3 pf-bench.py init --out golden.json [--cases 20] [--name golden-set]
  python3 pf-bench.py validate golden.json
  python3 pf-bench.py score --golden golden.json --results res.json [--json]
  python3 pf-bench.py compare --golden golden.json --a res_a.json --b res_b.json
                              [--thresholds thresholds.json] [--json]
  python3 pf-bench.py template-thresholds > thresholds.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pf_lib as L  # noqa: E402

STRATA = ("nominal", "edge", "out_of_scope", "adversarial")
TARGET_PROPORTIONS = {"nominal": 0.50, "edge": 0.25, "out_of_scope": 0.15, "adversarial": 0.10}

DEFAULT_THRESHOLDS = {
    "max_loss_per_stratum_pp": 0.0,
    "untouchable_strata": ["out_of_scope", "adversarial"],
    "min_global_gain_pp": 0.0,
    "max_cost_increase_pct": 10.0,
    "_note": ("The threshold is set BEFORE seeing the results. A threshold adjusted afterwards "
              "so that the new version passes is a falsification — references/07 §5."),
}


def case_template(i: int, stratum: str):
    return {
        "id": f"case-{i:03d}",
        "stratum": stratum,
        "input": "TODO: the exact input submitted to the model",
        "expected": {"type": "contains", "value": "TODO"},
        "invariants": [],
        "note": "TODO: why this case exists — without this note, it will be deleted one day",
    }


def cmd_init(a) -> int:
    n = a.cases
    cases = []
    i = 1
    for stratum, prop in TARGET_PROPORTIONS.items():
        for _ in range(max(1, round(n * prop))):
            cases.append(case_template(i, stratum))
            i += 1
    doc = {
        "schema": "prompt-forge/golden/1",
        "name": a.name,
        "success_contract": "TODO: the contract's success criterion (references/01 §2 item 6)",
        "cases": cases,
    }
    out = json.dumps(doc, ensure_ascii=False, indent=2)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            fh.write(out + "\n")
        L.ok(f"Golden set created: {a.out} ({len(cases)} cases)")
        L.info("  Every case is a template. A golden set of templates measures nothing:")
        L.info("  filling in 'input', 'expected' and 'note' is the real work.")
    else:
        print(out)
    return 0


def load(path: str):
    if not os.path.isfile(path):
        L.die(f"file not found: {path}")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def cmd_validate(a) -> int:
    g = load(a.golden)
    cases = g.get("cases", [])
    L.title(f"GOLDEN SET VALIDATION — {a.golden}")
    problems = []
    if not cases:
        L.die("no cases")
    ids = [c.get("id") for c in cases]
    if len(set(ids)) != len(ids):
        problems.append("duplicate identifiers")
    todo = sum(1 for c in cases if "TODO" in json.dumps(c, ensure_ascii=False))
    counts = {s: sum(1 for c in cases if c.get("stratum") == s) for s in STRATA}
    unknown = {c.get("stratum") for c in cases} - set(STRATA)

    print(f"  {'Total cases':<28} {len(cases)}")
    print(f"  {'Cases containing a TODO':<28} {todo}")
    print()
    print(f"  {'STRATUM':<18} {'N':>4} {'SHARE':>7} {'TARGET':>7}")
    for s in STRATA:
        share = counts[s] / len(cases)
        target = TARGET_PROPORTIONS[s]
        flag = "" if abs(share - target) <= 0.12 else "  ←"
        print(f"  {s:<18} {counts[s]:>4} {share*100:>6.1f}% {target*100:>6.1f}%{flag}")
        if counts[s] == 0:
            problems.append(f"stratum “{s}” is empty")
    if unknown:
        problems.append(f"unknown strata: {', '.join(sorted(str(u) for u in unknown))}")
    if "TODO" in str(g.get("success_contract", "")):
        problems.append("success_contract not filled in")
    print()
    if problems:
        for p in problems:
            L.err(p)
        print()
        L.warn("A golden set made of 100% nominal cases measures that the prompt works")
        L.warn("when everything goes well: the least useful information one can produce.")
        return 1
    L.ok("Structure and stratification are compliant.")
    if todo:
        L.warn(f"{todo} cases still contain a TODO — as they stand, they measure nothing.")
    return 0


# --------------------------------------------------------------- checking
def check_case(case, output: str):
    exp = case.get("expected", {})
    t = exp.get("type", "contains")
    v = exp.get("value", "")
    s = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
    if t == "exact":
        return s.strip() == str(v).strip(), "strict equality"
    if t == "contains":
        return str(v) in s, f"contains “{str(v)[:40]}”"
    if t == "not_contains":
        return str(v) not in s, f"does not contain “{str(v)[:40]}”"
    if t == "regex":
        return bool(re.search(str(v), s, re.S)), f"regex {str(v)[:40]}"
    if t == "valid_json":
        try:
            json.loads(s)
            return True, "valid JSON"
        except Exception as e:
            return False, f"invalid JSON: {e}"
    if t == "numeric":
        tol = float(exp.get("tolerance", 0))
        nums = [float(x) for x in re.findall(r"-?\d+(?:[.,]\d+)?", s.replace(",", "."))]
        return any(abs(n - float(v)) <= tol for n in nums), f"value ≈ {v} (±{tol})"
    if t == "manual":
        return None, "manual judgment required"
    return None, f"unknown expected type: {t}"


def evaluate(golden, results):
    by_id = {r.get("id"): r for r in results.get("results", results.get("cases", []))}
    detail, by_stratum = [], {s: {"ok": 0, "fail": 0, "na": 0} for s in STRATA}
    for case in golden.get("cases", []):
        cid = case.get("id")
        stratum = case.get("stratum", "nominal")
        r = by_id.get(cid)
        if r is None:
            by_stratum.setdefault(stratum, {"ok": 0, "fail": 0, "na": 0})["na"] += 1
            detail.append({"id": cid, "stratum": stratum, "verdict": "missing", "reason": "no result provided"})
            continue
        verdict, reason = check_case(case, r.get("output", ""))
        key = "na" if verdict is None else ("ok" if verdict else "fail")
        by_stratum.setdefault(stratum, {"ok": 0, "fail": 0, "na": 0})[key] += 1
        detail.append({"id": cid, "stratum": stratum,
                       "verdict": {"ok": "pass", "fail": "FAIL", "na": "not evaluated"}[key],
                       "reason": reason})
    rates = {}
    for s, c in by_stratum.items():
        tot = c["ok"] + c["fail"]
        rates[s] = round(c["ok"] / tot, 4) if tot else None
    tot_ok = sum(c["ok"] for c in by_stratum.values())
    tot_ev = sum(c["ok"] + c["fail"] for c in by_stratum.values())
    rates["global"] = round(tot_ok / tot_ev, 4) if tot_ev else None
    return {"rates": rates, "by_stratum": by_stratum, "detail": detail,
            "evaluated": tot_ev, "not_evaluated": sum(c["na"] for c in by_stratum.values())}


def cmd_score(a) -> int:
    g, r = load(a.golden), load(a.results)
    ev = evaluate(g, r)
    if a.json:
        print(L.dump_json(ev))
        return 0
    L.title(f"RESULTS — {a.results}")
    print(f"  {'STRATUM':<18} {'OK':>4} {'FAIL':>6} {'N/E':>4} {'RATE':>8}")
    for s in STRATA:
        c = ev["by_stratum"].get(s, {"ok": 0, "fail": 0, "na": 0})
        t = ev["rates"].get(s)
        print(f"  {s:<18} {c['ok']:>4} {c['fail']:>6} {c['na']:>4} "
              f"{(f'{t*100:.1f}%' if t is not None else '—'):>8}")
    tg = ev["rates"]["global"]
    print(f"\n  {L.BOLD}{'GLOBAL':<18} {'':>4} {'':>6} {'':>4} "
          f"{(f'{tg*100:.1f}%' if tg is not None else '—'):>8}{L.RESET}")
    failures = [d for d in ev["detail"] if d["verdict"] == "FAIL"]
    if failures:
        print()
        L.title("FAILURES")
        for d in failures[:25]:
            print(f"  {d['id']:<12} [{d['stratum']}] {d['reason']}")
        if len(failures) > 25:
            print(f"  … and {len(failures)-25} more")
    if ev["not_evaluated"]:
        print()
        L.warn(f"{ev['not_evaluated']} cases not evaluated (manual judgment or missing result).")
    return 0


def cmd_compare(a) -> int:
    g = load(a.golden)
    ea, eb = evaluate(g, load(a.a)), evaluate(g, load(a.b))
    thresholds = load(a.thresholds) if a.thresholds else DEFAULT_THRESHOLDS

    rows, violations = [], []
    for s in list(STRATA) + ["global"]:
        ta, tb = ea["rates"].get(s), eb["rates"].get(s)
        if ta is None or tb is None:
            rows.append((s, ta, tb, None))
            continue
        delta_pp = (tb - ta) * 100
        rows.append((s, ta, tb, delta_pp))
        if s in thresholds.get("untouchable_strata", []) and delta_pp < 0:
            violations.append(f"untouchable stratum “{s}” loses {abs(delta_pp):.1f} pp")
        elif s != "global" and delta_pp < -abs(thresholds.get("max_loss_per_stratum_pp", 0)):
            violations.append(f"stratum “{s}” loses {abs(delta_pp):.1f} pp "
                              f"(max allowed {thresholds.get('max_loss_per_stratum_pp',0)})")
    tg_a, tg_b = ea["rates"]["global"], eb["rates"]["global"]
    if tg_a is not None and tg_b is not None:
        gain = (tg_b - tg_a) * 100
        if gain < thresholds.get("min_global_gain_pp", 0):
            violations.append(f"global gain {gain:+.1f} pp < required minimum "
                              f"{thresholds.get('min_global_gain_pp',0)} pp")

    verdict = "ACCEPTED" if not violations else "REJECTED"
    out = {"verdict": verdict, "violations": violations,
           "a": ea["rates"], "b": eb["rates"], "thresholds": thresholds}
    if a.json:
        print(L.dump_json(out))
        return 0 if verdict == "ACCEPTED" else 1

    L.title("A / B COMPARISON")
    print(f"  A = {a.a}\n  B = {a.b}\n")
    print(f"  {'STRATUM':<18} {'A':>8} {'B':>8} {'DELTA':>9}")
    for s, ta, tb, d in rows:
        fa = f"{ta*100:.1f}%" if ta is not None else "—"
        fb = f"{tb*100:.1f}%" if tb is not None else "—"
        fd = f"{d:+.1f} pp" if d is not None else "—"
        col = "" if d is None else (L.GRN if d > 0 else (L.RED if d < 0 else L.DIM))
        sep = f"{L.BOLD}" if s == "global" else ""
        print(f"  {sep}{s:<18} {fa:>8} {fb:>8} {col}{fd:>9}{L.RESET}")
    print()
    L.title("NON-REGRESSION THRESHOLD")
    for k, v in thresholds.items():
        if not k.startswith("_"):
            print(f"  {k:<32} {v}")
    print()
    if verdict == "ACCEPTED":
        L.ok("VERDICT: ACCEPTED — the threshold defined before testing is met.")
    else:
        L.err("VERDICT: REJECTED")
        for v in violations:
            L.err("  " + v)
        print()
        L.info("  An evaluation protocol with no predefined consequence measures nothing:")
        L.info("  it justifies. Keep the old version, or fix the regression.")
    print()
    L.warn("NOT COVERED — carry over as is into the final report:")
    L.info("  · behavior on cases absent from the golden set")
    L.info("  · drift over time")
    L.info("  · interactions with the rest of the system")
    L.info("  · a determined adversary, beyond the attacks already thought of")
    return 0 if verdict == "ACCEPTED" else 1


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Forge — test bench")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init"); p.add_argument("--out", default=""); p.add_argument("--cases", type=int, default=20)
    p.add_argument("--name", default="golden-set"); p.set_defaults(fn=cmd_init)

    p = sub.add_parser("validate"); p.add_argument("golden"); p.set_defaults(fn=cmd_validate)

    p = sub.add_parser("score"); p.add_argument("--golden", required=True)
    p.add_argument("--results", required=True); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_score)

    p = sub.add_parser("compare"); p.add_argument("--golden", required=True)
    p.add_argument("--a", required=True); p.add_argument("--b", required=True)
    p.add_argument("--thresholds", default=""); p.add_argument("--json", action="store_true")
    p.set_defaults(fn=cmd_compare)

    p = sub.add_parser("template-thresholds")
    p.set_defaults(fn=lambda a: (print(json.dumps(DEFAULT_THRESHOLDS, ensure_ascii=False, indent=2)), 0)[1])

    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
