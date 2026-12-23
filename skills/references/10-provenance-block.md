# 10 — The provenance block: full specification

This is the signature output of this skill. Every optimized artifact is delivered **with** this block.
It answers the four questions a prompt alone never answers (`01` §3) and turns
an orphaned text into a maintainable artifact.

---

## 1. Why it exists

Six months after a prompt is written, the following facts are lost:

| Lost information | Concrete consequence |
|---|---|
| The output contract | It is no longer possible to assess whether a change is an improvement |
| The calibration model and version | Nobody knows whether the prompt was revalidated since the model change |
| The trade-offs accepted | Someone "fixes" an odd phrasing that was fixing a bug |
| The failure modes not addressed | What is not protected is believed to be protected |
| The test results | Nobody knows whether it ever worked, or on what |
| The lint findings deliberately ignored | They get "fixed", and the regression is reintroduced |

The "ignored findings" line is the one that is systematically forgotten, and the one that costs
the most: an analysis tool will flag again what was deliberately left in place, and without
a record of the decision, someone will obey the tool.

---

## 2. Where to put it

| Location | When | Token cost |
|---|---|---|
| **Comment at the top of the file** | default for a prompt in a file | zero at execution |
| **YAML frontmatter** | `.md` file, `SKILL.md`, versioned artifact | zero at execution |
| **Companion file** `<name>.provenance.json` | prompt embedded in code | zero |
| **In the active prompt** | **exception** — only if the model must know its own constraints | real, to be budgeted |

**Default rule: outside the active prompt.** The block is addressed to humans and tooling, not
to the recipient model. Including it there consumes attention budget for information that does not
serve the task — which contradicts the law of subtraction (§02).

**The exception deserves to be named**: in an agentic system where the model must self-assess
or explain its limits to the user, knowing its own contract has real value.
It is a deliberate choice, to be justified in the block itself.

---

## 3. Canonical structure

Twelve fields. The first eight are mandatory.

```yaml
# ── PROMPT FORGE · PROVENANCE BLOCK ───────────────────────────────
schema: prompt-forge/provenance/1
artifact:
  name: invoice-extraction
  type: system_prompt          # system_prompt | user_prompt | skill | tool_desc | file | dataset
  version: 3
  date: 2026-08-30
  hash: sha256:1f3a…            # fingerprint of the delivered content, block excluded

target:
  model: claude-opus-5
  calibrated_on: 2026-08-30
  portable: no                  # yes | no | partial — see §09
  revalidate_if: model change, or more than 6 months

contract:
  task: "Extract 7 fields from a PDF invoice into JSON conforming to the attached schema"
  format: "Strict JSON, schema invoice-v2.json, no text outside JSON"
  invariants:
    - "total_incl_tax >= total_excl_tax"
    - "currency as a 3-letter ISO-4217 code"
    - "missing field => null, never a made-up value"
  refusals:
    - "unreadable document => {\"error\": \"unreadable\"}"
    - "document that is not an invoice => {\"error\": \"out_of_scope\"}"
  success: "7/7 fields correct on the golden set, 0 made-up values"
  budget: { max_input: 8000, max_output: 800 }

changes:
  - rule: T-09
    what: "Explicit permission to return null on a missing field"
    gain: "Eliminates made-up amounts — 4 golden set cases fixed"
    risk: "May return null on a field that is present but badly formatted"
    source: "references/04 T-09"
  - rule: R-03
    what: "\"Do not use markdown\" → \"Reply only with the JSON object\""
    gain: "Prescription instead of prohibition"
    risk: "none identified"
    source: "references/05 R-03"
  - rule: "§02 position"
    what: "Document moved to the top, instructions to the end"
    gain: "Follows the official recommendation on long inputs"
    risk: "Prompt less natural to read for a human"
    source: "references/02 §2"

hardening:
  addressed:
    - "Direct and indirect injection: document tagged + non-authority declared"
    - "Leakage: no secret in the prompt"
  not_addressed:
    - "Adaptive adversary"
    - "PDF containing text in zero-width characters"
  residual_surface: "The OCR content is provided by an unauthenticated third-party service"

verification:
  golden_set: golden/invoices-v2.json
  cases: 42
  strata: { nominal: 21, edge: 11, out_of_scope: 6, adversarial: 4 }
  results:
    before: { global: 0.83, nominal: 0.95, edge: 0.64, out_of_scope: 0.83, adversarial: 1.0 }
    after: { global: 0.93, nominal: 0.95, edge: 0.91, out_of_scope: 1.0, adversarial: 1.0 }
  threshold_applied: "no stratum loses a point; global +5 pts minimum"
  verdict: ACCEPTED
  not_covered:
    - "Handwritten invoices"
    - "Currencies outside the euro and dollar areas"
    - "Drift over time — revalidate every 6 months"

lint:
  score_before: 61
  score_after: 88
  deliberately_ignored:
    - rule: R-15
      reason: "6 examples instead of 5: the 6th covers the credit note case, not
               represented elsewhere. Removing it drops the edge stratum by 9 pts."

budget:
  estimated_tokens: 2140
  counted_tokens: 2098        # via count_tokens, target model
  cache_boundary: "end of the examples block (last stable block)"
  estimated_cost_per_call: "0.0105 USD input, of which 0.0021 in cache reads"

history:
  - { v: 1, date: 2026-06-02, note: "initial version" }
  - { v: 2, date: 2026-07-15, note: "added out-of-scope refusal" }
  - { v: 3, date: 2026-08-30, note: "Prompt Forge optimization, +10 pts global" }

generated_by: prompt-forge v1 · mode A · 2026-08-30
# ──────────────────────────────────────────────────────────────────
```

