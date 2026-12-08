# Issue tracker: GitHub

Issues and specs for this repo live in GitHub Issues. Use the `gh` CLI.

## Conventions

- Create: `gh issue create --title "..." --body "..."`
- Read: `gh issue view <number> --json number,title,body,labels,comments`
- List: `gh issue list --state open --json number,title,body,labels,comments`
- Add or remove labels: `gh issue edit <number> --add-label "..."` / `--remove-label "..."`
- Close: `gh issue close <number>`
- Use GitHub's native issue dependencies for blockers when available; otherwise put `Blocked by: #<number>` in the issue body.

Infer the repository from `git remote -v`. Before creating the first issue, confirm `gh repo view --json nameWithOwner` points to this project.

## Pull requests as a triage surface

**No.** Pull requests are not incoming feature requests for triage.

When a skill says to publish an issue or fetch a ticket, use GitHub Issues and the commands above.
