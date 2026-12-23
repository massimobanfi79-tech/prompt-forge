# 11 — Twelve misconceptions about prompt optimization

Read **before** recommending a technique. Each entry states its evidence rank (`01` §5) and
distinguishes what is measured from what is merely repeated.

---

## #1 — "A more detailed prompt is a better prompt"

**FALSE, and measured.** A generic improvement template applied to three tasks produced
**−10 points** in extraction and **−13.3 points** in RAG, while gaining +13.4 points in
instruction following (arXiv 2601.22025). The cause: generic rules conflicting with the
task's own constraints — a markdown template corrupting JSON output, a generic pressure to
"be helpful" producing unsupported claims.

The official documentation is explicit: "**Longer, more complex prompts are NOT always
better.**"

**Takeaway:** adding is a trade-off, not a gain. Rank 4.

---

## #2 — "You have to tag the whole prompt in XML"

**PARTLY OUTDATED, and the two official sources diverge.**

| Source | Position |
|---|---|
| Platform documentation | "XML tags help Claude parse complex prompts unambiguously… reduces misinterpretation" |
| "Best practices for 2026" guide | "**Heavy XML tag usage: now unnecessary for most cases**; clear headings and whitespace suffice" |

This is not a contradiction but a shift in threshold: recent models parse implicit structure
well. Markup retains a **non-negotiable** value in one single case — delimiting injected
content of external origin. There, it is no longer a question of readability but of security
(§08).

**Rule:** tag what must be distinguished with no possible ambiguity, not what should look
nice. Rank 3.

---

## #3 — "Instructions must be at the top so the model knows what to do"

**FALSE on long inputs.** The official recommendation is the opposite: "Place your long
documents and inputs **near the top** of your prompt, **above** your query, instructions, and
examples." With a quantified effect: "Queries at the end can improve response quality by **up
to 30 percent** in tests, especially with complex, multidocument inputs."

The model reads everything before generating; what matters is not the reading order but the
proximity between the instruction and the moment of generation. Rank 3.

---

## #4 — "It is proven that LLMs don't understand negative instructions"

**THE RECOMMENDATION IS OFFICIAL, THE "PROOF" IS NOT.**

Anthropic does recommend: "Tell Claude what to do instead of what not to do." It is a rank 3
source, and positive reformulation is good practice.

