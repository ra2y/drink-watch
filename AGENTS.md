# Agent guide

Use [README.md](README.md) as the project and documentation index.

- [GLOSSARY.md](GLOSSARY.md) is the source for monitoring terms.
- [docs/monitoring-requirements.md](docs/monitoring-requirements.md) records agreed behavior and validation limits.
- [docs/footage-evaluation.md](docs/footage-evaluation.md) documents evaluation data, commands, and metrics.
- For GROUND footage or annotations, follow [docs/ground-dataset.md](docs/ground-dataset.md) before selecting data or making evaluation claims.
- [docs/camera-tracking-research.md](docs/camera-tracking-research.md) contains research and recommendations, not measured project results.

## Agent skills

### Issue tracker

Issues live in this repository's GitHub Issues; use `gh`. See [docs/agents/issue-tracker.md](docs/agents/issue-tracker.md).

### Triage labels

Use `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, and `wontfix`. See [docs/agents/triage-labels.md](docs/agents/triage-labels.md).

### Domain docs

This is a single-context repo with a root glossary and ADRs under `docs/adr/`. See [docs/agents/domain.md](docs/agents/domain.md).

When a code change alters agreed monitoring behavior, update the requirements document. Keep implementation limits and evaluation evidence tied to the documents that own them; avoid copying those details into the README.
