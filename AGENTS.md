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

## Frontend Skills

- Use `.agents/skills/frontend-design/SKILL.md` for user-facing visual direction, typography, layout, and interface design quality.
- Use `.agents/skills/web-design-guidelines/SKILL.md` for web interface compliance, accessibility, focus behavior, forms, motion, and interaction review.
- Use `.agents/skills/react-best-practices/SKILL.md` for React performance, data fetching, bundle size, and rendering constraints.
- Use `.agents/skills/composition-patterns/SKILL.md` for component architecture, compound components, and state boundaries.
- Use `.agents/skills/webapp-testing/SKILL.md` for Playwright functional validation, screenshots, and visual acceptance.
- Start and stop local test servers explicitly in the calling workflow. Do not use `.agents/skills/webapp-testing/scripts/with_server.py` for service lifecycle until its upstream child-process cleanup is fixed.

Frontend skill sources:

- Anthropic skills: `https://github.com/anthropics/skills` at `6e83444ffacecd38b93d1be8381967de84a427f6`
- Vercel agent skills: `https://github.com/vercel-labs/agent-skills` at `5a37a6329fbad3666c3207392a6a7c0110e92efb`
