# Frontend Skill Sources

These skills are vendored for this repository only. Upstream skill
instructions are copied without modification.

## Anthropic Skills

Source: `https://github.com/anthropics/skills`

Commit: `6e83444ffacecd38b93d1be8381967de84a427f6`

License: Apache-2.0. Each vendored skill directory contains the upstream
`LICENSE.txt` file.

| Skill | Vendored directory |
| --- | --- |
| `frontend-design` | `.agents/skills/frontend-design/` |
| `webapp-testing` | `.agents/skills/webapp-testing/` |

## Vercel Agent Skills

Source: `https://github.com/vercel-labs/agent-skills`

Commit: `5a37a6329fbad3666c3207392a6a7c0110e92efb`

License: MIT, as declared in the upstream `README.md` and in the `SKILL.md`
metadata where present. The pinned repository does not include a standalone
root license file, and these vendored skill directories do not add one.

| Skill | Vendored directory | License evidence |
| --- | --- | --- |
| `web-design-guidelines` | `.agents/skills/web-design-guidelines/` | Upstream `README.md` and bundled guidelines license below |
| `react-best-practices` | `.agents/skills/react-best-practices/` | `SKILL.md` metadata: `license: MIT` |
| `composition-patterns` | `.agents/skills/composition-patterns/` | `SKILL.md` metadata: `license: MIT` |

### Bundled Web Interface Guidelines

The file `.agents/skills/web-design-guidelines/references/command.md` comes
from a separately licensed upstream repository:

- Source: `https://github.com/vercel-labs/web-interface-guidelines`
- Commit: `434b7f91364665f2f733b310ec54809bf8f37937`
- License: MIT
- License copy: `.agents/skills/web-design-guidelines/LICENSE`

Copyright (c) 2025 Vercel Labs. The bundled MIT license is reproduced in the
license copy next to the vendored skill.
