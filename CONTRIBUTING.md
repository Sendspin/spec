# Contributing

## Licensing and sign-off

The specification is licensed under the [Community Specification License 1.0](LICENSE.md); its patent commitments are bounded by [SCOPE.md](SCOPE.md). By opening a pull request you accept the [Contributor License Agreement](CONTRIBUTOR-LICENSE-AGREEMENT.md), which covers your Contribution and, where applicable, your employer's rights. Tick the agreement box in the pull request template; pull requests without it are not merged. The Sendspin name and logo are trademarks of the Open Home Foundation, see [TRADEMARKS.md](TRADEMARKS.md).

## The spec is authored in split source files

`README.md` is a generated single-page rendering of the spec. Do not edit it
directly. Edit the source files and rebuild:

- `template.md` - the document head (title, protocol overview, definitions,
  role versioning) plus the assembly order
- `connection.md`, `messaging.md`, `pairing.md`
- `roles/<role>/<version>.md` - one file per role version

`template.md` is the assembly root. It holds the head of the page and then
lists the files to append with `<!-- include: <path> -->` directives, in order.
To add a source file, place an `include` directive where it belongs.

HTML comments are dropped from the generated page. A `<!-- keep: ... -->` line
marks the comment right after it to be emitted verbatim (this is how the
generated-file banner reaches the top of `README.md`).

Cross-file Markdown links are written file-relative (e.g. `pairing.md#pairing`
from a top-level file, `../../messaging.md#...` from a role file) and rewritten
to intra-page anchors at build time.

Section numbers are added at build time: `##` headings are numbered 1, 2, 3, a
`###` under section 1 is 1.1, and so on. Source headings carry no
numbers. An `<!-- unnumbered -->` line, alone on its line right before a
heading, leaves that heading and its subsections unnumbered.

Each numbered heading has two anchors. The anchor of its unnumbered text, such
as `#encryption`, survives renumbering, and links in the source files use it.
The section-number anchor, such as `#section-7`, cites a section by number and
moves when sections are renumbered, so cite it together with the spec version
it comes from. GitHub also adds an anchor from the numbered text, such as
`#7-encryption`; don't link with it.

## Editorial rules

The source files follow these rules. Check a change against them before proposing it; reviewers point to them instead of re-explaining.

Formatting rules, such as how to write a field line or a heading, are in [STYLE.md](STYLE.md).

- **Each role file is self-contained.** A reader who implements one client role must not need to read another role file. Text that applies to more than one role therefore appears more than once - the PCM encoding convention and codec framing rules, for example, appear in both `roles/player/v1.md` and `roles/source/v1.md`. Do not combine such text into a shared section.
- **A client describes itself across `client/hello` and `client/state`.** A field expected to change during a connection belongs in `client/state`; a field expected to stay constant for the connection, such as device identity or a fixed hardware limit, belongs in `client/hello`. `client/hello` is sent once per connection, so a field placed there can only be updated by reconnecting.
- **Edit the source files, never `README.md`.** `README.md` is generated; the pre-commit hook regenerates it and blocks direct edits.
- **Every heading needs a unique anchor.** The build fails on two headings that produce the same anchor, and on a link to an anchor with no matching heading.
- **Use one canonical name per term.** Where the Definitions section defines a term, body text uses exactly that name - not a synonym or a prefixed variant, unless the prefix disambiguates (`Sendspin client`, where the WebSocket client is a different thing). Prose names agree with the wire identifiers they describe.
- **Keep clients simple.** The server sees the whole system and makes the decisions. Prefer a design that puts logic on the server over one that puts it on every client.
- **Consider security and user experience in every change.** A pull request that trades one for the other says so.
- **Keep implementation advice in the implementation guide.** The spec states what an implementation does. How to build it, including user experience such as pairing screens, goes in the [implementation guide](https://www.sendspin-audio.com/build/guide/), whose source is https://github.com/Sendspin/sendspin-audio.com.
- **Keep the protocol minimal.** Specify only what independent clients and servers need to work together. Server policy, content sourcing and user interfaces stay out of the spec.
- **Rely on the general rules for unknown values.** The forward compatibility and invalid field rules in [messaging.md](messaging.md) already cover unknown fields and values. A new field adds its own rule only when the general one doesn't fit.
- **Keep the reason out of the rule.** Body text states what an implementation does. Why a rule exists goes in the pull request description.
- **Prefer the smallest change.** Before proposing a rule, quote the existing rules that touch the case in the pull request, and prefer extending one of them over adding a new one. Drop sentences an existing rule already implies, and check that no new sentence contradicts its neighbors.
- **Leave per-connection scope implied.** Do not add "on the same connection" to a rule.
- **`**Note:**` blocks are non-normative.** Requirements, whether or not they use uppercase BCP 14 keywords, belong in body text. A note must read as a comment the reader can skip.

## Pull requests

Fill in the pull request template: it asks for the type of change and, for a change that breaks existing clients or servers, which side updates first.

## Pre-commit hook

A hook keeps `README.md` regenerated in every commit from the sources and blocks accidental
direct edits to it. Enable it once per clone with:

```sh
git config core.hooksPath .githooks
```

You need to have `python3` installed for the hook and build tool to work.

## Manually Rebuilding

If you have the pre-commit hook set up, manually running the tool is unnecessary.

```sh
python3 tools/build-readme.py           # regenerate README.md
python3 tools/build-readme.py --check   # verify README.md is in sync (used by CI)
```

The build fails if two headings would produce the same page anchor,
if a heading's anchor matches a section-number anchor (a heading titled
"Section 7"), if a link points at an anchor with no matching heading, if a
heading skips a level (a `####` directly under a `##`), or if an
`<!-- unnumbered -->` line is not alone on its line or not directly followed
by a heading.