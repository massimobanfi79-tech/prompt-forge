#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf-audit.py — full audit of an artifact: metrics, structure, flaws, score.

Usage:
  python3 pf-audit.py <file|-> [--json] [--model NAME] [--before OTHER]
                      [--profile prompt|doc|skill|code]

The score is for COMPARING before/after, never a target to maximize.
An artifact at 62/100 that satisfies its contract is better than one at 94/100
that does not. See references/01.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pf_lib as L  # noqa: E402
import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "pf_lint", os.path.join(os.path.dirname(os.path.abspath(__file__)), "pf-lint.py"))
pf_lint = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pf_lint)

# The 3 mandatory blocks of references/03 §2
REQUIRED_BLOCKS = ("Objective", "Format", "Task")


def structure_report(text: str, segs, m: L.Metrics):
    """Detect the presence of the canonical blocks of references/03."""
    t = text.lower()
    detected = {
        "Frame": bool(__import__("re").search(r"\b(?:tu\s+es|vous\s+êtes|you\s+are|rôle\s*:|role\s*:)", t)),
        "Objective": m.has_objective,
        "Motivation": bool(__import__("re").search(r"\b(?:parce\s+que|car\b|afin\s+de|pour\s+que|"
                                                   r"la\s+raison|because|so\s+that|in\s+order\s+to)", t)),
        "Data": m.xml_blocks > 0 or m.placeholders > 0 or m.code_blocks > 0,
        "Definitions": bool(__import__("re").search(r"\b(?:définition|glossaire|on\s+appelle|désigne|"
                                                    r"definition|glossary|refers?\s+to)", t)),
        "Examples": m.examples > 0,
        "Procedure": bool(__import__("re").search(r"^\s*(?:\d+[.)]|étape\s+\d|step\s+\d)", text, __import__("re").M)),
        "Scope": bool(__import__("re").search(r"\b(?:périmètre|hors\s+(?:sujet|périmètre)|"
                                                  r"ne\s+traite\s+pas|scope|out\s+of\s+scope)", t)),
        "Refusal": bool(__import__("re").search(r"\b(?:refuse|refus|décline|ne\s+réponds\s+pas|"
                                              r"refuse|decline)", t)),
        "Format": m.has_output_format,
        "Instructions": m.imperatives > 0,
        "Task": bool(__import__("re").search(r"[?？]|\b(?:maintenant|à\s+présent|voici\s+(?:la|le)|"
                                              r"now\b|here\s+is)", t)),
    }
    return detected


CATEGORIES = {
    "clarity": ["R-01", "R-02", "R-04", "R-05"],
    "structure": ["R-06", "R-07", "R-09", "R-03"],
    "consistency": ["R-11", "R-12", "R-13"],
    "economy": ["R-14", "R-15", "R-16", "R-17"],
    "reliability": ["R-18", "R-19", "R-20"],
    "security": ["R-08", "R-10"],
    "maintenance": ["R-21", "R-22"],
}


def category_scores(findings):
    out = {}
    for cat, rules in CATEGORIES.items():
        pen = sum(pf_lint.SCORE_WEIGHTS.get(f.sev, 1) for f in findings if f.rule in rules)
        out[cat] = max(0, 100 - pen * 3)
    return out


def audit(text: str, model: str, profile: str = "prompt"):
    segs = L.segment(text)
    m = L.compute_metrics(text, segs)
    findings = pf_lint.cap_findings(
        [f for f in pf_lint.check(text) if f.rule not in pf_lint.PROFILES[profile]])
    struct = structure_report(text, segs, m)
    missing_required = [b for b in REQUIRED_BLOCKS if not struct.get(b)]
    return {
        "tool": "pf-audit", "version": L.VERSION,
        "target_model": model, "profile": profile,
        "metrics": {
            "kind": m.kind, "characters": m.chars, "words": m.words, "lines": m.lines,
            "estimated_tokens": m.tokens_est, "margin": f"±{int(L.TOKEN_MARGIN*100)}%",
            "segments": m.segments, "xml_blocks": m.xml_blocks, "code_blocks": m.code_blocks,
            "headings": m.headings, "examples": m.examples,
            "imperatives": m.imperatives, "negations": m.negatives,
            "vague_terms": m.vague_terms, "fuzzy_quantifiers": m.fuzzy_qty,
            "placeholders": m.placeholders,
            "uncertainty_allowed": m.uncertainty_allowed,
            "provenance_block": m.has_provenance,
        },
        "structure": struct,
        "missing_required_blocks": missing_required,
        "global_score": pf_lint.score(findings),
        "category_scores": category_scores(findings),
        "defects": {
            "total": len(findings),
            "severe": sum(1 for x in findings if x.sev == "severe"),
            "warn": sum(1 for x in findings if x.sev == "warn"),
            "info": sum(1 for x in findings if x.sev == "info"),
            "rules": sorted({x.rule for x in findings}),
        },
        "_findings": findings,
    }


