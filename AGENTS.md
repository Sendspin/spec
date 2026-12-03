# AGENTS.md

Guidance for AI agents, such as Claude Code, GitHub Copilot and OpenAI Codex, working with this repository. `CLAUDE.md` links to this file.
These are guidelines, not hard rules. When a contributor or maintainer decides otherwise for a change, their decision wins.

## Editing the spec

- Edit the split source files, never `README.md`, and run `python3 tools/build-readme.py --check` afterwards. [CONTRIBUTING.md](CONTRIBUTING.md) lists the files and the editorial rules every change follows, and [STYLE.md](STYLE.md) the formatting rules.
- When you describe or apply an existing rule, use its exact terms and conditions. Don't soften a MUST or SHOULD, and don't add a condition the text doesn't have.
- Before writing new normative text, grep each new term and reuse the spec's existing one.
- The spec is a release candidate for its first stable release. Prefer changes that existing clients and servers keep working with. A pull request that breaks them fills in the "Breaking changes" section of the pull request template.
- Clients see no paused state. A paused group reports `playback_state: 'stopped'` and keeps its metadata and artwork, so don't propose pause rules for clients.
- The dynamic pairing code is the main pairing method, ahead of the static pairing code and the pairing PSK. Treat its rules as high impact.

## Reviewing

- Look closely at every change to a MUST or SHOULD, to message fields and enum values, to pairing and security, and to time synchronization, however small.
- Flag wording only when it changes the meaning or leaves an ambiguity an implementer would hit.
- Drop findings that only matter when the other side breaks the spec, unless a peer that breaks it on purpose could exploit them.
- A "such as" list gives examples, not requirements.
