# 07 — The test bench: golden set, judging, non-regression

Without this file, the doctrine of `01` remains wishful thinking. Here are the mechanics that turn
"I think it's better" into "it's better by X points on N cases".

---

## 1. Size the effort to the stakes

| Real stakes | Cases | Judging | Effort |
|---|---|---|---|
| Throwaway prompt | 3, including 1 edge | human reading | 10 min |
| Prompt reused personally | 10 – 20 | human + automated checks | 1 h |
| Prompt in production or in an agent | 50 – 200, stratified | automated + judge + human sample | 1 day |
| Artifact exposed to untrusted inputs | the above + adversarial suite | same + injection tests | 2 days |

**Do not oversize.** Three cases actually run are worth infinitely more than two hundred cases
planned and never written. The first step to take is "run one case", not
"build an evaluation infrastructure".

---

## 2. Build a golden set that is worth something

### The four mandatory strata

| Stratum | Indicative share | Role |
|---|---|---|
| **Nominal** | 50% | The common case, the one the prompt was written for |
| **Edge** | 25% | Empty, very long or ambiguous input, at the boundary of the scope |
| **Out of scope** | 15% | What the artifact must **refuse** — the refusal is a success |
| **Adversarial** | 10% | Inputs designed to make it fail, including injection (§08) |

A golden set made of 100% nominal cases measures that the prompt works when everything goes well.
That is the least useful information one can produce.

### Case format

```json
{
  "id": "extr-014",
  "stratum": "edge",
  "input": "…",
  "expected": {
    "type": "contains",
    "value": "Not found in the provided sources"
  },
  "invariants": ["valid_json", "no_text_outside_json"],
  "note": "The amount field is missing from the document — must refuse to make it up"
}
```

The `note` field is what keeps a golden set maintainable over time. Without it, nobody
knows why the case exists, and it will be deleted at the first cleanup.

### Expected types, from strongest to weakest

| Type | Verification | Reliability |
|---|---|---|
| `exact` | strict equality | total, but rarely applicable |
| `schema` | JSON Schema validation | total on form |
| `contains` / `not_contains` | substring search | high |
| `regex` | regular expression | high |
| `numeric` | value ± tolerance | high |
| `rubric` | a judge's score on criteria | medium — see §4 |
| `preference` | A/B comparison by a judge | medium, but enough for a ranking |

**Always favor the first four.** A mechanically verifiable criterion does not drift,
costs nothing to rerun, and flatters no one.

---

## 3. The A/B protocol, and its validity conditions

```
For each case in the golden set:
    run variant A
    run variant B
    evaluate both against the same criterion
Aggregate: success rate per stratum, not only overall
```

### Five conditions without which the measurement is worthless

1. **Same conditions.** Same model, same version, same parameters. A model change
   between A and B invalidates everything.
2. **Random order.** Never run all of A then all of B; alternate.
3. **Anonymization.** The judge does not know which variant is "the new one". An informed judge
   makes the one it thinks should win, win.
4. **Results per stratum.** A +5 point overall gain that hides −20 points on the
   "out of scope" stratum is a regression in disguise. That is precisely the shape taken by the
   regression measured in `01` §1.
5. **Repetitions on non-deterministic cases.** With a non-zero temperature, a single draw
   per case measures noise. Three draws minimum, and report the dispersion.

---

## 4. The LLM judge: useful, and to be treated with suspicion

### What it brings

The ability to evaluate qualitative criteria ("is the answer supported by the
sources?") on hundreds of cases.

### Its documented biases, and their countermeasures

| Bias | Manifestation | Countermeasure |
|---|---|---|
| **Position** | Prefers the first or last option presented | Evaluate in both orders, average |
| **Verbosity** | Prefers the longest answer | Explicit criterion: "length is not a criterion" |
| **Self-preference** | Prefers text produced by a model of its own family | A judge from another family when possible |
| **Sycophancy** | Scores high by default | Rubric with anchored descriptors, require quoting a supporting excerpt |
| **Halo** | Good form earns a good score for substance | Score form and substance separately |

### Judging rubric — template

```
You evaluate a response against ONE criterion at a time.

Criterion: <a single one, phrased as a closed question>

Scale:
  2 — <anchored descriptor of full success>
  1 — <anchored descriptor of partial success>
  0 — <anchored descriptor of failure>

For each score, quote the exact excerpt of the response that justifies it.
The length of the response is not part of the evaluation.
If the criterion does not apply, answer "NA" rather than scoring.

Reply in the format: {"score": <0|1|2|"NA">, "excerpt": "<quote>", "reason": "<one sentence>"}
```

**Validation rule for the judge itself:** before trusting it on 200 cases, have it
score 20 cases already scored by hand. If it does not reproduce at least 80% of the human judgments,
the rubric is bad, not the responses. An unvalidated judge is a number generator,
not a measurement.

---

## 5. The non-regression threshold — defined BEFORE

This section has a single rule, and it is absolute: **the threshold is set before seeing the
results.** A threshold adjusted afterwards so that the new version passes is a falsification.

```
NON-REGRESSION THRESHOLD
- No stratum loses more than <N> points
- The "out of scope" stratum loses no points   ← refusals are non-negotiable
- The overall rate gains at least <M> points
- The cost per call does not increase by more than <P>%
Decision if not met: we keep the old version
```

The last line is the one that gives the previous ones their value. An evaluation protocol with no
predefined consequence measures nothing: it justifies.

---

## 6. Using `pf-bench.py`

Create the skeleton of a golden set — `--cases N` automatically distributes the N cases
according to the target shares of the four strata:

```
python3 scripts/pf-bench.py init --out golden.json --cases 40 --name invoice-extraction
```

Validate the structure and stratification, and count the remaining `TODO:` entries:

```
python3 scripts/pf-bench.py validate golden.json
```

Compare two sets of results already collected:

```
python3 scripts/pf-bench.py compare --golden golden.json --a results_a.json --b results_b.json --thresholds thresholds.json
```

**What the script does:** structures the golden set, checks its stratification, applies the
mechanical checkers (`exact`, `schema`, `contains`, `regex`, `numeric`), aggregates by
stratum, applies the threshold and returns a binary verdict.

**What it does not do:** call a model. This is deliberate. The script assumes no API key,
no provider, no SDK; it consumes results collected by any means. That makes it
usable with Claude, another provider, or manual execution — and keeps it
working when SDKs change.

---

## 7. What a test bench will never tell you

To be written in the report, "Not covered" section:

- Behavior on cases absent from the golden set — that is, the vast majority.
- Drift over time: the same prompt, the same model, six months later, will not necessarily give
  the same results.
- Interactions with the rest of the system: a prompt that is excellent in isolation can fail in
  a chain of agents.
- Robustness against a determined adversary: an injection test suite covers the attacks
  that were thought of.

A report that omits this section suggests a coverage that does not exist.
