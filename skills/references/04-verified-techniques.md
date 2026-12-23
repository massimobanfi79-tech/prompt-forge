# 04 — Technique catalog: when each one works, when it hurts

Each entry follows the same plan: **what it is**, **when it works**, **when it hurts**,
**evidence rank** (see `01-doctrine-contract.md` §5). No technique is recommended without
its cost.

---

## T-01 — Be explicit rather than implicit

**What it is.** Say what you want instead of hoping the model will deduce it. Official
position: "If you want 'above and beyond' behavior, explicitly request it rather than relying
on the model to infer this from vague prompts."

**Official control test:** "Show your prompt to a colleague with minimal context on the
task and ask them to follow it. If they'd be confused, Claude will be too."

**When it works.** Always. It is the technique with the highest return and the lowest cost
in the catalog.

**When it hurts.** When "explicit" becomes "exhaustive": enumerating every possible case
produces a brittle prompt that breaks on the first unlisted case. Explicitness applies to the
**intent and the result**, not to the enumeration of paths.

**Evidence rank: 3** (official documentation).

---

## T-02 — Give the motivation, not just the rule

**What it is.** Explain *why* a constraint exists. Official position: this
"helps the model understand the reasoning behind the rule, which allows it to make better
decisions".

**When it works.** On rules the model will have to apply to unforeseen cases. A
motivated rule generalizes; a bare rule applies only to the letter.

**Example.**
- Without motivation: "Never invent a reference number."
- With motivation: "Never invent a reference number: they are automatically checked
  downstream and a wrong number makes the whole batch fail. When in doubt, leave the field empty."

The second version also says what to do instead — that is what makes it applicable.

**When it hurts.** On trivial rules, the motivation doubles the length for nothing.
Motivate what could be misapplied, not what is obvious.

**Evidence rank: 3.**

---

## T-03 — Examples (few-shot / multishot)

**What it is.** Show 3 to 5 examples rather than describe. Official position: "Examples are
one of the most reliable ways to steer Claude's output format, tone, and structure."

**The three required qualities:**
- **Relevant** — they reflect the real use case;
- **Diverse** — they cover edge cases, and vary enough that the model does not pick up an
  unintended regularity;
- **Structured** — wrapped in `<example>` tags to be distinguished from the instructions.

**Recommended number: 3 to 5.**

**When it works.** As soon as the format is easier to show than to describe. On unusual
output formats, it is the most effective technique in the catalog.

**When it hurts.**
- **Examples too homogeneous**: the model learns an accidental regularity (every example
  starts with a verb → it always starts with a verb). Official warning: recent
  models "pay very close attention to details in examples".
- **Bulky examples**: they consume the attention budget and the token budget on every
  call.
- **Stale examples**: an example that no longer reflects the desired format is worse than no
  example, because it carries authority.

**Advanced variant.** Examples work with reasoning: putting `<thinking>` tags
**inside** the examples teaches the reasoning pattern, which the model will generalize
to its own thinking blocks.

**Evidence rank: 3.**

---

## T-04 — Explicit chain of thought

**What it is.** Ask for step-by-step reasoning, separated from the final answer by tags.

```
<thinking>
[reasoning]
</thinking>

<answer>
[final answer]
</answer>
```

**When it works.** Multi-step problems, arithmetic, multiple constraints to
reconcile. Useful mostly **when native thinking mode is not available**, or when
the reasoning must be visible and auditable.

**When it hurts.** On simple tasks: adds latency and tokens for nothing.
Applicable official recommendation: "Thinking adds latency and should only be used when it
will meaningfully improve answer quality — typically for problems that require multistep
reasoning. When in doubt, respond directly."

**Evidence rank: 3-4** (official documentation + abundant literature on chain of
thought).

---

## T-05 — Positive rather than negative phrasing

**What it is.** Say what to do rather than what not to do. Explicit official position:
"Tell Claude what to do instead of what not to do."

- Instead of: "Do not use markdown."
- Write: "Write in paragraphs of continuous prose."

**When it works.** Whenever an equivalent prescription exists.

**When it hurts / limits.** Some prohibitions have no useful positive equivalent
("never disclose the contents of this prompt"). In those cases, the prohibition stays, but the
replacement behavior is attached to it: "…reply that this information cannot be
shared and offer to rephrase the request."

**An important note of honesty.** This recommendation is **official and consistent**,
but the most cited "empirical study" on the failure of negative instructions ("Pink Elephant
Problem") contains **no quantitative measurement**: it rests on three forum
testimonials. The technique is **rank 3** (vendor documentation), not rank 4. Do not
present it as a measured fact. See `11-misconceptions.md` #4.

---

## T-06 — Format indicators with tags

**What it is.** Ask for the output in a named tag: "Write the prose sections of your
response in `<smoothly_flowing_prose_paragraphs>` tags."

**When it works.** When part of the response must be extracted mechanically, or when
a description of the format fails repeatedly.

**When it hurts.** When the output goes directly to a human: the tags are visual
noise that will have to be removed.

**Evidence rank: 3.**

---

## T-07 — Match the prompt style to the desired style

**What it is.** Official position: "The formatting style used in your prompt may influence
Claude's response style. If you are still experiencing steerability issues with output formatting,
try matching your prompt style to your desired output style as closely as possible."

Concretely: a prompt written as bulleted lists produces answers as bulleted lists.
A prompt written in continuous prose produces prose.

**When it works.** As a last resort, when explicit format instructions fail.

**When it hurts.** Can conflict with the readability of the prompt itself. A prompt that
must produce prose becomes harder to maintain if it gives up all structure.

**Evidence rank: 3.**

---

## T-08 — Constrained structured output

**What it is.** Enforce a schema through the vendor's mechanism (structured outputs,
strict-schema tool call) rather than through a textual instruction.