---

## 4. The four fields that carry the value

If only four could be kept:

| Field | What it prevents |
|---|---|
| `contract.success` | Modifying the prompt without knowing what is being optimized |
| `changes[].risk` | Believing something was gained with nothing lost |
| `hardening.not_addressed` | Believing something is protected when it is not |
| `lint.deliberately_ignored` | "Fixing" a deliberate choice and reintroducing a bug |

These four fields have a common property: **they record absences and costs**.
That is exactly what no spontaneous documentation ever records, because documenting what
is missing takes an effort that nothing rewards in the moment.

---

## 5. The three formats

| Format | Use | Command |
|---|---|---|
| `md` | Readable comment at the top of a prompt file | `--format md` |
| `yaml` | Frontmatter of a `.md`, of a `SKILL.md` | `--format yaml` |
| `json` | Companion file, for tooling | `--format json` |

```bash
python3 scripts/pf-header.py --contract contract.json --changes changes.json \
        --format yaml --artifact prompt.md --out prompt.provenance.yaml
```

The script computes the hash of the delivered content, timestamps, fills in what it can deduce, and
**leaves as `TODO:` the fields it cannot make up** — notably `verification` and
`hardening.not_addressed`. A visible `TODO:` is infinitely better than a missing field or,
worse, one filled in by assumption.

---

## 6. The short version

For a throwaway prompt, six lines are enough. Below that, it is no longer provenance.

```markdown
<!-- prompt-forge · v1 · 2026-08-30 · target: claude-opus-5
     contract : extract 7 invoice fields as strict JSON
     success  : 7/7 fields, 0 made-up values
     tested   : 12 cases, 11/12 — known failure: handwritten invoices
     risk     : may return null on a present but badly formatted field
     not addressed: adaptive adversary, exotic currencies -->
```

The last two lines are the ones one is tempted to delete. They are the only ones that
provide information that cannot be recovered by reading the prompt.

---

## 7. Integrity: the hash

The `artifact.hash` field is the SHA-256 of the delivered content, **provenance block excluded**. It
answers a question that comes up often and otherwise has no answer:
*"is this prompt still the one that was tested, or has someone modified it since?"*

```bash
python3 scripts/pf-header.py --verify prompt.md
# → hash matches  : the prompt is the one its block describes
# → hash mismatch : the prompt has changed since its last validation
```

A mismatched hash is not an error: it is a signal that the block's `verification` section
no longer describes the current artifact, and that one must either revalidate or regenerate the block.

---

## 8. Delivery rule

**No artifact leaves this skill without a provenance block.** If the user does not want
the block in their file, it is delivered as a companion file. If they do not want it at all,
the short version of §6 is the minimum, and the refusal is noted in the final report — because
the next person to touch this prompt will be working blind, and someone needs to have
written that down somewhere.
