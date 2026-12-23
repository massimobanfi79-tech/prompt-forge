# 06 — Optimizing artifacts that are not prompts

A prompt is only one of the objects you give an AI. A script, a data file, a
codebase, a `SKILL.md`, an MCP tool description are also *read by a model* —
and behave well or badly depending on how they are written. No prompt optimization
tool on the market covers this scope.

**Unifying principle:** every artifact intended for an AI obeys the same physics (§02) —
finite attention budget, position bias, cost per token. What changes is the form.

---

## 1. Code files and scripts

### What actually helps a model understand code

| Lever | Effect | Cost |
|---|---|---|
| Explicit names (`user_id` rather than `user`) | High — removes an ambiguity at every occurrence | none |
| Type annotations at boundaries | High — replaces paragraphs of explanation | low |
| Intent docstring (the *why*) on non-obvious functions | High | low |
| One file = one responsibility | High — allows loading only what is needed | refactoring |
| Comments paraphrasing the code | **Negative** — consumes tokens, drifts out of sync | — |
| License header repeated in every file | **Negative** in an agent context | — |

**A useful counter-intuition:** adding comments generally does not help a model
understand code. A model reads code better than it reads comments about the code.
What helps is what the code **does not say**: the intent, the invariants, the traps,
the reasons for an odd choice.

### The orientation file

The best investment for making a codebase readable by an AI is not to
modify the code, it is to add an orientation file at the root:

```markdown
# Orientation

## What this project does
<two sentences>

## Entry points
- `src/main.py` — CLI
- `src/api/` — HTTP routes

## Invariants never to break
- Every database write goes through `repository/` — never direct SQL elsewhere
- Identifiers are UUID v7, never auto-incremented integers

## Known traps
- `utils/legacy.py` is called by cron, despite its name — do not delete
- Integration tests require the `TEST_DB_URL` variable

## What not to modify without discussion
- The schema of `events` (consumed by three external services)
```

The **Invariants**, **Traps** and **Do not modify** sections carry most of the value:
this is the information that no reading of the code provides.

---

## 2. Documents and knowledge bases

| Rule | Reason |
|---|---|
| Consistent hierarchical headings | Serve as an index and as anchor points for citation |
| One fact per sentence in critical passages | A model quotes short units more faithfully |
| Tables rather than prose for comparative data | Far higher information density per token |
| Absolute dates, never relative ones | "last year" is undecidable outside the time of writing |
| Acronyms expanded at first occurrence in each document | The model may receive only a fragment |
| Source metadata at the head | Makes it possible to require verifiable citations |

**The trap of the document rewritten for AI.** Rewriting a document in telegraphic style to
"save tokens" often removes the logical connectors that carry the meaning. Useful
compression targets **redundancy** (repetitions, politeness formulas, empty
transitions), not **syntax**.

---

## 3. Tabular and structured data

| Format | Token cost | Model readability | When to use it |
|---|---|---|---|
| CSV | **lowest** | good if the header is explicit | large homogeneous volumes |
| Markdown table | medium | very good | small volumes also read by a human |
| JSON array of objects | **highest** — keys repeated on every row | good | when the structure is irregular |
| Columnar JSON `{"col": [...]}` | low | medium | large volumes with a fixed structure |
| YAML | medium | good | configuration, not bulk data |

**Order-of-magnitude rule:** on 1,000 rows with 10 columns, going from a JSON array
of objects to CSV typically divides the token cost by 2 to 4, because column names
are no longer repeated on every row. The exact figure depends on the length of the column
names — check it with `pf-tokens.py` on a real sample before converting a
large volume.

**Always attach a column dictionary** at the head, outside the data:

```
Columns: id (UUID), ts (ISO-8601 UTC), amount_cents (integer, euro cents),
status (enum: pending|settled|failed)
```

Without it, a model will interpret `amount` as euros half the time.

---

## 4. `SKILL.md` and tool descriptions — the routing case

This is the most specific case, and the one where optimization has the most measurable effect:
a badly written description means the skill **never triggers**.

### The description is a routing rule, not a summary

| Bad | Good |
|---|---|
| "Tools for document management" | "Create, read, modify and delete documents. Use whenever the user mentions a file, a report, a note or a document, even without naming the tool" |
| Describes a category | Describes **when to trigger** |

**Elements of a description that triggers:**
1. What the skill does, in concrete terms (1-2 sentences);
2. The explicit triggers — the words the user will actually use;
3. The "even if the user does not mention X" pattern;
4. The non-obvious use cases;
5. What is **not** covered, when a neighboring skill exists — otherwise the two
   fight over routing.

**Hard constraint:** 1,024 characters for a claude.ai skill. Count, do not estimate.

### Tool descriptions: the official guidance

- **Unambiguous naming**: `user_id` rather than `user`.
- **Namespaces by prefix**: `asana_search`, `asana_projects_search`. The choice of
  prefix vs. suffix produces **measurable** performance differences — validate it by evaluation
  rather than deciding by taste.
- **Return signal, not raw data**: avoid `uuid`, `mime_type`,
  `256px_image_url`; prefer `name`, `file_type`, `image_url`. Resolving opaque identifiers
  into interpretable language "significantly improves Claude's precision in
  retrieval tasks by reducing hallucinations".
- **A `response_format` parameter** with `concise` / `detailed`: in a documented real case, the
  concise variant used **72 tokens versus 206** — about one third — with no loss
  of functionality.
- **Actionable error messages** rather than opaque codes: the error is read by the model,
  which must be able to correct its call.
- **Pagination, filtering, truncation** with reasonable default values.

### The routing test

A description is not judged by reading it, but by using it. Minimal protocol:

```
1. Write 10 phrasings the user might use, including 3 oblique ones
   ("my thing is full", "it's crawling", "I can't install anything anymore")
2. Write 5 phrasings that MUST NOT trigger
3. Check triggering on all 15
4. Target: 10/10 on true positives, 0/5 on false positives
```

A description that triggers on all 15 is as defective as one that triggers on
none — it steals routing from the other skills.

---

## 5. Configuration files and persistent instructions

Persistent instruction files (such as `CLAUDE.md`, preferences, custom
instructions) obey a particular constraint: **they are loaded in every session,
for every task**. Their cost is permanent, their benefit occasional.

| Belongs there | Does not belong there |
|---|---|
| Preferences valid everywhere (language, format, tone) | Instructions tied to a single project |
| Security invariants | Technical details of a one-off task |
| Naming conventions actually followed | Aspirations not applied |
| Paths and tools actually used | Long lists of never-triggered rules |

**Relevance test:** for each line, ask "does this line change something
on at least one task per week?". If not, it costs every session for nothing.

---

## 6. General protocol — mode D

```
1. INVENTORY    What must the model be able to do with this artifact?
                → This is the output contract, transposed (§01)
2. MEASURE      pf-tokens.py on the artifact as is
3. PRUNE        Remove what does not serve the contract — redundancy first
4. STRUCTURE    Headings, tables, named blocks, column dictionary
5. GROUND       Source metadata, absolute dates, expanded acronyms
6. TAG          Delimit what comes from an external source (§08)
7. MEASURE      pf-tokens.py after — the delta is reported
8. TEST         Ask the model 3 questions the artifact must allow it to answer
9. BLOCK        Provenance block at the head or in an attached file (§10)
```

Step 8 is the one people skip, and it is the one that reveals that a reorganized table has lost
the column that was needed.
