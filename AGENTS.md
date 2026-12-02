# Repository Instructions

## Project-Local Superpowers

- This repository vendors the Superpowers skills under `.agents/skills/`.
- At the start of every task, read and follow `.agents/skills/using-superpowers/SKILL.md`.
- For new features, product changes, or implementation work, use the Superpowers workflow: brainstorming, design review, writing-plans, TDD implementation, review, and verification.
- Save design documents under `docs/superpowers/specs/` and implementation plans under `docs/superpowers/plans/`.
- A dispatched subagent executing a specific assigned task follows that task directly, as required by the `using-superpowers` skill.
- Do not depend on a globally installed Superpowers plugin. The project-local skill directory is the source of truth.
- Keep vendored skill files unchanged unless the user explicitly requests an upstream sync or local customization.

Superpowers source: `https://github.com/obra/superpowers`

Vendored version: `7.0.2`

Vendored commit: `22f0b463e7a5e579904dd6211a520321035526f7`
