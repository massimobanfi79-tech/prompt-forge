#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf-diff.py — structural diff between two versions of an artifact.

Unlike `diff`, this script compares what matters to a model: blocks that
appeared/disappeared, instructions added/removed, budget, position,
and how the lint findings evolved.

Usage:
  python3 pf-diff.py <before> <after> [--json] [--text]
"""
from __future__ import annotations

import argparse
import difflib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pf_lib as L  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "pf_lint", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pf-lint.py"))
pf_lint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pf_lint)


def instruction_set(text: str):
    return [s for s in L.sentences(text)
            if L.IMPERATIVE_FR.search(s) or L.IMPERATIVE_EN.search(s)]


def match_removed(item, pool, thresh=0.55):
    best, score = None, 0.0
    for cand in pool:
        j = L.jaccard(item, cand)
        if j > score:
            best, score = cand, j
    return (best, score) if score >= thresh else (None, score)


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Forge — structural diff")
    ap.add_argument("before")
    ap.add_argument("after")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--text", action="store_true", help="add the unified text diff")
    a = ap.parse_args()

    ta, tb = L.read_artifact(a.before), L.read_artifact(a.after)
    # ba/bb: body without the provenance block, for the text comparison.
    # compute_metrics and check remove that block themselves: they are given the
    # raw text, otherwise has_provenance falls back to false and R-22 fires wrongly.
    ba, bb = L.strip_provenance(ta), L.strip_provenance(tb)
    ma, mb = L.compute_metrics(ta), L.compute_metrics(tb)
    fa, fb = pf_lint.cap_findings(pf_lint.check(ta)), pf_lint.cap_findings(pf_lint.check(tb))
    ra, rb = {x.rule for x in fa}, {x.rule for x in fb}

    ia, ib = instruction_set(ba), instruction_set(bb)
    added, modified, removed = [], [], []
    used = set()
    for s in ib:
        m, sc = match_removed(s, ia)
        if m is None:
            added.append(s)
        else:
            used.add(m)
            if sc < 0.97:
                modified.append((m, s, round(sc, 2)))
    for s in ia:
        if s not in used and not any(L.jaccard(s, x) >= 0.97 for x in ib):
            removed.append(s)

    payload = {
        "tool": "pf-diff", "version": L.VERSION,
        "before": a.before, "after": a.after,
        "tokens": {"before": ma.tokens_est, "after": mb.tokens_est,
                   "delta": mb.tokens_est - ma.tokens_est,
                   "delta_pct": round((mb.tokens_est - ma.tokens_est) / max(1, ma.tokens_est) * 100, 1)},
        "lint_score": {"before": pf_lint.score(fa), "after": pf_lint.score(fb)},
        "resolved_rules": sorted(ra - rb),
        "new_rules": sorted(rb - ra),
        "persistent_rules": sorted(ra & rb),
        "instructions": {"added": added, "removed": removed,
                         "modified": [{"before": x, "after": y, "similarity": s}
                                      for x, y, s in modified]},
        "structure": {
            "xml_blocks": {"before": ma.xml_blocks, "after": mb.xml_blocks},
            "examples": {"before": ma.examples, "after": mb.examples},
            "negations": {"before": ma.negatives, "after": mb.negatives},
            "vague_terms": {"before": ma.vague_terms, "after": mb.vague_terms},
            "uncertainty_allowed": {"before": ma.uncertainty_allowed,
                                    "after": mb.uncertainty_allowed},
        },
    }

    if a.json:
        print(L.dump_json(payload))
        return 0

    L.title(f"PROMPT FORGE — STRUCTURAL DIFF")
    print(f"  before: {a.before}\n  after : {a.after}\n")

    t = payload["tokens"]
    sign = "+" if t["delta"] >= 0 else ""
    print(f"  {'Estimated tokens':<26} {L.fmt_int(t['before'])} → {L.fmt_int(t['after'])}"
          f"   ({sign}{L.fmt_int(t['delta'])}, {sign}{t['delta_pct']}%)")
    s = payload["lint_score"]
    print(f"  {'Lint score':<26} {s['before']}/100 → {s['after']}/100")
    print()

    L.title("FINDINGS")
    if payload["resolved_rules"]:
        L.ok("resolved   : " + ", ".join(payload["resolved_rules"]))
    if payload["persistent_rules"]:
        L.warn("persistent : " + ", ".join(payload["persistent_rules"]))
    if payload["new_rules"]:
        L.err("NEW        : " + ", ".join(payload["new_rules"]))
        L.info("  A newly appeared rule is a regression introduced by the rewrite.")
    if not (ra | rb):
        L.ok("no findings on either side")
    print()

    L.title("INSTRUCTIONS")
    st = payload["structure"]
    print(f"  {'':<26} {'before':>8} {'after':>8}")
    for label, key in (("XML blocks", "xml_blocks"), ("Examples", "examples"),
                       ("Negations", "negations"), ("Vague terms", "vague_terms")):
        print(f"  {label:<26} {str(st[key]['before']):>8} {str(st[key]['after']):>8}")
    u = st["uncertainty_allowed"]
    print(f"  {'Uncertainty allowed':<26} {('yes' if u['before'] else 'no'):>8} "
          f"{('yes' if u['after'] else 'no'):>8}")
    print()

    ins = payload["instructions"]
    if ins["added"]:
        print(f"  {L.GRN}+ {len(ins['added'])} instruction(s) added{L.RESET}")
        for s2 in ins["added"][:6]:
            print(f"      + {s2[:96]}")
    if ins["removed"]:
        print(f"  {L.RED}− {len(ins['removed'])} instruction(s) removed{L.RESET}")
        for s2 in ins["removed"][:6]:
            print(f"      − {s2[:96]}")
        L.warn("  Check that each removal is deliberate and recorded in the provenance block.")
    if ins["modified"]:
        print(f"  {L.YEL}~ {len(ins['modified'])} instruction(s) rephrased{L.RESET}")
        for d in ins["modified"][:5]:
            print(f"      − {d['before'][:88]}")
            print(f"      + {d['after'][:88]}")
    print()

    if a.text:
        L.title("TEXT DIFF")
        for line in difflib.unified_diff(ba.splitlines(), bb.splitlines(),
                                         a.before, a.after, lineterm="", n=2):
            col = L.GRN if line.startswith("+") else (L.RED if line.startswith("-") else "")
            print(f"{col}{line}{L.RESET}")
        print()

    L.warn("This diff compares static properties. It does NOT say whether the artifact")
    L.warn("fulfills its contract better: only a test bench measures that (pf-bench.py).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
