#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pf_lib.py — shared core of Prompt Forge. Python 3.8+, standard library only.

Contains: artifact reading, segmentation, token estimation, metrics,
output formatting. No network calls, no external dependencies.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import unicodedata
from dataclasses import dataclass, field, asdict
from typing import Any, Dict, Iterable, List, Optional, Tuple

VERSION = "1.0"

# ----------------------------------------------------------------- display
_TTY = sys.stdout.isatty() and os.environ.get("PF_NO_COLOR", "0") != "1"


def _c(code: str) -> str:
    return code if _TTY else ""


BOLD, DIM, RESET = _c("\033[1m"), _c("\033[2m"), _c("\033[0m")
RED, GRN, YEL, BLU = _c("\033[31m"), _c("\033[32m"), _c("\033[33m"), _c("\033[34m")

RULE = "─" * 66


def title(text: str) -> None:
    print(f"{RULE}\n{BOLD}{text}{RESET}\n{RULE}")


def info(text: str = "") -> None:
    print(text)


def ok(text: str) -> None:
    print(f"{GRN}✓{RESET} {text}")


def warn(text: str) -> None:
    print(f"{YEL}!{RESET} {text}")


def err(text: str) -> None:
    print(f"{RED}✗{RESET} {text}", file=sys.stderr)


def die(text: str, code: int = 1) -> None:
    err(text)
    sys.exit(code)


# ----------------------------------------------------------------- reading
def read_artifact(path: str) -> str:
    """Read a text artifact. Accepts '-' for stdin."""
    if path == "-":
        return sys.stdin.read()
    if not os.path.isfile(path):
        die(f"file not found: {path}")
    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        return fh.read()


