# 09 — Portability: what transfers, what breaks

A prompt is calibrated for one model. Moving it without revalidation is the most frequent cause
of silent regression — and the easiest to avoid.

---

## 1. The three layers of portability

| Layer | Content | Portability |
|---|---|---|
| **Intent** | The output contract: task, format, invariants, success criterion | **Total** — independent of the model |
| **Formulation** | Structure, markup, examples, tone of the instructions | **Partial** — to be adapted |
| **Mechanics** | Prefill, thinking parameters, cache, structured outputs, tool calls | **None** — specific to the provider and the version |

**Practical consequence:** the contract (§01) survives every port. That is the additional
reason to write it down — it is the only durable asset of the optimization.

---

## 2. What breaks when changing Claude models

| Break | Detail | Fix |
|---|---|---|
| **Prefill removed** | Prefilling the last assistant turn is no longer accepted starting with Claude 4.6; the affected requests return a **400 error** | Explicit format instructions, output tags, or a direct directive to omit the preamble |
| **Adaptive thinking** | The fixed-budget thinking configuration is replaced by an adaptive mode with an effort level | Migrate the call configuration |
| **Tokenization** | Recent models produce **about 30% more tokens** for the same text | Recount against the target model; revise the budgets |
| **Minimum cache threshold** | Varies from 512 to 4,096 tokens depending on the model | Check the target model's threshold |
| **Verbosity** | Recent models are "less verbose, more direct" and may omit recaps | Explicitly ask for a summary if you want one |
| **More literal instruction following** | Recent models follow directives more precisely — vague directives that "worked" become visibly deficient | This is an improvement: fix the directive, don't work around it |

### Prefill migration — the four cases

| Historical use of prefill | Replacement |
|---|---|
| Forcing a format (`{`, `<answer>`) | Explicit format directive + output tags, or structured output |
| Removing the preamble | "Start directly with the content, without an introductory sentence." |
| Avoiding a miscalibrated refusal | Explicitly reframe the task and its legitimate context |
| Continuing a text | "Continue the text below from its last word" with the text in context |

---

## 3. Cross-provider differences

The items below are of **evidence rank 3 to 5**: provider documentation and converging field
reports, not measured in a single, comparable protocol. Treat them as points of attention
during a port, not as laws.

| Dimension | Claude family | GPT family | Gemini family | Open models |
|---|---|---|---|---|
| XML markup | historically recommended, today optional outside injected content | works, little emphasized | works | often beneficial — smaller models, more sensitive to structure |
| System prompt | distinct channel, strongly followed | distinct channel | distinct channel | sometimes simulated by concatenation |
| Structured output | dedicated mechanism | dedicated mechanism | dedicated mechanism | often absent — plan for validation + retry |
| Thinking | adaptive mode with effort | configurable reasoning effort | dedicated mode | must be prompted by a directive |
| Useful context length | large, but context rot is real | same | same | often far below the advertised limit |
| Sensitivity to examples | high on recent models | high | high | very high — the examples carry most of the weight |

**General rule for downward porting** (large model → small model): what was implicit becomes
explicit, what was described becomes shown. Small models need more examples and fewer nuances.

**General rule for upward porting** (small → large): prune. The crutches added for a small
model become noise that dilutes attention. This is a typical case where the prompt "improved"
for one model is degraded for another.

---

## 4. Porting protocol — mode G

```
1. EXTRACT THE CONTRACT       If absent, reconstruct it before anything else — it is the
                              only thing that transfers in full

2. INVENTORY THE MECHANICS    List everything that depends on the provider:
                              prefill, thinking parameters, cache, schemas,
                              tool-call format, hard-coded model names

3. CAPABILITY DIFF            For each item: available / different / absent
                              on the target

4. ADAPT                      Handle the "absent" ones with the §2 table, the "different"
                              ones with the target provider's docs

5. RECOUNT                    Tokens against the TARGET model — the gap can reach 30%

6. REVALIDATE IN FULL         Complete golden set, not a sample.
                              A port is a major change, not an adjustment

7. DOCUMENT                   Provenance block: old model, new model,
                              observed gaps, adaptations made
```

**Step 6 is non-negotiable.** A port validated on three cases is an unvalidated port. Porting
regressions hide in edge cases, not in the nominal case — which, for its part, almost always
works.

---

## 5. Writing a portable prompt from the start

When portability is an explicit objective:

```
□ The contract is written and separate from the prompt itself
□ No provider-specific mechanics in the body of the prompt
□ The output format is described AND demonstrated by an example
   (the description survives everywhere; the enforcement mechanism does not)
□ The examples are in an identifiable block, replaceable as a whole
□ The model name is written nowhere in the prompt
□ Budgets are expressed as proportions, not as absolute tokens
□ A mechanical output test exists (schema validation), independent of the provider
```

**Accepted cost of portability:** a portable prompt performs less well on each model than a
prompt specialized for that model. It is a trade-off, to be stated — not a free lunch.
