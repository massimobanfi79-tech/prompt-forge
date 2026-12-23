# Prompt Forge

Prompt Forge is an agent skill for measurable, reproducible optimization of AI-facing artifacts: prompts, system prompts, code, documents, datasets, `SKILL.md` files, and MCP tool descriptions.

## Contents

- `skills/SKILL.md` — the skill entrypoint and routing rules
- `skills/references/` — doctrine, context physics, prompt anatomy, verified techniques, anti-patterns, benchmarking, hardening, portability, provenance, myths, and ecosystem guidance
- `skills/agents/` — critic, architect, and referee sub-agents
- `skills/scripts/` — dependency-free Python 3 audit, lint, token, benchmark, diff, and provenance utilities

## Use

Install or copy the `skills/` directory into the skills location supported by your agent platform. Read `skills/SKILL.md` as the entrypoint.

## Validation

The scripts require Python 3 and no external dependencies. Example checks:

```bash
python3 skills/scripts/pf-audit.py skills/SKILL.md --json
python3 skills/scripts/pf-lint.py skills/SKILL.md
python3 skills/scripts/pf-tokens.py skills/SKILL.md --model claude-opus-5
```
