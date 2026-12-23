# 05 — The 22 anti-patterns: signature, effect, rewrite

Each rule carries an `R-nn` identifier used by `scripts/pf-lint.py`. The
**Detection** field indicates whether the rule can be automated (the linter flags it) or requires
human judgment.

**Methodological warning.** A linter finding is a **candidate**, not a verdict.
Several of these rules have legitimate exceptions, documented below. Mechanically fixing
every finding is exactly the behavior that produced the −10 pp
regressions measured in `01` §1.

---

## Category A — Ambiguity and under-specification

### R-01 — Objective missing or buried
**Signature.** No sentence in the prompt says, in one line, what result is expected.
**Effect.** The model infers the objective from the rest; two runs may infer
differently.
**Rewrite.** One sentence at the head: action verb + object + observable result.
**Detection.** Semi-automatic (no action verb at the head of the prompt).

### R-02 — Output format vaguely described
**Signature.** "Answer in a structured way", "write a clear summary", "give a report".
**Effect.** Format variability between runs; impossible to consume with code.
**Rewrite.** Exact structure, or schema, or tagged example. See T-08 then T-03.
**Detection.** Automatic (vagueness lexicon: *clear, structured, clean, correct, appropriate, relevant, suitable, high-quality*).

### R-03 — Constraint phrased negatively
**Signature.** "Do not use", "avoid", "never do", with no replacement behavior.
**Effect.** The model knows what is forbidden but not the behavior expected instead.
**Rewrite.** Positive prescription. If the prohibition must stay, attach the replacement
behavior to it.
**Legitimate exception.** Security prohibitions with no positive equivalent — but then specify
what to do when the situation arises.
**Detection.** Automatic.

### R-04 — Unquantified quantifier
**Signature.** "A few examples", "fairly detailed", "relatively short", "about".
**Effect.** The model chooses; output varies by a factor of 3 to 10 between runs.
**Rewrite.** Put numbers on it. "3 to 5 examples", "200 to 300 words", "at most 10 lines".
**Detection.** Automatic.

### R-05 — Undefined domain vocabulary
**Signature.** Business terms used without definition, or polysemous terms
("ticket", "account", "instance", "client", "article").
**Effect.** Plausible but wrong interpretation, hard to diagnose because the output
looks correct.
**Rewrite.** Definitions block (§03, block 5).
**Detection.** Human.

---

## Category B — Structure and position

### R-06 — Buried critical instruction
**Signature.** An essential instruction located in the middle of a long prompt (> 1,000 tokens),
far from the primacy and recency zones.
**Effect.** Position bias — the instruction is followed significantly less well (§02).
**Rewrite.** Move it to the tail, or apply T-15 (intentional head + tail repetition).
**Detection.** Automatic (relative position of imperative markers in a long prompt).

### R-07 — Long data at the end of the prompt
**Signature.** A large document or corpus placed after the instructions.
**Effect.** Contradicts the official recommendation; up to 30% quality lost on
multi-document inputs (§02).
**Rewrite.** Documents at the head, instructions and question at the tail.
**Detection.** Automatic (block of more than 500 tokens located in the last third).

### R-08 — Undelimited injected content
**Signature.** Document, user input or tool output inserted with no tag or sentinel.
**Effect.** The model does not distinguish data from instructions — the main injection
vector (§08).
**Rewrite.** Tags + explicit declaration that the content has no authority.
**Detection.** Automatic (substitution markers `{…}`, `$VAR`, `%s` outside a tagged block).

### R-09 — Dual-function block
**Signature.** A single paragraph contains both context and an instruction, or an
example and a directive.
**Effect.** The example can be read as an instruction, and vice versa.
**Rewrite.** One block, one function (§03).
**Detection.** Human.

### R-10 — Cache boundary on variable content
**Signature.** `cache_control` set on a block containing a timestamp, a session
identifier, or the user message.
**Effect.** No cache hits, and a permanent 25% extra cost (§02). Strictly worse than
no cache at all.
**Rewrite.** Move the boundary to the last block that is truly identical across requests.
**Detection.** Automatic when the prompt is provided in structured form.

---

## Category C — Conflicts and inconsistencies

### R-11 — Contradictory instructions
**Signature.** Two incompatible directives: "be exhaustive" and "be brief"; "act by
default" and "change nothing without approval"; "always cite" and "answer in one sentence".
**Effect.** Erratic, non-reproducible behavior. The model picks one, arbitrarily.
**Rewrite.** Resolve, or rank explicitly: "In case of conflict between concision and
exhaustiveness, exhaustiveness wins."
**Detection.** Automatic on a dictionary of antagonistic pairs; human beyond that.

