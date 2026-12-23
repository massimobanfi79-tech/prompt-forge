# 03 — Anatomy of a prompt: the twelve blocks and their order

## 1. The principle: one block, one function, one place

A failing prompt is almost always a prompt where two functions mix: data
in the middle of instructions, an example that looks like a directive, a format constraint
drowned in the context. Separating into named blocks is not aesthetics — it removes
an entire class of ambiguities.

## 2. The twelve canonical blocks

| # | Block | Function | Placement | Stability | Mandatory? |
|---|---|---|---|---|---|
| 1 | **Framing** | Who speaks, in what role, for whom | Top, short | stable | recommended |
| 2 | **Objective** | The intended result, in one sentence | Top | stable | **yes** |
| 3 | **Motivation** | Why these constraints exist | Top | stable | recommended |
| 4 | **Data** | Documents, corpus, bulky inputs | Top, after 1-3 | variable | task-dependent |
| 5 | **Definitions** | Unambiguous domain vocabulary | Body | stable | if jargon |
| 6 | **Examples** | Demonstration of the format and reasoning | Body | stable | if complex format |
| 7 | **Procedure** | The steps, if order matters | Body | stable | if sequential |
| 8 | **Scope** | What is in bounds, what is not | Body | stable | recommended |
| 9 | **Refusal** | What to refuse, and how | Body | stable | if high stakes |
| 10 | **Format** | Exact structure of the output | **Tail** | stable | **yes** |
| 11 | **Instructions** | What to do, now | **Tail** | stable | **yes** |
| 12 | **Task** | The question or input at hand | **Last** | variable | **yes** |

Only three blocks are strictly mandatory: **Objective**, **Format**, **Task**.
A prompt missing one is structurally incomplete, whatever its length.

## 3. The required order, and its justification

```
1 Framing  →  2 Objective  →  3 Motivation  →  4 Data  →  5 Definitions
        →  6 Examples  →  7 Procedure  →  8 Scope  →  9 Refusal
        →  10 Format  →  11 Instructions  →  12 Task
```

| Ordering decision | Justification |
|---|---|
| Data in position 4, not at the tail | Official recommendation: long documents at the top, measured gain of up to 30% (§02) |
| Format and Instructions at 10-11 | Recency zone: proximity between instruction and generation |
| Task last | It is the only truly variable block; everything before it stays cacheable |
| Motivation before the constraints | "Explaining why allows the model to make better decisions" — official position |
| Examples after Data | Examples must be able to reference the vocabulary of the data |

**The cache boundary naturally falls between 11 and 12.** This is no coincidence:
the optimal order for attention is also the optimal order for caching, because both
follow the same stability gradient.

## 4. Markup: XML or headings?

This is the point on which Anthropic's own documentation has evolved, and it should be said
rather than settled arbitrarily.

| Source | Position |
|---|---|
| Platform documentation | "XML tags help Claude parse complex prompts unambiguously… Wrapping each type of content in its own tag reduces misinterpretation" |
| "Best practices for 2026" guide | "Heavy XML tag usage: now unnecessary for most cases; clear headings and whitespace suffice" |

**This is not a contradiction, it is a matter of threshold.** The two positions are
reconciled by the following rule, which is the one applied by this skill:

| Situation | Recommended markup |
|---|---|
| Short prompt, a single content source | Headings and line breaks suffice |
| **Injected** content coming from elsewhere (document, user input, tool output) | **Tags mandatory** — it is a matter of security, not readability (§08) |
| Multiple documents to distinguish | Tags with nested metadata |
| Output format to constrain precisely | Output tags |
| Examples to distinguish from directives | `<example>` tags |

**Decision rule:** tag what must be **distinguished without any possible ambiguity**, not
what should look nice. A tag that prevents no confusion is noise that consumes
attention budget.

### Recommended multi-document structure

```xml
<documents>
  <document index="1">
    <source>q3-report.pdf, pp. 12-18</source>
    <document_content>
    …
    </document_content>
  </document>
</documents>
```

Source metadata is not decorative: it makes it possible to require verifiable
citations, which is the most effective lever against unsupported claims.

## 5. System or user: the dividing line

| Goes in the **system** prompt | Goes in the **user message** |
|---|---|
| Role, framing, durable policy | The task at hand |
| Rules valid for all requests | The data for this request |
| Domain definitions | The specific question |
| Scope and refusal cases | The context specific to this case |
| Default output format | An exceptional format for this time |

**Single criterion:** if the content is identical on the next request, it is system.
If it changes, it is user. This line is also the cache line — once again, the
two optimizations converge.

**Common mistake:** piling everything into a single user message "to keep it simple".
You lose prefix stability, hence the cache, hence money on every call.

## 6. Length: useful thresholds

No threshold is a rule. They are review signals.

| System prompt length | Signal |
|---|---|
| < 200 tokens | Probably under-specified — check that Format and Scope exist |
| 200 – 1,500 tokens | Usual zone of a well-framed prompt |
| 1,500 – 4,000 tokens | Acceptable if examples and definitions justify it — check that no block is redundant |
| > 4,000 tokens | Strong over-engineering signal. Look for: rules never triggered, redundant examples, repetitions |

Official reminder: "Longer, more complex prompts are NOT always better."

The legitimate counter-argument: **intentional** repetition of a critical requirement in two
places is an established technique, not redundancy. The distinction rests on intent:
repeating the success criterion at the top and at the tail is deliberate; repeating the same style
rule three times because you forgot you had already written it is not.

## 7. Structural review checklist

```
□ The 3 mandatory blocks are present (Objective, Format, Task)
□ Each block has a single function — no block does two
□ The order follows the stability gradient (stable → variable)
□ Long data is at the top, instructions at the tail
□ All injected content of external origin is tagged
□ The system / user line follows the stability criterion
□ No rule is repeated without explicit intent
□ No block can be removed without measurable loss
```

The last point is the most demanding: for each block, ask "what happens if I
remove it?". If the answer is "I don't know", it is a candidate for testing, not something obviously
to be kept.
