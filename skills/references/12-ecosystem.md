# 12 — Ecosystem: what exists, and what should be reused

Reimplementing what exists is a waste; ignoring what exists is a fault. This file serves to
point toward the right tool, including when it is not this one.

---

## 1. Automatic metric-driven optimizers

| Tool | Principle | When it is the right choice | Limitation |
|---|---|---|---|
| **DSPy** | Programming rather than prompting: signatures, modules, optimization compilers | Multi-stage pipeline, automatic metric available | The prompts produced are not designed to be reread |
| **GEPA** | Reflective evolution: executes, reads the full traces, diagnoses **why** it fails, mutates, selection by Pareto front | Clear metric, evaluation budget of 100 to 500 calls | Requires a reliable evaluator; output not auditable by construction |
| **Optimizers built into platforms** | Assisted rewriting in a console | Quick starting point | Generic by nature — this is exactly the case measured in `11` #1 |

**Notion to retain from GEPA:** *Actionable Side Information* — the diagnostic feedback from
the evaluator plays the role of a gradient for text. The manual transposition of this idea is
mode B of this skill: don't rewrite by guesswork, but **read the failure traces and fix the
cause**.

**When to point toward them rather than optimize by hand:** as soon as a reliable automatic
metric exists **and** nobody will need to reread the prompt. Saying so frankly is part of the
job.

---

## 2. Test benches and evaluation

| Tool | Contribution | Note |
|---|---|---|
| **promptfoo** | Case declaration in YAML, multi-model comparison, assertions, red-teaming | The most direct tool to materialize §07 |
| **Homegrown harness** | Total control, no dependencies | `pf-bench.py` is deliberately a minimal harness, with no SDK |
| **Tracing and observability** | Measurement in production, drift over time | Indispensable complement: the golden set only measures offline |

**Position of `pf-bench.py`:** it calls no model, deliberately. It structures, validates,
aggregates and renders a verdict on results **collected by any means whatsoever**. This choice
makes it independent of providers and SDKs, therefore durable — but it does not replace a real
evaluation harness if the volume justifies one. In that case, promptfoo.

---

## 3. Existing prompt optimization skills and plugins

| Project | Approach | Takeaway |
|---|---|---|
| **Sentry's `prompt-optimizer` skill** | Engineering methodology: success criteria and evaluation cases **defined upfront**, context inventory, choice of techniques by model family, comparison loops with failure grouping, ruthless pruning of whatever does not improve the evaluations | The closest to this skill's doctrine. Independent convergence on the essential point: **define success before writing** |
| **Community "prompt improver" plugins** | Guided rewriting, sometimes via an automatic hook at input time | Useful for rough-cutting; none produces a contract, a measurement or provenance |
| **Configuration tuning plugins** | Expose environment variables, performance profiles, injection of API parameters | **Out of scope**: they tune the engine, not the prompt. Do not confuse them with prompt optimization |

**What none of them does, and what justifies this skill:**

1. The **output contract written beforehand** as an entry condition, not as a good practice.
2. **Context physics** treated explicitly — position, tokens, cache boundary.
3. **Non-prompt artifacts**: scripts, data, `SKILL.md`, tool descriptions (§06).
4. The **provenance block** delivered with the artifact (§10).
5. **Hardening** and its adversarial test suite (§08).
6. The explicit refusal to announce an unmeasured gain.

---

## 4. Primary sources to consult directly

In decreasing order of reliability. Always prefer the primary source to an article commenting
on it — several of the misconceptions in `11` were born from commentary that distorted the
source.

| Source | What you find there |
|---|---|
| Prompt engineering documentation from the provider of the target model | The authoritative recommendations for that model |
| Documentation on caching and token counting | The exact figures: thresholds, multipliers, TTL |
| Release notes and migration guides | The breaking changes — this is where you learn that a mechanism has been removed |
| Provider engineering articles | The reasoning behind the recommendations |
| Peer-reviewed publications | Measured effects, with their protocol |
| Official interactive tutorials | Useful for learning, not as a reference |

**Citation discipline applied in this skill:** every quantified claim states where the figure
comes from. An unsourced claim is presented as a heuristic, never as a fact.

---

## 5. Integration contract for an external tool

If an external optimizer or evaluator is plugged into this skill, the same separation as for
any external scanner applies:

> **An external optimizer produces candidates. The contract, the acceptance judgment and the
> provenance block remain local.**

| The external tool provides | Prompt Forge retains |
|---|---|
| Prompt variants | The output contract |
| Metric scores | The non-regression threshold and the verdict |
| Failure traces | The classification of causes |
| Rewriting suggestions | The decision to accept, with its trade-off |

A variant that wins on the metric but violates a contract invariant is **rejected**. This is
the case where the automatic measurement and the contract diverge, and it is the contract that
decides — otherwise you optimize the proxy instead of the objective.
