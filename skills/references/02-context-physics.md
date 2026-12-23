# 02 — Context physics: what is mechanical and not rhetorical

This file deals with constraints that exist independently of writing quality.
A perfectly written prompt that is badly placed, badly budgeted or badly split for caching
underperforms for reasons that have nothing to do with its content.

---

## 1. The attention budget is finite

Anthropic's official wording: context "must be treated as a finite resource
with diminishing marginal returns". The cause is architectural: a transformer computes
pairwise relations between all tokens; as context length
increases, "the model's ability to capture these pairwise relationships gets stretched
thin".

The observed phenomenon is called **context rot**: recall accuracy degrades as
the window fills up, even before reaching the technical limit.

**Guiding objective, quoted word for word:** "the smallest possible set of high-signal tokens
that maximize the likelihood of some desired outcome".

### Operational consequence: the law of subtraction

Before adding a block, look for which one to remove. Each added token dilutes the attention paid
to all the others. That is why golden rule #4 forbids adding context without
removing any: it is not asceticism, it is a direct consequence of the mechanism.

### The "goldilocks zone" of system prompts

Anthropic warns against two symmetrical extremes:

- **Too rigid**: hard-coded conditional logic, exhaustive decision tree. Brittle,
  breaks at the first unforeseen case.
- **Too vague**: high-level guidance with nothing to hold on to. The model improvises.

The target: "specific enough to guide behavior effectively, yet flexible enough to provide the
model with strong heuristics". Strong heuristics, not a flowchart.

---

## 2. Position matters — and it is measurable

### Official recommendation, with figures

> "Put longform data at the top: Place your long documents and inputs near the top of your
> prompt, above your query, instructions, and examples. This improves performance across all models."

> "Queries at the end can improve response quality by **up to 30 percent** in tests, especially
> with complex, multidocument inputs."

### The underlying phenomenon: *lost in the middle*

Models retrieve information located at the beginning (primacy) and at the end (recency)
of a long context better than information in the middle. The phenomenon has been documented since 2023 and is still
observed on recent models; 2025-2026 work describes it as an **emergent**
property of information retrieval demands during training, and not as
a mere architectural flaw.

### The resulting ordering

```
┌─ TOP ─────────────────────────────────────────┐
│ 1. Role / framing (short)                     │  ← stable, cacheable
│ 2. Long documents, data, corpus               │  ← bulky, cacheable
├─ BODY ────────────────────────────────────────┤
│ 3. Tagged examples                            │  ← semi-stable
│ 4. Context and motivation                     │
├─ TAIL ────────────────────────────────────────┤
│ 5. Operating instructions                     │  ← recency zone
│ 6. Format constraints                         │  ← recency zone
│ 7. The question / the task at hand            │  ← last, variable
└───────────────────────────────────────────────┘
```

**Counter-intuition to remember:** instinct pushes you to put instructions at the top "so that
the model knows what to do before reading". Measurement says the opposite for long inputs.
The model reads everything before answering; what counts is the proximity between the instruction and
the moment of generation.

### Quote grounding

For tasks over long documents, a simple and effective official recommendation:
ask the model to **first quote the relevant passages**, then handle the task.
This concentrates attention on the useful fraction of the document and reduces the influence of the rest.

---

## 3. Tokens: counting, and knowing what you don't know

### The only authoritative count

The `count_tokens` endpoint is **free**, subject to its own rate limits, independent
from those of message creation.

```python
import anthropic
client = anthropic.Anthropic()
r = client.messages.count_tokens(
    model="claude-opus-5",
    system="…",
    tools=[…],
    messages=[…],
)
print(r.input_tokens)
```

It counts the system prompt, the messages, **the tool definitions**, images and PDFs.
Tool definitions are the item everyone forgets: ten well-documented tools
can weigh more than the system prompt itself.

### The cross-model trap

Critical and little-known point: **recent models produce about 30% more tokens
than earlier ones for the same text**. A prompt calibrated at 8,000 tokens on an
earlier model may weigh 10,400 on a recent one. Always recount against the **target
model**, never against yesterday's.

### Offline estimation

`pf-tokens.py` provides a heuristic estimate, with its margin displayed. It serves for
scoping and for relative before/after comparison. It does **not** serve to decide whether you fit
under a tight limit: for that, `count_tokens` or nothing.

---

## 4. The cache boundary — the most often misplaced cost item

### The exact mechanism

A cache breakpoint (`cache_control`) writes **a single** entry: the hash of the full prefix
up to and including the marked block. On read, the system computes the hash at the boundary, then
walks back block by block — **at most 20 blocks**, the cache breakpoint counting as position 1.

Since the hash is cumulative, **changing any block at or before the boundary produces
a different hash** on the next request. Hence the rule: the boundary goes on the
**last block that is identical** across the requests you want to see share a cache.

### The required order

```
tools  →  system  →  messages
```

Strict hierarchy: a change at one level invalidates that level **and all following ones**.
Modifying a tool definition therefore also invalidates the system and the messages.

### Pricing, and why a mistake is expensive

| Operation | Multiplier of the input price |
|---|---|
| 5 min cache write | **1.25 ×** |
| 1 h cache write | **2.0 ×** |
| Cache read (hit or refresh) | **0.1 ×** |

A boundary set on variable content **never** produces a cache hit: every
request rewrites the cache. You then pay 1.25 × the normal price on every call, indefinitely.
**A misplaced boundary costs 25% more than no cache at all.** It is the only case
in this skill where a badly done optimization is strictly worse than no optimization.

### The minimum threshold, variable by model

A prefix shorter than the model's minimum **is not cached, with no error or
warning**. Thresholds range from 512 to 4,096 tokens depending on the model. Check the threshold of the
target model in the official documentation: it is a value that changes with every
generation, and hard-coding it into a tool guarantees it will be wrong in six months.

### The correct pattern

```
[tools]                      ← stable         ┐
[system: role, rules]        ← stable         │ cacheable zone
[reference documents]        ← stable         │
[examples]                   ← stable         ┘ ← cache_control HERE
[conversation history]       ← growing
[current user message]       ← variable
```

Classic mistake: setting the boundary on the user message "to capture everything". The
system then walks back the previous 20 blocks, finds no entry written at those positions,
and declares a cache miss — having paid for the write.

---

## 5. Long-horizon strategies

When a task exceeds what a single window can carry, three documented mechanisms:

| Mechanism | Principle | Cost |
|---|---|---|
| **Compaction** | Summarize the history and restart with a compressed context; keep architecture decisions, discard redundant outputs | Loss of unsummarized information |
| **Note-taking** | Persistent memory outside the context, reread on demand | The model must know when to reread |
| **Sub-agents** | Specialized agents with isolated context, returning summaries of 1,000 to 2,000 tokens | Loss of nuance in the summary |

The common thread: **you do not fight attention saturation by enlarging the window, you
fight it by reducing what you put in it**.

---

## 6. Physics checklist — run before any delivery

```
□ Long documents at the top, instructions and question at the tail
□ No critical instruction buried in the middle of a bulky block
□ Tokens estimated, and counted via count_tokens if the budget is tight
□ Tool definitions included in the count
□ Recounted against the TARGET MODEL, not an earlier model
□ Cache boundary on the last truly stable block
□ Cacheable prefix above the target model's minimum threshold
□ tools → system → messages order respected
□ Variable content strictly AFTER the cache boundary
□ Long-horizon strategy chosen if the task exceeds one window
```