### R-12 — Rule without priority within a set of rules
**Signature.** A list of rules with no indication of which prevails in case of conflict.
**Effect.** Every edge case becomes unpredictable.
**Rewrite.** Add an arbitration line at the end of the list.
**Detection.** Semi-automatic (list of more than 5 imperative rules with no priority marker).

### R-13 — Over-constrained persona
**Signature.** A role defined with a wealth of biographical details unrelated to the task.
**Effect.** 2026 official position: overly constraining personas "can limit
helpfulness". The model plays the role at the expense of the task.
**Rewrite.** One functional role sentence. "You are a technical reviewer specialized in
application security" is enough.
**Detection.** Semi-automatic (role block of more than ~60 words).

---

## Category D — Economy and budget

### R-14 — Unintentional redundancy
**Signature.** The same rule expressed twice in different terms, with no marked intent.
**Effect.** Consumes the attention budget; can create a conflict if the two phrasings
diverge slightly.
**Rewrite.** Merge, or mark the repetition as intentional (T-15).
**Detection.** Semi-automatic (similarity between imperative sentences).

### R-15 — Excess examples
**Signature.** More than 5 examples, or examples very similar to each other.
**Effect.** Pure waste in per-call cost; risk of picking up an accidental regularity.
**Rewrite.** Reduce to 3-5 diverse examples. Diversity beats number.
**Detection.** Automatic (count of `<example>` blocks or of `Input:/Output:` patterns).

### R-16 — Rule never triggered
**Signature.** A rule handling a case that has never occurred and will not occur.
**Effect.** Permanent cost for zero benefit.
**Rewrite.** Delete it, and note the deletion in the provenance block so it can be
restored if the case arises.
**Detection.** Human, or through analysis of production logs.

### R-17 — Over-long system prompt
**Signature.** System prompt beyond 4,000 tokens.
**Effect.** Strong signal of over-engineering. Official reminder: "Longer, more complex prompts are
NOT always better."
**Rewrite.** Block-by-block audit: what do we lose by deleting this one?
**Detection.** Automatic.

---

## Category E — Reliability and truth

### R-18 — No escape hatch allowed
**Signature.** The prompt demands an answer without ever allowing "I don't know" or "not in
the sources".
**Effect.** Forces invention. This is the direct cause of the RAG failure mode measured at −13.3 pp (§01).
**Rewrite.** T-09 — allow uncertainty, and fix its exact form.
**Detection.** Automatic (absence of any uncertainty lexicon in an extraction
or question-answering prompt).

### R-19 — Unverifiable requirement
**Signature.** "Be precise", "make sure it is correct", "check your calculations" — with no
verification procedure.
**Effect.** An injunction with no mechanism. The model claims to have checked.
**Rewrite.** Describe the act of verification: "Recompute each total and show the intermediate
calculation", "Cite the document identifier for each factual claim".
**Detection.** Automatic (quality-injunction lexicon with no adjacent procedure).

### R-20 — Confusing format validity with accuracy
**Signature.** The prompt is satisfied with a respected schema as the success criterion.
**Effect.** A perfectly valid JSON can be entirely false (T-08).
**Rewrite.** Add to the contract a substance criterion distinct from the form criterion.
**Detection.** Human.

---

## Category F — Portability and obsolescence

### R-21 — Dependence on a removed capability
**Signature.** Use of assistant response prefilling (*prefill*), obsolete thinking
parameters, or any mechanism specific to an earlier generation.
**Effect.** 400 error on recent models — prefilling the last assistant turn
is no longer accepted from Claude 4.6 onward.
**Rewrite.** Migrate to explicit format instructions, output tags, or a direct
instruction to omit the preamble (§09).
**Detection.** Automatic when the call structure is provided.

### R-22 — Undated prompt with no target model
**Signature.** No indication of the model the prompt was calibrated for, nor of the date.
**Effect.** Impossible to know whether the encoded trade-offs are still valid. Tokenization
alone has varied by about 30% between generations (§02).
**Rewrite.** Provenance block (§10). This is precisely the defect it fixes.
**Detection.** Automatic (absence of a provenance block).

---

## Using the linter correctly

```
python3 scripts/pf-lint.py prompt.md            # human-readable
python3 scripts/pf-lint.py prompt.md --json     # machine-readable
python3 scripts/pf-lint.py prompt.md --only R-03,R-04,R-18
python3 scripts/pf-lint.py prompt.md --ignore R-13
```

**Three mandatory disciplines:**

1. **Never fix in bulk.** Handle findings one by one, judging each case.
2. **Document the exceptions.** A finding deliberately left in place is noted in the provenance
   block with its reason. Otherwise, someone will "fix" it later.
3. **Re-measure after fixing.** The lint score is not the contract. A prompt with zero
   findings that fails the contract is a failure; a prompt with five accepted findings that
   satisfies the contract is a success.