But the article most often cited as an empirical demonstration of the failure of negative
instructions — the "Pink Elephant Problem" — **contains no quantitative measurement**.
Checked: it rests on three forum observations (a user reporting that Claude Code was creating
duplicate files despite a "NEVER create duplicate files" rule, another finding that "it
produces worse results", a third on Gemini's inconsistency). No model tested systematically,
no protocol, no figures.

**Consequence for writing:** apply positive reformulation because the provider recommends it,
and **never** announce it as a measured fact. Rank 3, not rank 4.

---

## #5 — "Setting a cache breakpoint captures everything before it"

**FALSE, and the mistake costs money continuously.** A cache breakpoint writes **only one**
entry: the hash of the full prefix up to and **including** the marked block. On reading, the
system looks back at most **20 blocks** — but will find nothing at positions where no entry
was written.

Placing the boundary on the user message, "to capture everything", guarantees a cache miss on
every request. You then pay for the write at **1.25×** the input price, indefinitely.

**A misplaced boundary costs 25% more than having no cache.** This is the only case in this
skill where a botched optimization is strictly worse than no optimization.
Rank 3.

---

## #6 — "My prompt is 8,000 tokens, I checked"

**CHECKED WHEN, AND AGAINST WHAT?** Two cumulative traps:

1. **Tool definitions count.** They are included in the input token count. Ten well-documented
   tools can weigh more than the system prompt.
2. **Tokenization has changed.** Recent models produce **about 30% more tokens** for the same
   text. A prompt at 8,000 tokens on an earlier model can weigh 10,400 on the current model.

The only count that is authoritative is the `count_tokens` endpoint, **free**, to be queried
against the **target model**. Any offline estimate — including that of `pf-tokens.py` — is a
framing, not a measurement. Rank 3.

---

## #7 — "Prefill is the best way to force a format"

**OUTDATED.** Prefilling the last assistant turn **is no longer accepted starting with
Claude 4.6**; the affected requests return a **400 error**.

The documented replacements cover the four historical uses: forcing a format (explicit
instructions + output tags, or structured output), removing a preamble (direct directive),
avoiding a miscalibrated refusal (explicit reframing), continuing a text (continuation
directive with the text in context). See §09 §2. Rank 3.

---

## #8 — "A valid JSON is a correct answer"

**FALSE, and the confusion is frequent.** Structured output mechanisms guarantee the
**form** — the schema is enforced at decoding. They guarantee nothing about the
**substance**: a perfectly compliant JSON can contain entirely invented values.

Operational corollary: an output contract must always contain a substance criterion distinct
from the form criterion. "JSON compliant with the schema" is not a sufficient success
criterion; "JSON compliant **and** no value absent from the source document" is one.
Rank 3.

---

## #9 — "More examples, better output"

**FALSE beyond 3 to 5.** The official recommendation is "3 to 5 examples for best results",
with three required qualities: relevant, **diverse**, structured.

The risk is not only cost. Recent models "pay very close attention to details in examples":
overly homogeneous examples cause an **accidental** regularity to be picked up — if all five
examples start with a verb, the output will always start with a verb, including when that is
not wanted.

**Diversity outweighs number.** Three contrasting examples are worth more than ten variants of
the same case. Rank 3.

---

## #10 — "A detailed persona improves answers"

**MORE NUANCED THAN BEFORE.** The platform documentation maintains that a role in the system
prompt "focuses Claude's behavior and tone" and that "even a single sentence makes a
difference". The 2026 guide, on the other hand, places overly specific *role prompting* among
the techniques that have become less critical: "constraining personas can limit helpfulness;
explicit perspective requests work better".

**Applicable synthesis:** one sentence of functional role yes; a biography no. "You are a
technical reviewer specialized in application security" is enough; adding twenty years of
fictional career and a temperament only consumes tokens and restricts answers outside the
role. Rank 3.

---

## #11 — "An LLM judge gives an objective evaluation"

**FALSE without precautions.** The documented biases of the LLM judge are systematic, not
random: position (prefers the first or the last option), verbosity (prefers the longest
answer), self-preference (prefers a text from its own model family), sycophancy (scores high
by default), halo (good form earns good marks on substance).

Mandatory countermeasures (§07 §4): evaluate in both orders, state explicitly that length is
not a criterion, require the citation of an excerpt supporting each score, score form and
substance separately — and **validate the judge itself** on 20 hand-scored cases before
trusting it on 200.

An unvalidated judge produces numbers, not measurements. Rank 4-5.

---

## #12 — "Automatic prompt optimization is a gadget"

**FALSE, but it does not do the same job.** Reflective optimization approaches achieve
substantial gains on tasks with a clear metric — the GEPA framework claims for example
improvements from 32% to 89% on ARC-AGI agent tasks and from 55% to 82% on coding tasks, with
100 to 500 evaluations where reinforcement learning requires 5,000 to 25,000. These figures
are the ones announced by the project, not reproduced here.

**The distinction that matters:** these tools optimize against a **metric**, and produce
prompts that nobody rereads. Prompt Forge produces **readable, auditable and documented**
artifacts, optimized against a **contract** that the human wrote.

The two are complementary, and the right advice depends on the case:

| Situation | Appropriate tool |
|---|---|
| Reliable automatic metric, large volume, quality matters more than readability | DSPy / GEPA |
| Artifact to be maintained, audited, evolved by humans | Prompt Forge |
| Both | Prompt Forge for the contract and hardening, GEPA for fine-tuning |

Recommending DSPy or GEPA when it is the right choice is part of the job. See §12. Rank 5.