def sha256_of(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


PROVENANCE_MARK = "PROMPT FORGE · PROVENANCE BLOCK"
# French marker, still detected so that blocks written by earlier versions are recognized.
PROVENANCE_MARK_FR = "PROMPT FORGE · BLOC DE PROVENANCE"


def strip_provenance(text: str) -> str:
    """Remove a provenance block (HTML comment, frontmatter, or marked block)."""
    out = text
    # leading YAML frontmatter containing schema: prompt-forge
    m = re.match(r"\A---\n(.*?)\n---\n", out, re.S)
    if m and "prompt-forge/provenance" in m.group(1):
        out = out[m.end():]
    # HTML comment containing the marker or 'prompt-forge ·'
    out = re.sub(r"<!--(?:(?!-->).)*?prompt-forge(?:(?!-->).)*?-->", "", out, flags=re.S | re.I)
    # block delimited by the marker
    for mark in (PROVENANCE_MARK, PROVENANCE_MARK_FR):
        out = re.sub(re.escape(mark) + r".*?(?:─{5,}|\Z)", "", out, flags=re.S)
    return out.strip()


# ----------------------------------------------------------------- tokens
# Offline estimate. The ONLY authoritative measurement is the provider's
# count_tokens endpoint (free). See references/02 §3 and references/11 no. 6.
#
# Method: word + punctuation counting, with a per-language factor calibrated
# on the order of magnitude commonly observed for modern BPE tokenizers.
# Stated margin: ±20%. Never use it to decide on a tight limit.

_FACTORS = {
    # tokens per word (approx.)
    "en": 1.32,
    "fr": 1.60,
    "code": 1.90,
    "mixed": 1.50,
}
TOKEN_MARGIN = 0.20


def detect_kind(text: str) -> str:
    """Guess the dominant kind: 'code', 'fr', 'en', 'mixed'."""
    sample = text[:20000]
    code_signals = len(re.findall(r"[{}\[\]();=<>]|\bdef\b|\bfunction\b|\bclass\b|=>|::", sample))
    words = max(1, len(re.findall(r"\w+", sample)))
    if code_signals / words > 0.18:
        return "code"
    fr_markers = len(re.findall(
        r"\b(le|la|les|des|une|un|est|sont|dans|pour|avec|que|qui|pas|plus|ne|sur|au|aux|ce|cette)\b",
        sample, re.I))
    en_markers = len(re.findall(
        r"\b(the|and|of|to|is|are|in|for|with|that|not|this|you|your|it|be|as)\b",
        sample, re.I))
    if fr_markers > en_markers * 1.2:
        return "fr"
    if en_markers > fr_markers * 1.2:
        return "en"
    return "mixed"


def estimate_tokens(text: str, kind: Optional[str] = None) -> Tuple[int, int, int, str]:
    """Return (estimate, low_bound, high_bound, kind)."""
    kind = kind or detect_kind(text)
    words = len(re.findall(r"\S+", text))
    # isolated punctuation and line breaks consume tokens
    extra = len(re.findall(r"[\n\t]", text)) * 0.5
    est = int(words * _FACTORS.get(kind, _FACTORS["mixed"]) + extra)
    lo = int(est * (1 - TOKEN_MARGIN))
    hi = int(est * (1 + TOKEN_MARGIN))
    return est, lo, hi, kind


# ----------------------------------------------------------------- segmentation
@dataclass
class Segment:
    index: int
    kind: str          # 'heading' | 'xml' | 'fence' | 'para' | 'list'
    name: str          # tag or heading name, if applicable
    start: int         # character offset
    end: int
    text: str

    @property
    def tokens(self) -> int:
        return estimate_tokens(self.text)[0]


_FENCE_RE = re.compile(r"^```.*?^```", re.S | re.M)
_XML_RE = re.compile(r"<([a-zA-Z_][\w:.-]*)(?:\s[^>]*)?>(.*?)</\1>", re.S)
_HEAD_RE = re.compile(r"^(#{1,6})\s+(.+)$", re.M)


def segment(text: str) -> List[Segment]:
    """Split the artifact into identifiable segments. Best-effort, non-recursive."""
    segs: List[Segment] = []
    taken: List[Tuple[int, int]] = []

    def overlaps(a: int, b: int) -> bool:
        return any(not (b <= s or a >= e) for s, e in taken)

    for m in _FENCE_RE.finditer(text):
        segs.append(Segment(0, "fence", "", m.start(), m.end(), m.group(0)))
        taken.append((m.start(), m.end()))
    for m in _XML_RE.finditer(text):
        if not overlaps(m.start(), m.end()):
            segs.append(Segment(0, "xml", m.group(1), m.start(), m.end(), m.group(0)))
            taken.append((m.start(), m.end()))
    for m in _HEAD_RE.finditer(text):
        if not overlaps(m.start(), m.end()):
            segs.append(Segment(0, "heading", m.group(2).strip(), m.start(), m.end(), m.group(0)))

    # remaining paragraphs
    pos = 0
    for s, e in sorted(taken):
        if s > pos:
            chunk = text[pos:s]
            for para in _split_paras(chunk, pos):
                segs.append(para)
        pos = max(pos, e)
    if pos < len(text):
        for para in _split_paras(text[pos:], pos):
            segs.append(para)

    segs.sort(key=lambda x: x.start)
    for i, s in enumerate(segs):
        s.index = i
    return segs


def _split_paras(chunk: str, offset: int) -> List[Segment]:
    out = []
    for m in re.finditer(r"[^\n](?:[^\n]|\n(?!\s*\n))*", chunk):
        t = m.group(0).strip()
        if not t:
            continue
        kind = "list" if re.match(r"^\s*(?:[-*+•]|\d+[.)])\s", t) else "para"
        out.append(Segment(0, kind, "", offset + m.start(), offset + m.end(), t))
    return out


# ----------------------------------------------------------------- lexicons
IMPERATIVE_FR = re.compile(
    r"\b(?:tu\s+(?:dois|devras|ne\s+dois)|il\s+faut|veille\s+à|assure[-\s]toi|"
    r"utilise|écris|rédige|produis|génère|analyse|liste|fournis|renvoie|retourne|"
    r"réponds|commence|termine|évite|n[e']\s*\w+\s+(?:pas|jamais)|ne\s+jamais|"
    r"toujours|obligatoire|impératif|interdit)\b", re.I)

IMPERATIVE_EN = re.compile(
    r"\b(?:you\s+(?:must|should|will|shall)|always|never|do\s+not|don't|ensure|"
    r"make\s+sure|write|produce|generate|return|respond|output|avoid|required|"
    r"mandatory|forbidden)\b", re.I)

NEGATIVE_RE = re.compile(
    r"\b(?:ne\s+(?:jamais|pas)\b|n[e']\s*\w+\s+(?:pas|jamais|plus|aucun)\b|"
    r"évite[rz]?\s+de\b|sans\s+jamais\b|interdit\b|il\s+ne\s+faut\s+pas\b|"
    r"do\s+not\b|don't\b|never\b|avoid\b|refrain\s+from\b|must\s+not\b|no\s+markdown\b)",
    re.I)

VAGUE_RE = re.compile(
    r"\b(?:clair(?:e|s|es)?|structuré(?:e|s|es)?|propre(?:s)?|correct(?:e|s|es)?|"
    r"approprié(?:e|s|es)?|pertinent(?:e|s|es)?|adapté(?:e|s|es)?|de\s+qualité|"
    r"bien\s+\w+|joli(?:e|s|es)?|professionnel(?:le|s|les)?|efficace(?:s)?|"
    r"good|clean|proper|appropriate|relevant|suitable|high[-\s]quality|nice|"
    r"well[-\s]\w+|professional|effective)\b", re.I)

FUZZY_QTY_RE = re.compile(
    r"\b(?:quelques|plusieurs|certain(?:e|s|es)?|assez|relativement|environ|"
    r"un\s+peu|beaucoup|nombreux|bref(?:s)?|court(?:e|s|es)?|long(?:ue|s|ues)?|"
    r"détaillé(?:e|s|es)?|concis(?:e|s|es)?|succinct(?:e|s|es)?|"
    r"a\s+few|several|some|fairly|relatively|roughly|about|approximately|"
    r"brief|short|long|detailed|concise)\b", re.I)

UNCERTAINTY_RE = re.compile(
    r"(?:\bje\s+ne\s+sais\s+pas\b|\bnon\s+trouvé\b|\bintrouvable\b|"
    r"\babsente?\s+des?\s+sources?\b|\bindéterminé\b|\binconnu\b|\bnull\b|\bN/A\b|"
    r"\bsi\s+(?:tu\s+)?(?:ne\s+sais|l['’]information\s+n['’]est)|"
    r"\ben\s+cas\s+de\s+doute\b|"
    r"\bsi\s+l['’]information\s+(?:est\s+)?(?:manque|absente|indisponible|introuvable)|"
    r"\bi\s+don['’]t\s+know\b|\bnot\s+found\b|\bunknown\b|\bunavailable\b|"
    r"\bif\s+(?:you\s+)?(?:are\s+)?unsure\b|\binsufficient\s+information\b|"
    r"\blaisse[rz]?\s+(?:le\s+)?champ\s+vide\b|\bne\s+devine\s+pas\b|\bdo\s+not\s+guess\b)",
    re.I)

PLACEHOLDER_RE = re.compile(r"(\{\{?\s*\w+\s*\}?\}|\$\{?\w+\}?|%\(?\w*\)?[sd]|<[A-Z_]{3,}>)")

QUALITY_INJ_RE = re.compile(
    r"\b(?:sois\s+(?:précis|exact|rigoureux|attentif)|assure[-\s]toi\s+que|"
    r"vérifie\s+(?:bien|tes|que)|fais\s+attention|be\s+(?:accurate|precise|careful)|"
    r"make\s+sure\s+(?:it'?s?\s+)?(?:correct|accurate)|double[-\s]check)\b", re.I)

PROCEDURE_RE = re.compile(
    r"\b(?:recalcule|recompte|cite|vérifie\s+en\s+|compare\s+avec|relis\s+|"
    r"affiche\s+(?:le|les)\s+(?:calcul|étape)|montre\s+ton\s+raisonnement|"
    r"recompute|recount|quote|show\s+your\s+work|cross[-\s]check)\b", re.I)

# antagonistic pairs for R-11
CONFLICT_PAIRS = [
    (r"\b(?:exhaustif|exhaustive|complet|complète|détaillé|tous?\s+les\s+détails|comprehensive|exhaustive|thorough)\b",
     r"\b(?:bref|brève|concis|concise|court|succinct|en\s+une\s+phrase|brief|concise|short|terse)\b",
     "exhaustiveness vs concision"),
    (r"\b(?:par\s+défaut,?\s+(?:applique|implémente|agis)|implement\s+changes|default\s+to\s+action|proceed\s+without\s+asking)\b",
     r"\b(?:ne\s+modifie\s+(?:rien|pas)|demande\s+(?:l'|la\s+)?(?:accord|autorisation|confirmation)|do\s+not\s+(?:act|modify|change)|ask\s+before)\b",
     "act by default vs ask for approval"),
    (r"\b(?:cite\s+(?:tes|les)\s+sources?|justifie\s+chaque|référence\s+obligatoire|cite\s+sources|always\s+cite)\b",
     r"\b(?:sans\s+justification|pas\s+d'explication|réponds?\s+uniquement\s+par|answer\s+only\s+with|no\s+explanation)\b",
     "mandatory citation vs bare answer"),
    (r"\b(?:markdown|listes?\s+à\s+puces|tableaux?|bullet\s+points?)\b",
     r"\b(?:(?:pas|aucun|sans)\s+(?:de\s+)?markdown|prose\s+(?:continue|uniquement)|no\s+markdown|plain\s+text\s+only)\b",
     "markdown requested vs forbidden"),
    (r"\b(?:sois\s+créatif|invente|imagine|propose\s+des\s+idées|be\s+creative)\b",
     r"\b(?:n[e']\s*invente\s+(?:pas|jamais)|strictement\s+factuel|uniquement\s+d'après|do\s+not\s+invent|strictly\s+factual)\b",
     "creativity vs strict factuality"),
]

PREFILL_RE = re.compile(
    r'"role"\s*:\s*"assistant".{0,200}$|prefill|préremplissage|assistant_prefill', re.I | re.S)


def sentences(text: str) -> List[str]:
    parts = re.split(r"(?<=[.!?;:])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def jaccard(a: str, b: str) -> float:
    sa, sb = set(normalize(a).split()), set(normalize(b).split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


# ----------------------------------------------------------------- metrics
@dataclass
class Metrics:
    chars: int = 0
    words: int = 0
    lines: int = 0
    tokens_est: int = 0
    tokens_lo: int = 0
    tokens_hi: int = 0
    kind: str = "mixed"
    segments: int = 0
    xml_blocks: int = 0
    code_blocks: int = 0
    headings: int = 0
    examples: int = 0
    imperatives: int = 0
    negatives: int = 0
    vague_terms: int = 0
    fuzzy_qty: int = 0
    placeholders: int = 0
    uncertainty_allowed: bool = False
    has_output_format: bool = False
    has_objective: bool = False
    has_provenance: bool = False


def compute_metrics(text: str, segs: Optional[List[Segment]] = None) -> Metrics:
    # The provenance block documents the artifact, it is not part of it:
    # every content measurement applies to the body. Only has_provenance reads the raw text.
    raw = text
    text = strip_provenance(text)
    segs = segs if segs is not None else segment(text)
    est, lo, hi, kind = estimate_tokens(text)
    m = Metrics(
        chars=len(text),
        words=len(re.findall(r"\S+", text)),
        lines=text.count("\n") + 1,
        tokens_est=est, tokens_lo=lo, tokens_hi=hi, kind=kind,
        segments=len(segs),
        xml_blocks=sum(1 for s in segs if s.kind == "xml"),
        code_blocks=sum(1 for s in segs if s.kind == "fence"),
        headings=sum(1 for s in segs if s.kind == "heading"),
    )
    m.examples = len(re.findall(r"<example[\s>]", text, re.I)) or len(
        re.findall(r"^\s*(?:Entrée|Input|Exemple|Example)\s*\d*\s*:", text, re.I | re.M))
    m.imperatives = len(IMPERATIVE_FR.findall(text)) + len(IMPERATIVE_EN.findall(text))
    m.negatives = len(NEGATIVE_RE.findall(text))
    m.vague_terms = len(VAGUE_RE.findall(text))
    m.fuzzy_qty = len(FUZZY_QTY_RE.findall(text))
    m.placeholders = len(PLACEHOLDER_RE.findall(text))
    m.uncertainty_allowed = bool(UNCERTAINTY_RE.search(text))
    m.has_output_format = bool(re.search(
        r"\b(?:format|schéma|schema|json|structure|balise|tag|réponds?\s+(?:en|par|au\s+format)|"
        r"respond\s+(?:in|with)|output\s+format)\b", text, re.I))
    head = text[:600]
    m.has_objective = bool(re.search(
        r"\b(?:objectif|but|ta\s+tâche|ton\s+rôle|tu\s+dois|your\s+task|your\s+goal|"
        r"you\s+are|goal\s*:|objective\s*:|task\s*:)\b", head, re.I))
    if not m.has_objective:
        # YAML frontmatter: the `description` field IS the objective statement of a
        # SKILL.md or a tool description. Failing to recognize it produces an R-01
        # false positive on every artifact of that type.
        fm = re.match(r"\A---\n(.*?)\n---", raw, re.S)
        if fm and re.search(r"^\s*description\s*:", fm.group(1), re.M):
            m.has_objective = True
    if not m.has_objective:
        # An objective can be stated without the word: first meaningful line phrased
        # as an action verb (French infinitive, or an imperative from the lexicons).
        first = next((l.strip() for l in head.splitlines() if l.strip()), "")
        first = re.sub(r"^#+\s*", "", first)
        if (re.match(r"^[A-ZÉÈÀÂÎÔ]?[a-zéèàêôïûç]{2,}(?:er|ir|re)\b", first)
                or IMPERATIVE_FR.match(first) or IMPERATIVE_EN.match(first)):
            m.has_objective = True
    m.has_provenance = ("prompt-forge" in raw.lower()) or any(
        mark in raw for mark in (PROVENANCE_MARK, PROVENANCE_MARK_FR))
    return m


def fmt_int(n: int) -> str:
    return f"{n:,}"


def dump_json(obj: Any) -> str:
    def default(o):
        if hasattr(o, "__dataclass_fields__"):
            return asdict(o)
        return str(o)
    return json.dumps(obj, ensure_ascii=False, indent=2, default=default)
