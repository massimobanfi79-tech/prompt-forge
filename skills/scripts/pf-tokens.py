#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf-tokens.py — token budget, position map, cache boundary.

Usage:
  python3 pf-tokens.py <file|-> [--model NAME] [--json] [--compare OTHER]
                       [--input-price 5.0]

WARNING: the estimate is offline, ±20% margin. The only authoritative measurement
is the provider's count_tokens endpoint, free. See references/02 §3.
"""
from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pf_lib as L  # noqa: E402

# Minimum caching thresholds — indicative, to be rechecked against the official
# documentation of the target model. These values change with every model generation.
CACHE_MIN_HINT = {
    "default": 1024,
    "note": ("Observed thresholds range from 512 to 4096 tokens depending on the model. "
             "Check the target model's threshold in the official documentation: "
             "hard-coding this value guarantees it will be wrong in six months."),
}

CACHE_MULT = {"write_5m": 1.25, "write_1h": 2.00, "read": 0.10}

ZONES = ("head (0-25%)", "body (25-70%)", "tail (70-100%)")


def position_map(text: str, segs, total_tokens: int):
    """Position map: where the instructions sit within the prompt."""
    n = len(segs)
    zones = {z: 0 for z in ZONES}
    instr_zones = dict(zones)
    for s in segs:
        rel = s.index / max(1, n - 1)
        z = ZONES[0] if rel <= 0.25 else (ZONES[1] if rel < 0.70 else ZONES[2])
        zones[z] += s.tokens
        if L.IMPERATIVE_FR.search(s.text) or L.IMPERATIVE_EN.search(s.text):
            instr_zones[z] += s.tokens
    return zones, instr_zones


def cache_analysis(text: str, segs):
    """Suggest a cache boundary: the last stable segment."""
    variable_re = __import__("re").compile(
        r"\{\{?\s*\w+\s*\}?\}|\$\{?\w+\}?|%\(?\w*\)?[sd]|<[A-Z_]{3,}>|"
        r"timestamp|horodat|datetime|now\(\)|session_id|message\s+utilisateur|user\s+message|user_message",
        __import__("re").I)
    last_stable = -1
    first_variable = None
    for s in segs:
        if variable_re.search(s.text):
            if first_variable is None:
                first_variable = s
        elif first_variable is None:
            last_stable = s.index
    stable_tokens = sum(s.tokens for s in segs if s.index <= last_stable)
    return last_stable, first_variable, stable_tokens


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Forge — token budget")
    ap.add_argument("file")
    ap.add_argument("--model", default="target model not specified")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--compare", default="")
    ap.add_argument("--input-price", type=float, default=0.0,
                    help="price in USD per million input tokens, for the cost calculation")
    a = ap.parse_args()

    text = L.read_artifact(a.file)
    segs = L.segment(text)
    m = L.compute_metrics(text, segs)
    zones, instr_zones = position_map(text, segs, m.tokens_est)
    last_stable, first_var, stable_tok = cache_analysis(text, segs)

    payload = {
        "tool": "pf-tokens", "version": L.VERSION,
        "file": a.file, "target_model": a.model,
        "kind": m.kind,
        "characters": m.chars, "words": m.words, "lines": m.lines,
        "estimated_tokens": m.tokens_est,
        "tokens_low": m.tokens_lo, "tokens_high": m.tokens_hi,
        "margin": f"±{int(L.TOKEN_MARGIN*100)}%",
        "segments": len(segs),
        "token_distribution": zones,
        "instruction_distribution": instr_zones,
        "cache": {
            "last_stable_segment": last_stable,
            "cacheable_tokens": stable_tok,
            "first_variable_segment": (first_var.index if first_var else None),
            "indicative_min_threshold": CACHE_MIN_HINT["default"],
            "note": CACHE_MIN_HINT["note"],
        },
        "warning": ("Offline estimate. The only authoritative measurement is the "
                    "provider's count_tokens, free, against the TARGET MODEL."),
    }

    if a.compare:
        t2 = L.read_artifact(a.compare)
        m2 = L.compute_metrics(t2)
        payload["comparison"] = {
            "file": a.compare,
            "estimated_tokens": m2.tokens_est,
            "delta": m2.tokens_est - m.tokens_est,
            "delta_pct": round((m2.tokens_est - m.tokens_est) / max(1, m.tokens_est) * 100, 1),
        }

    if a.input_price > 0:
        p = a.input_price / 1_000_000
        payload["cost_usd"] = {
            "no_cache": round(m.tokens_est * p, 6),
            "cache_write_5m": round(stable_tok * p * CACHE_MULT["write_5m"]
                                    + (m.tokens_est - stable_tok) * p, 6),
            "cache_read": round(stable_tok * p * CACHE_MULT["read"]
                                + (m.tokens_est - stable_tok) * p, 6),
        }

    if a.json:
        print(L.dump_json(payload))
        return 0

    L.title(f"PROMPT FORGE — BUDGET — {a.file}")
    print(f"{'Target model':<24} {a.model}")
    print(f"{'Detected kind':<24} {m.kind}")
    print(f"{'Characters / words':<24} {L.fmt_int(m.chars)} / {L.fmt_int(m.words)}")
    print(f"{'Estimated tokens':<24} {L.fmt_int(m.tokens_est)}  "
          f"[{L.fmt_int(m.tokens_lo)} – {L.fmt_int(m.tokens_hi)}]  (±{int(L.TOKEN_MARGIN*100)}%)")
    print(f"{'Segments':<24} {len(segs)}")
    print()

    L.title("POSITION MAP")
    print(f"  {'ZONE':<18} {'TOKENS':>8} {'OF WHICH INSTRUCTIONS':>22}")
    for z in ZONES:
        print(f"  {z:<18} {L.fmt_int(zones[z]):>8} {L.fmt_int(instr_zones[z]):>22}")
    print()
    if instr_zones[ZONES[1]] > instr_zones[ZONES[2]] and m.tokens_est > 1000:
        L.warn("More instructions in the body than in the tail, on a long prompt.")
        L.warn("A zone disadvantaged by position bias — see references/02 §2.")
    else:
        L.ok("Instruction distribution consistent with the favored zones.")
    print()

    L.title("CACHE BOUNDARY")
    if last_stable < 0:
        L.warn("No stable segment detected at the head — variable content from the start.")
        L.info("  Caching will bring nothing as long as no stable prefix exists.")
    else:
        print(f"  Last stable segment         : #{last_stable}")
        print(f"  Cacheable tokens (est.)     : {L.fmt_int(stable_tok)}")
        if first_var is not None:
            print(f"  First variable segment      : #{first_var.index}")
            print(f"  {L.DIM}» {(first_var.text[:70]).strip()}…{L.RESET}")
        print(f"\n  {L.GRN}→{L.RESET} Set cache_control at the end of segment #{last_stable}.")
        if stable_tok < CACHE_MIN_HINT["default"]:
            L.warn(f"Cacheable prefix estimated at {L.fmt_int(stable_tok)} tokens: possibly "
                   f"below the model's minimum threshold.")
            L.warn("Below the threshold, caching is ignored with NO error or warning.")
    print(f"  {L.DIM}{CACHE_MIN_HINT['note']}{L.RESET}")
    print()

    if "comparison" in payload:
        c = payload["comparison"]
        L.title("COMPARISON")
        sign = "+" if c["delta"] >= 0 else ""
        print(f"  {a.file:<40} {L.fmt_int(m.tokens_est):>8}")
        print(f"  {c['file']:<40} {L.fmt_int(c['estimated_tokens']):>8}")
        print(f"  {'delta':<40} {sign}{L.fmt_int(c['delta']):>7}  ({sign}{c['delta_pct']}%)")
        print()

    if "cost_usd" in payload:
        L.title("ESTIMATED COST PER CALL (USD)")
        for k, v in payload["cost_usd"].items():
            print(f"  {k:<24} {v:.6f}")
        print(f"\n  {L.DIM}Official multipliers: 5 min write ×1.25 · 1 h write ×2.0 "
              f"· read ×0.1{L.RESET}")
        print(f"  {L.YEL}!{L.RESET} A boundary placed on variable content never produces")
        print(f"    a cache hit: you pay ×1.25 on every call, indefinitely.")
        print()

    L.warn(payload["warning"])
    L.info("  Exact command:")
    L.info("    client.messages.count_tokens(model=…, system=…, tools=[…], messages=[…])")
    L.info("  Reminder: tool definitions count, and tokenization has varied")
    L.info("  by about 30% between model generations (references/11 no. 6).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