def bar(v: int, width: int = 22) -> str:
    n = int(round(v / 100 * width))
    return "█" * n + "·" * (width - n)


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Forge — artifact audit")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--model", default="not specified")
    ap.add_argument("--before", default="", help="reference artifact to compare against")
    ap.add_argument("--profile", default="prompt", choices=sorted(pf_lint.PROFILES))
    a = ap.parse_args()

    text = L.read_artifact(a.file)
    rep = audit(text, a.model, a.profile)

    before = None
    if a.before:
        before = audit(L.read_artifact(a.before), a.model, a.profile)

    if a.json:
        rep.pop("_findings", None)
        if before:
            before.pop("_findings", None)
            rep["before_comparison"] = before
        print(L.dump_json(rep))
        return 0

    L.title(f"PROMPT FORGE — AUDIT — {a.file}   [profile: {a.profile}]")
    mt = rep["metrics"]
    print(f"{'Target model':<26} {rep['target_model']}")
    print(f"{'Kind':<26} {mt['kind']}")
    print(f"{'Estimated tokens':<26} {L.fmt_int(mt['estimated_tokens'])}  ({mt['margin']})")
    print(f"{'Segments · headings · XML':<26} {mt['segments']} · {mt['headings']} · {mt['xml_blocks']}")
    print(f"{'Imperatives · negations':<26} {mt['imperatives']} · {mt['negations']}")
    print(f"{'Vague · fuzzy quantif.':<26} {mt['vague_terms']} · {mt['fuzzy_quantifiers']}")
    print(f"{'Uncertainty allowed':<26} {'yes' if mt['uncertainty_allowed'] else 'NO'}")
    print(f"{'Provenance block':<26} {'yes' if mt['provenance_block'] else 'NO'}")
    print()

    L.title("CANONICAL BLOCKS (references/03)")
    for name, present in rep["structure"].items():
        mark = f"{L.GRN}present{L.RESET}" if present else f"{L.DIM}absent {L.RESET}"
        req = f" {L.BOLD}(mandatory){L.RESET}" if name in REQUIRED_BLOCKS else ""
        print(f"  {name:<14} {mark}{req}")
    if rep["missing_required_blocks"]:
        print()
        L.err("Missing mandatory blocks: " + ", ".join(rep["missing_required_blocks"]))
        L.info("  An artifact missing one of them is structurally incomplete, whatever its length.")
    print()

    L.title("SCORES")
    for cat, v in rep["category_scores"].items():
        col = L.GRN if v >= 80 else (L.YEL if v >= 55 else L.RED)
        print(f"  {cat:<12} {col}{bar(v)}{L.RESET} {v:>3}/100")
    print(f"\n  {L.BOLD}{'GLOBAL':<12} {bar(rep['global_score'])} {rep['global_score']:>3}/100{L.RESET}")
    d = rep["defects"]
    print(f"\n  Defects: {d['total']}  ({d['severe']} severe · {d['warn']} warnings · {d['info']} info)")
    if d["rules"]:
        print(f"  Rules  : {', '.join(d['rules'])}")
    print()

    if before:
        L.title("BEFORE / AFTER COMPARISON")
        print(f"  {'':<18} {'before':>8} {'after':>8} {'delta':>8}")
        rows = [
            ("Global score", before["global_score"], rep["global_score"]),
            ("Tokens", before["metrics"]["estimated_tokens"], mt["estimated_tokens"]),
            ("Defects", before["defects"]["total"], d["total"]),
            ("Severe", before["defects"]["severe"], d["severe"]),
            ("Negations", before["metrics"]["negations"], mt["negations"]),
            ("Vague terms", before["metrics"]["vague_terms"], mt["vague_terms"]),
        ]
        for label, b, aft in rows:
            delta = aft - b
            sign = "+" if delta > 0 else ""
            print(f"  {label:<18} {b:>8} {aft:>8} {sign+str(delta):>8}")
        print()
        L.warn("These figures compare static properties. They do NOT measure whether")
        L.warn("the artifact fulfills its contract better — only a test bench does (pf-bench.py).")
        print()

    L.info("Finding details: python3 pf-lint.py " + a.file)
    L.warn("The score is for before/after comparison, never a target to maximize.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
