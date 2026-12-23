#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf-lint.py — detects the 22 anti-patterns of references/05-antipatterns.md.

Usage:
  python3 pf-lint.py <file|-> [--json] [--only R-03,R-04] [--ignore R-13]
                     [--min-severity info|warn|severe]
                     [--profile prompt|doc|skill|code]

A finding is a CANDIDATE, not a verdict. See references/05 §"Using the linter correctly".
"""
from __future__ import annotations

import argparse
import re
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pf_lib as L  # noqa: E402

SEV_ORDER = {"info": 0, "warn": 1, "severe": 2}

# The linter is calibrated for PROMPTS. Applying it as is to documentation or to a
# skill produces noise: those artifacts have no single objective, no output format,
# and their length is legitimate. Profiles disable the rules that make no sense
# outside the context of an executable prompt.
PROFILES = {
    # prompt: executable artifact submitted to a model — every rule applies
    "prompt": set(),
    # doc: explanatory prose. Negations, qualitative quantifiers and opposing terms
    # are descriptive vocabulary there, not instructions.
    "doc":    {"R-01", "R-02", "R-03", "R-04", "R-06", "R-07", "R-11", "R-12",
               "R-13", "R-17", "R-18", "R-19", "R-21", "R-22"},
    # skill: SKILL.md — instruction document that is long by nature, with no output format
    "skill":  {"R-02", "R-04", "R-06", "R-07", "R-11", "R-17", "R-18", "R-21"},
    # code: source. Prompt-writing rules do not apply.
    "code":   {"R-01", "R-02", "R-03", "R-04", "R-06", "R-07", "R-11", "R-12",
               "R-13", "R-15", "R-17", "R-18", "R-19", "R-21", "R-22"},
}

# A single flaw repeated twenty times drowns out the others. Display and penalty are
# capped per rule: beyond the cap, the message counts once and reports the recurrence.
MAX_PER_RULE = 3


class Finding:
    __slots__ = ("rule", "sev", "title", "detail", "excerpt", "line", "fix")

    def __init__(self, rule, sev, title, detail, excerpt="", line=0, fix=""):
        self.rule, self.sev, self.title = rule, sev, title
        self.detail, self.excerpt, self.line, self.fix = detail, excerpt, line, fix

    def as_dict(self):
        return {"rule": self.rule, "severity": self.sev, "title": self.title,
                "detail": self.detail, "excerpt": self.excerpt, "line": self.line,
                "fix": self.fix}


def line_of(text: str, pos: int) -> int:
    return text.count("\n", 0, pos) + 1


def snip(s: str, n: int = 90) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


# ------------------------------------------------------------------ rules
def check(text: str) -> list:
    f: list = []
    # The provenance block is a documentation header: it is not part of the
    # analyzed artifact. It is removed BEFORE segmenting, otherwise every
    # position (segments, lines, XML spans) is shifted and the real objective
    # falls outside the head window. compute_metrics does the same removal and
    # reads the block's presence from the raw text.
    body = L.strip_provenance(text)
    segs = L.segment(body)
    m = L.compute_metrics(text, segs)
    total_tok = max(1, m.tokens_est)
    long_prompt = total_tok > 1000

    # --- A. Ambiguity and underspecification ------------------------------
    if not m.has_objective:
        f.append(Finding("R-01", "severe", "Objective missing or buried",
                         "No objective statement detected in the first 600 characters.",
                         fix="Add one sentence at the top: action verb + object + observable result."))

    if not m.has_output_format:
        f.append(Finding("R-02", "severe", "Output format not specified",
                         "No indication of structure, schema or output tag.",
                         fix="Describe the exact structure, or demonstrate it with an example (T-08 then T-03)."))
    for mt in L.VAGUE_RE.finditer(body):
        ctx = body[max(0, mt.start() - 60): mt.end() + 60]
        if re.search(r"\b(?:format|répon|sortie|résultat|output|response|answer|result|structure)\b", ctx, re.I):
            f.append(Finding("R-02", "warn", "Format described with a vague term",
                             f"The term “{mt.group(0)}” defines no verifiable criterion.",
                             snip(ctx), line_of(body, mt.start()),
                             "Replace it with the exact expected structure."))
            break

    for mt in L.NEGATIVE_RE.finditer(body):
        after = body[mt.end(): mt.end() + 220]
        has_alt = re.search(r"\b(?:à\s+la\s+place|plutôt|au\s+lieu|instead|rather|utilise|écris|réponds|use|write|respond|answer)\b",
                            after, re.I)
        if not has_alt:
            f.append(Finding("R-03", "warn", "Constraint phrased in the negative",
                             "Prohibition with no replacement behavior.",
                             snip(body[max(0, mt.start() - 30): mt.end() + 90]),
                             line_of(body, mt.start()),
                             "Rephrase as a positive prescription, or add the expected behavior."))
    if len(L.NEGATIVE_RE.findall(body)) > 6:
        f.append(Finding("R-03", "warn", "High density of prohibitions",
                         f"{len(L.NEGATIVE_RE.findall(body))} negative phrasings detected.",
                         fix="Convert the most critical ones into positive prescriptions."))

    for mt in L.FUZZY_QTY_RE.finditer(body):
        ctx = body[max(0, mt.start() - 50): mt.end() + 50]
        if not re.search(r"\d", ctx):
            f.append(Finding("R-04", "warn", "Unquantified quantifier",
                             f"“{mt.group(0)}” lets the model choose the extent.",
                             snip(ctx), line_of(body, mt.start()),
                             "Give numbers: “3 to 5 examples”, “200 to 300 words”, “at most 10 lines”."))

    # R-05: human call — only flags the clue
    jargon = re.findall(r"\b(?:ticket|compte|instance|client|article|item|entrée|objet|ressource|"
                        r"record|entity|asset)\b", body, re.I)
    if len(jargon) >= 3 and not re.search(r"\b(?:définition|on\s+appelle|désigne|signifie|glossaire|"
                                          r"definition|refers?\s+to|means)\b", body, re.I):
        f.append(Finding("R-05", "info", "Undefined polysemous vocabulary",
                         f"{len(jargon)} occurrences of ambiguous terms with no definitions block.",
                         fix="Add a Definitions block (references/03, block 5). Human judgment required."))

    # --- B. Structure and position ----------------------------------------
    if long_prompt:
        n = len(segs)
        for s in segs:
            if s.kind in ("para", "list") and (L.IMPERATIVE_FR.search(s.text) or L.IMPERATIVE_EN.search(s.text)):
                rel = s.index / max(1, n - 1)
                if 0.30 < rel < 0.72 and s.tokens > 25:
                    f.append(Finding("R-06", "warn", "Critical instruction buried",
                                     f"Instruction at {int(rel*100)}% of the prompt, outside the primacy and recency zones.",
                                     snip(s.text), line_of(body, s.start),
                                     "Move it to the end, or repeat it at head + tail (T-15)."))
                    break

    if segs:
        n = len(segs)
        for s in segs:
            if s.index >= n * 0.66 and s.tokens > 500 and s.kind in ("para", "fence", "xml"):
                f.append(Finding("R-07", "severe", "Long data at the end of the prompt",
                                 f"Block of ~{s.tokens} tokens in the last third.",
                                 snip(s.text), line_of(body, s.start),
                                 "Documents at the top, instructions and question at the end (references/02 §2)."))
                break

    xml_spans = [(s.start, s.end) for s in segs if s.kind in ("xml", "fence")]
    for mt in L.PLACEHOLDER_RE.finditer(body):
        inside = any(a <= mt.start() < b for a, b in xml_spans)
        if not inside:
            f.append(Finding("R-08", "severe", "Injected content not delimited",
                             f"Substitution placeholder “{mt.group(0)}” outside any tagged block.",
                             snip(body[max(0, mt.start() - 60): mt.end() + 60]),
                             line_of(body, mt.start()),
                             "Wrap it in a tag + a non-authority declaration (references/08 §2)."))
            break

    # R-10: cache boundary on variable content
    for mt in re.finditer(r"cache_control", body):
        window = body[mt.start(): mt.start() + 400]
        if re.search(r"\b(?:timestamp|horodat|now\(\)|datetime|session_id|user_message|"
                     r"message\s+utilisateur|user\s+message|\{\{|\$\{)", window, re.I):
            f.append(Finding("R-10", "severe", "Cache boundary on variable content",
                             "cache_control right next to variable content.",
                             snip(window), line_of(body, mt.start()),
                             "Move the boundary to the last block that is identical across requests. "
                             "A misplaced boundary costs 25% more than no cache at all."))
            break

    # --- C. Conflicts -----------------------------------------------------
    for pat_a, pat_b, label in L.CONFLICT_PAIRS:
        ma, mb = re.search(pat_a, body, re.I), re.search(pat_b, body, re.I)
        if ma and mb:
            f.append(Finding("R-11", "severe", "Potentially contradictory instructions",
                             f"Conflict detected: {label}.",
                             f"“{snip(ma.group(0), 40)}” ↔ “{snip(mb.group(0), 40)}”",
                             line_of(body, min(ma.start(), mb.start())),
                             "Resolve it, or rank explicitly: “in case of conflict, X takes precedence”."))

    rules_count = len(re.findall(r"^\s*(?:[-*+•]|\d+[.)])\s+.{0,200}$", body, re.M))
    imperative_rules = sum(1 for ln in body.split("\n")
                           if re.match(r"^\s*(?:[-*+•]|\d+[.)])\s", ln)
                           and (L.IMPERATIVE_FR.search(ln) or L.IMPERATIVE_EN.search(ln)))
    if imperative_rules > 5 and not re.search(
            r"\b(?:en\s+cas\s+de\s+conflit|prime|priorité|l'emporte|hiérarchie|"
            r"in\s+case\s+of\s+conflict|takes?\s+precedence|priority)\b", body, re.I):
        f.append(Finding("R-12", "warn", "Rule set with no tie-breaker",
                         f"{imperative_rules} imperative rules, no indication of priority.",
                         fix="Add a tie-breaking line at the end of the list."))

    role = re.search(r"(?:tu\s+es|vous\s+êtes|you\s+are)\b(.{0,600})", body, re.I | re.S)
    if role:
        seg_txt = role.group(1).split("\n\n")[0]
        if len(seg_txt.split()) > 60:
            f.append(Finding("R-13", "info", "Over-constrained persona",
                             f"Role block of ~{len(seg_txt.split())} words.",
                             snip(seg_txt), line_of(body, role.start()),
                             "One functional role sentence is enough (references/11 no. 10)."))

    # --- D. Economy -------------------------------------------------------
    imp_sents = [s for s in L.sentences(body)
                 if (L.IMPERATIVE_FR.search(s) or L.IMPERATIVE_EN.search(s)) and 6 < len(s.split()) < 60]
    seen = []
    for s in imp_sents:
        for prev in seen:
            if L.jaccard(s, prev) > 0.62:
                f.append(Finding("R-14", "info", "Possible redundancy between two rules",
                                 "Two very similar imperative instructions.",
                                 f"“{snip(prev, 60)}” ≈ “{snip(s, 60)}”", 0,
                                 "Merge them, or mark the repetition as intentional (T-15)."))
                break
        else:
            seen.append(s)
            continue
        break

    if m.examples > 5:
        f.append(Finding("R-15", "warn", "Too many examples",
                         f"{m.examples} examples detected; the official recommendation is 3 to 5.",
                         fix="Trim, favoring diversity over number."))

    if m.tokens_est > 4000:
        f.append(Finding("R-17", "warn", "Very long prompt",
                         f"~{L.fmt_int(m.tokens_est)} estimated tokens (watch threshold: 4,000).",
                         fix="Audit block by block: what is lost by removing this one?"))

    # --- E. Reliability ---------------------------------------------------
    extraction_like = re.search(
        r"\b(?:extrai[st]|extraction|champ[s]?|renvoie|retourne|returns?|json|schéma|schema|"
        r"d'après\s+(?:le|les)\s+document|selon\s+(?:le|les)\s+source|"
        r"according\s+to\s+the\s+(?:document|source)|"
        r"extract|field|based\s+on\s+the\s+(?:document|source|context))\b", body, re.I)
    if extraction_like and not m.uncertainty_allowed:
        f.append(Finding("R-18", "severe", "No fallback answer allowed",
                         "Extraction or document-answering task with no permission to express uncertainty.",
                         fix="Explicitly allow absence: “If the information is not "
                                   "in the sources, write exactly: …” (T-09). "
                                   "This is the direct cause of the RAG failure mode measured at −13.3 pp."))

    for mt in L.QUALITY_INJ_RE.finditer(body):
        window = body[mt.start(): mt.end() + 260]
        if not L.PROCEDURE_RE.search(window):
            f.append(Finding("R-19", "warn", "Unverifiable quality requirement",
                             f"“{snip(mt.group(0), 45)}” with no verification procedure.",
                             snip(window), line_of(body, mt.start()),
                             "Describe the act: “recompute and show the calculation”, “quote the document identifier”."))
            break

    # --- F. Portability ---------------------------------------------------
    if L.PREFILL_RE.search(body):
        f.append(Finding("R-21", "severe", "Dependency on a removed capability",
                         "Reference to prefilling the assistant response.",
                         fix="Prefilling the last assistant turn is no longer accepted as of "
                                   "Claude 4.6 (400 error). Migrate — references/09 §2."))

    if not m.has_provenance:
        f.append(Finding("R-22", "info", "No provenance block",
                         "No target model, calibration date or contract documented.",
                         fix="python3 scripts/pf-header.py — references/10."))

    return f


SCORE_WEIGHTS = {"severe": 9, "warn": 4, "info": 1}


def cap_findings(findings: list) -> list:
    """Limit each rule to MAX_PER_RULE occurrences and annotate the rest.

    Called by pf-lint, pf-audit and pf-diff: without it, the same file gets a
    different score depending on the tool, which makes no sense to the user.
    """
    seen: dict = {}
    capped, extras = [], {}
    for x in findings:
        n = seen.get(x.rule, 0) + 1
        seen[x.rule] = n
        if n <= MAX_PER_RULE:
            capped.append(x)
        else:
            extras[x.rule] = extras.get(x.rule, 0) + 1
    for rule, n in extras.items():
        for x in capped:
            if x.rule == rule:
                x.detail += f"  (+{n} more occurrence(s) of this rule)"
                break
    return capped


def score(findings: list) -> int:
    penalty = sum(SCORE_WEIGHTS.get(x.sev, 1) for x in findings)
    return max(0, 100 - penalty)


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt Forge — anti-pattern detection")
    ap.add_argument("file")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--only", default="")
    ap.add_argument("--ignore", default="")
    ap.add_argument("--min-severity", default="info", choices=["info", "warn", "severe"])
    ap.add_argument("--profile", default="prompt", choices=sorted(PROFILES),
                    help="disable rules that are irrelevant outside an executable prompt")
    a = ap.parse_args()

    text = L.read_artifact(a.file)
    findings = check(text)

    only = {x.strip().upper() for x in a.only.split(",") if x.strip()}
    ign = {x.strip().upper() for x in a.ignore.split(",") if x.strip()} | PROFILES[a.profile]
    lo = SEV_ORDER[a.min_severity]
    findings = [x for x in findings
                if (not only or x.rule in only) and x.rule not in ign
                and SEV_ORDER[x.sev] >= lo]

    findings = cap_findings(findings)

    sc = score(findings)

    if a.json:
        print(L.dump_json({
            "tool": "pf-lint", "version": L.VERSION,
            "file": a.file, "profile": a.profile, "score": sc,
            "rules_disabled_by_profile": sorted(PROFILES[a.profile]),
            "total": len(findings),
            "by_severity": {s: sum(1 for x in findings if x.sev == s)
                            for s in ("severe", "warn", "info")},
            "findings": [x.as_dict() for x in findings],
        }))
        return 0

    L.title(f"PROMPT FORGE — LINT — {a.file}   [profile: {a.profile}]")
    if PROFILES[a.profile]:
        L.info(f"{L.DIM}Rules disabled by the “{a.profile}” profile: "
               f"{', '.join(sorted(PROFILES[a.profile]))}{L.RESET}")
    if not findings:
        L.ok("No findings.")
    order = {"severe": 0, "warn": 1, "info": 2}
    for x in sorted(findings, key=lambda y: (order[y.sev], y.rule)):
        badge = {"severe": f"{L.RED}SEVERE{L.RESET}", "warn": f"{L.YEL}WARN  {L.RESET}",
                 "info": f"{L.DIM}info  {L.RESET}"}[x.sev]
        loc = f" ·L{x.line}" if x.line else ""
        print(f"\n{badge} {L.BOLD}{x.rule}{L.RESET}{loc} — {x.title}")
        print(f"       {x.detail}")
        if x.excerpt:
            print(f"       {L.DIM}» {x.excerpt}{L.RESET}")
        if x.fix:
            print(f"       {L.GRN}→{L.RESET} {x.fix}")

    print()
    L.title("SUMMARY")
    for s in ("severe", "warn", "info"):
        n = sum(1 for x in findings if x.sev == s)
        if n:
            print(f"  {s:<6} {n}")
    print(f"\n  {L.BOLD}Score: {sc}/100{L.RESET}")
    print()
    L.warn("A finding is a CANDIDATE, not a verdict. Several rules have legitimate")
    L.warn("exceptions. Mechanically fixing every finding is exactly the behavior that")
    L.warn("produces the regressions described in references/01 §1.")
    L.info("The score is for before/after comparison, never a target to maximize.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
