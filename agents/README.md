# Agent instructions

Each agent's instructions live in its own file here, outside the app code. The backend reads them when an agent runs. Every run records the file's version and a fingerprint of its exact text, so the activity page shows which instructions produced each result.

| File | Agent | Role |
| --- | --- | --- |
| `_rules.md` | All | Rules every agent follows, added before each agent's own instructions |
| `ziva.md` | ZIVA | Planner and coordinator |
| `nyansa.md` | NYANSA | Requirements and research |
| `ananse.md` | ANANSE | Architecture and design |
| `sika.md` | SIKA | Finance |
| `dawuro.md` | DAWURO | Marketing |
| `okyeame.md` | OKYEAME | Secretary |

## Changing an agent's instructions

1. Edit the text below the `---` header.
2. Increase `version` by one.

The change takes effect on the agent's next run; no restart is needed. Even if you forget to raise the version, the recorded fingerprint changes, so every edit stays traceable.

The header must keep `name` (the file name without `.md`), `version` (a whole number) and `title`. If a file is missing or broken, that agent's runs stop with a clear error. The model is never called with partial instructions.

What an agent may do (its tools and spending limits) is set in the backend code, not here. An instruction file cannot give an agent more power.
