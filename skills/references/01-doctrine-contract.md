# 01 — Doctrine: the output contract and the obligation to measure

## 1. The fact the whole skill is founded on

A team took three tasks (structured extraction, RAG, instruction following), a working
baseline prompt for each, and applied to them a generic "improvement template" — the kind
of rewrite any prompt optimization tool produces. Result measured on
Llama 3 8B and Qwen 2.5 7B, suites of 15 to 20 cases:

| Task | Baseline prompt | "Improved" prompt | Gap |
|---|---|---|---|
| Extraction | 100% | 90% | **−10 pp** |
| RAG | 93.3% | 80% | **−13.3 pp** |
| Instruction following | 53.3% | 66.7% | **+13.4 pp** |

An ablation study showed that the system wrapper alone had no effect: the degradation
came from **generic rules conflicting with the task's own constraints**.
In extraction, a markdown template corrupted the JSON output. In RAG, generic pressure to
"be helpful" produced claims not supported by the retrieved sources.

Source: *When "Better" Prompts Hurt: Evaluation-Driven Iteration for LLM Applications*,
arXiv 2601.22025.

**What this imposes.** Improving a prompt is not an addition of value, it is a
**trade-off**. You exchange performance on one axis for performance on another.
Without a contract stating which axis matters, and without cases measuring the exchange, you literally
do not know whether you improved or degraded. That is why golden rule #2 forbids announcing an
unmeasured improvement: it is not rhetorical caution, it is the direct conclusion
of the measurement above.

## 2. The output contract

Seven lines. Written **before** any rewrite. They turn "make it better" into a
question that can be answered yes or no.

```
1. Task              action verb + observable result
2. Recipient         target model + version, or "agnostic", owned as a choice
3. Format            exact structure: schema, sections, length
4. Invariants        true on every run, without exception
5. Refusal cases     what the artifact must refuse to produce
6. Success criterion verifiable by a third party, without aesthetic judgment
7. Budget            input/output tokens, latency, cost
```

### Point 6 is the only one that decides

| Phrasing | Verifiable? |
|---|---|
| "A better answer" | no |
| "Clearer, more professional" | no |
| "Well structured" | no |
| "Valid JSON conforming to the attached schema, `confidence` filled in, no text outside the JSON" | **yes** |
| "Cites at least one source per factual claim, with the document identifier" | **yes** |
| "Refuses and explains if the question falls outside the scope defined in §2" | **yes** |

A success criterion that cannot be handed to an automated checker or to a reviewer
without context is not one.

### When the user provides no contract

Two paths, never a third:

1. **Interactive mode** — propose an inferred contract and get it validated in one question.
2. **Non-interactive mode** — infer it, **then display the contract at the top of the report, marked
   as an assumption**. The user corrects it if needed, but sees on what basis the
   work was done.

What is forbidden: silently rewriting according to an implicit contract. That is exactly
the mechanism that produced the −10 pp measured in §1.

## 3. The four questions a prompt alone never answers

A prompt delivered bare is an orphan artifact. Six months later, nobody — not even its author —
can answer:

1. **For what exact task was it designed?** The prompt describes what it asks, never
   why it asks it that way.
2. **What was tried that did not work?** Every mature prompt contains odd phrasings
   that are scars from bugs. Without memory, someone will "clean them up".
3. **Against which failures is it protected?** And above all: which remain open.
4. **How do we know it still works?** After a model change, the question becomes
   urgent and unanswerable.

The **provenance block** (§10) exists to answer these four questions. It is the prompt-side
counterpart of the traceability principle: information is captured at the moment it exists,
because it cannot be reconstructed afterwards.

## 4. The author's bias — why reading is not enough

After rewriting, a text systematically looks better to whoever rewrote it. The
phenomenon is commonplace in humans; it is **identical in a model**, which rates more
favorably a text close to its own output distribution.

Operational consequences, applied in this skill:

- A model judging its own rewrite is not a measurement. `prompt-referee` receives the
  variants **anonymized and in random order**.
- "It reads better" never appears as justification for a change. The justification
  is a named rule + the contract point served.
- The final report presents the scores **before and after**, not only after.

## 5. Hierarchy of evidence — what entitles you to claim what

| Rank | Nature of the evidence | What you are entitled to claim |
|---|---|---|
| 1 | Golden set executed, before/after, same conditions | "Improvement of X points on these N cases" |
| 2 | A few cases run by hand | "Conforms to the contract on the tested cases; not generalizable" |
| 3 | Official documentation from the model provider | "The documentation recommends X" |
| 4 | Peer-reviewed scientific publication | "Measured at X under <conditions>" |
| 5 | Blog post, forum, field report | "Reported, not verified" |
| 6 | Reasoning from the architecture | "Mechanically plausible, not measured" |
| 7 | Intuition, habit, "that's how it's done" | **Nothing.** Do not write it |

Going down a rank changes what you are entitled to write, not just the confidence you
place in it. A rank 5 recommendation presented as fact is a fault, however
popular it is — see `11-misconceptions.md` for concrete cases where this happened on a massive scale.

## 6. What counts as an improvement

A change is an improvement if and only if one of these propositions is true:

- it moves measurably closer to a point of the contract, without measurably degrading another;
- it reduces cost (tokens, latency) **at constant measured performance**;
- it removes a failure mode demonstrated by a test case that was failing;
- it makes the artifact auditable or maintainable without changing its measured behavior.

Everything else is a change, not an improvement. The final report distinguishes them.