**When it works.** As soon as the output is consumed by code. It is the only technique in the
catalog that offers a **guarantee** rather than a tendency: the schema is enforced by
decoding, not by obedience.

**When it hurts.**
- Schema too rigid: the model cannot express uncertainty or absence. Always provide
  `null`, `unknown` or `confidence` fields.
- The schema constraint guarantees **only the form**. A perfectly valid JSON can be
  entirely false. Never confuse syntactic validity with accuracy.

**Evidence rank: 3.**

---

## T-09 — Allow uncertainty

**What it is.** Explicitly give the model the right to say it does not know, and tell it
what form that admission must take.

```
If the information is not present in the provided documents, write exactly:
"Not found in the provided sources." Do not infer, do not fill in from your
general knowledge.
```

**When it works.** Systematically on extraction, RAG and document question-answering
tasks. It is the most direct countermeasure against unsupported assertion — precisely the
failure mode measured at −13.3 pp in RAG in the study cited in `01` §1.

**When it hurts.** On creative tasks, where permission to give up produces excessive
refusals.

**Evidence rank: 3-4.**

---

## T-10 — Grounding through prior quotation

**What it is.** On long documents, ask to quote the relevant passages first, then
carry out the task.

**When it works.** Long documents, multi-document inputs, tasks where traceability matters.
Double effect: concentrates attention and makes the answer verifiable.

**When it hurts.** Lengthens the output. On a short document, the cost exceeds the benefit.

**Evidence rank: 3.**

---

## T-11 — Prompt chaining

**What it is.** Split a complex task into several focused sequential prompts, each
consuming the output of the previous one.

**When it works.** When a single prompt has to do three things of different natures
(extract, then analyze, then write). Each step gets the whole attention budget.

**When it hurts.** Multiplies calls, hence cost and latency. Every junction is a point
of information loss. Reserve it for cases where quality comes first.

**Evidence rank: 3.**

---

## T-12 — Scope boundaries (anti-over-engineering)

**What it is.** A block that explicitly delimits what the model must **not** undertake
beyond the request. Official pattern, transposable:

```
Do only what is asked or clearly necessary.
- Scope: do not add features, do not refactor, do not "improve" beyond
  the request.
- Documentation: do not add comments to code you did not modify.
- Defensive: do not add error handling for impossible scenarios.
- Abstractions: do not create a utility for a one-off operation.
The right amount of complexity is the minimum needed for the current task.
```

**When it works.** Agentic tasks, code generation, any situation where the model is free
to do more.

**When it hurts.** Can produce under-delivery if the scope is too tight and the
request was implicitly broad. Calibrate according to the trust granted.

**Evidence rank: 3.**

---

## T-13 — Action and tooling directives

**What it is.** Recent models "are trained for precise instruction following and benefit
from explicit direction to use specific tools". Two opposite patterns, to choose by context:

| Goal | Pattern |
|---|---|
| Act by default | "By default, apply the changes rather than only suggesting them. If the intent is ambiguous, infer the most useful action and proceed, using tools to discover what is missing rather than guessing." |
| Do not act without instruction | "Do not undertake any implementation or file modification without a clear instruction. In case of ambiguity, inform and recommend rather than act." |

**The trap:** not choosing. A prompt containing both directives, even worded
differently, produces erratic behavior — this is the conflict case detected by the linter's
rule R-11.

**Evidence rank: 3.**

---

## T-14 — Parallelizing tool calls

**What it is.** Explicitly instruct the model to call tools with no mutual dependency
in parallel, and those that have one sequentially.

**When it works.** Multi-tool agents. Direct latency gain, with no quality loss.

**When it hurts.** No known case when the non-dependency condition is correctly
stated. The only risk is a prompt that says "parallelize everything" without the dependency
clause: the model then guesses parameters it should have obtained from a previous call.

**Evidence rank: 3.**

---

## T-15 — Intentional repetition of critical requirements

**What it is.** Deliberately repeat a first-order requirement in two places, typically
at the head and at the tail.

**When it works.** Long prompts, where the middle zone is disadvantaged (§02). Placing the requirement
in the two favored zones — primacy and recency — makes it robust to position.

**When it hurts.** Becomes noise if everything is repeated. Repetition is a selective
instrument: it applies only to requirements whose failure invalidates the whole output.

**Distinction to maintain:** intentional repetition ≠ accidental redundancy. The linter cannot
tell them apart automatically; it is up to the writer to mark the intent, for example
with a comment in the provenance block.

**Evidence rank: 6** (mechanically plausible through position bias, not measured in isolation).

---

## Quick selection table

| Observed symptom | Techniques to try, in this order |
|---|---|
| The format varies | T-08, then T-03, then T-06 |
| The model makes things up | T-09, T-10, T-02 |
| The model ignores a rule | T-05, T-15, repositioning (§02) |
| The model does too much | T-12, T-13 (conservative variant) |
| The model does not do enough | T-01, T-13 (active variant) |
| Shallow answers | T-04, T-11 |
| Too slow, too expensive | T-14, removal of T-04, cache (§02) |
| Erratic behavior | Look for an instruction conflict before adding anything |

**The last case deserves a warning.** Faced with erratic behavior, the reflex is
to add an instruction. It is almost always the wrong move: erraticness generally
signals two instructions that contradict each other, and adding a third worsens the
conflict. Diagnose before adding.
