#!/usr/bin/env python3
"""Generate README.md by assembling the split spec files into a single page.

README.md is a build artifact. Edit template.md (and the source files it
includes), not README.md. Run `python3 tools/build-readme.py` to rebuild,
`--check` to verify it is in sync.

template.md is the assembly root: the head of the document followed by
`<!-- include: <path> -->` directives naming the source files to append, in
order. HTML comments in any source file are dropped from the generated page. A
`<!-- keep: ... -->` line marks the comment right after it to be emitted
verbatim, which is how the generated-file banner reaches the top of README.md.

Headings below the page title are numbered at build time: `##` headings are
numbered 1, 2, 3, a `###` under section 1 is 1.1, and so on. Source headings carry no
numbers. A numbered heading keeps the anchor of its unnumbered text through an
explicit `<a id>`, so links stay valid when sections are renumbered, and gets a
`section-<number>` anchor (`section-10.2`) for citing a section by number. An
`<!-- unnumbered -->` line right before a heading leaves that heading and its
subsections unnumbered; it must sit alone on its line, and only blank lines may
come between it and the heading.
"""

import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = "template.md"

COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
INCLUDE_RE = re.compile(r"include:\s*(\S+)\s*$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
# A backtick fence has no other backtick on its line; ```x``` is inline code.
FENCE_RE = re.compile(r"^ {0,3}(`{3,}(?!.*`)|~{3,})(.*)$")

# Stands in for an `<!-- unnumbered -->` directive between comment stripping
# and numbering. NUL cannot occur in the Markdown sources.
UNNUMBERED = "\x00unnumbered\x00"
KEEP_UNNUMBERED = "<!-- keep: --> must precede the comment it keeps, not <!-- unnumbered -->"


class BuildError(Exception):
    """A source problem that stops the page from being generated."""


def slug(heading):
    h = re.sub(r"[^a-z0-9 _-]", "", heading.strip().lower())
    return h.strip().replace(" ", "-")


def number_headings(pieces):
    """Number the headings of the rendered pieces in page order.

    `pieces` is a list of (path, text). Returns the pieces with numbered
    headings, per piece the anchors of its headings in order, and the set of
    `section-<number>` anchors. The page title (`#`) is not numbered; `##` is
    the first level. Each numbered heading gets an `<a id>` holding the slug of
    its unnumbered text, which is the anchor links use, and an `<a id>` holding
    its section number.
    """
    counters = []  # counters[i] is the current number at level i + 2
    unnumbered_below = None  # level of the unnumbered heading in force
    pending_unnumbered = False
    out, anchors, section_ids = [], [], set()
    for path, text in pieces:
        where = " in " + path if path else " in " + TEMPLATE
        lines, piece_anchors, fence = [], [], None  # fence: (char, length)
        for line in text.split("\n"):
            if UNNUMBERED in line:
                if line != UNNUMBERED:
                    raise BuildError(
                        "<!-- unnumbered --> must be alone on its line" + where
                    )
                pending_unnumbered = True
                continue
            f = FENCE_RE.match(line)
            if fence is None and f:
                fence = (f.group(1)[0], len(f.group(1)))
            elif (
                fence
                and f
                and f.group(1)[0] == fence[0]
                and len(f.group(1)) >= fence[1]
                and not f.group(2).strip()
            ):
                fence = None
            m = None if fence or f else HEADING_RE.match(line)
            if not m:
                if pending_unnumbered and line.strip():
                    raise BuildError(
                        "<!-- unnumbered --> is not directly followed by a heading"
                        + where
                    )
                lines.append(line)
                continue
            hashes, title = m.groups()
            level = len(hashes)
            anchor = slug(title)
            piece_anchors.append(anchor)
            if unnumbered_below is not None and level <= unnumbered_below:
                unnumbered_below = None
            if pending_unnumbered:
                if level == 1:
                    raise BuildError(
                        "<!-- unnumbered --> cannot apply to the page title" + where
                    )
                unnumbered_below, pending_unnumbered = level, False
            if level == 1 or unnumbered_below is not None:
                lines.append(line)
                continue
            depth = level - 1  # `##` is depth 1
            if depth > len(counters) + 1:
                raise BuildError(
                    "Heading skips a level (%s directly under %s): %s"
                    % (hashes, "#" * (len(counters) + 1), title)
                )
            counters = counters[:depth]
            if len(counters) < depth:
                counters.append(0)
            counters[-1] += 1
            number = ".".join(str(n) for n in counters)
            section_id = "section-" + number
            section_ids.add(section_id)
            lines.append(
                '%s <a id="%s"></a><a id="%s"></a>%s. %s'
                % (hashes, anchor, section_id, number, title)
            )
        if pending_unnumbered and path:
            raise BuildError("<!-- unnumbered --> is not followed by a heading" + where)
        out.append((path, "\n".join(lines).strip("\n")))
        anchors.append(piece_anchors)
    if pending_unnumbered:
        raise BuildError("<!-- unnumbered --> is not followed by a heading")
    return out, anchors, section_ids


def _fs_read(rel):
    return open(os.path.join(ROOT, rel), encoding="utf-8").read()


def _index_read(rel):
    """Read a source file from the git index (its staged content)."""
    import subprocess

    r = subprocess.run(
        ["git", "-C", ROOT, "show", ":" + rel],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if r.returncode != 0:
        sys.exit("Included file is not staged: %s (git add it first)" % rel)
    return r.stdout


def pieces_from_template(reader):
    """Ordered content pieces from template.md.

    Each piece is ("inline", text) for prose or a kept comment, or ("file",
    path) for an included source file. Dropped comments and the include/keep
    directives themselves yield no piece.
    """
    text = reader(TEMPLATE)
    pieces, pos, keep_next = [], 0, False

    def add_inline(chunk):
        if chunk.strip():
            pieces.append(("inline", chunk))

    for m in COMMENT_RE.finditer(text):
        add_inline(text[pos : m.start()])
        pos = m.end()
        inner = m.group(0)[4:-3].strip()
        inc = INCLUDE_RE.match(inner)
        if inner.startswith("keep:"):
            keep_next = True
        elif inner == "unnumbered":
            if keep_next:
                raise BuildError(KEEP_UNNUMBERED + " in " + TEMPLATE)
            pieces.append(("inline", UNNUMBERED))
        elif inc:
            pieces.append(("file", inc.group(1)))
            keep_next = False
        elif keep_next:
            pieces.append(("inline", m.group(0)))  # emit this comment verbatim
            keep_next = False
        # otherwise the comment is dropped
    add_inline(text[pos:])
    return pieces


def strip_comments(text, path):
    """Drop HTML comments from a source file, keeping only a comment that a
    `<!-- keep: ... -->` line immediately precedes."""
    out, pos, keep_next = [], 0, False
    for m in COMMENT_RE.finditer(text):
        out.append(text[pos : m.start()])
        pos = m.end()
        inner = m.group(0)[4:-3].strip()
        if inner.startswith("keep:"):
            keep_next = True
        elif inner == "unnumbered":
            if keep_next:
                raise BuildError(KEEP_UNNUMBERED + " in " + path)
            out.append(UNNUMBERED)
        elif keep_next:
            out.append(m.group(0))  # emit this comment verbatim
            keep_next = False
        # otherwise the comment is dropped
    out.append(text[pos:])
    return "".join(out)


def generate(reader=_fs_read):
    rendered = []  # (repo-relative path or "", stripped text)
    for kind, val in pieces_from_template(reader):
        if kind == "inline":
            rendered.append(("", val.strip("\n")))
        else:
            rendered.append((val, strip_comments(reader(val), val).strip("\n")))
    rendered, piece_anchors, section_ids = number_headings(rendered)

    # Every heading's page anchor. Two headings sharing a slug would give GitHub
    # ambiguous anchors, so require them disambiguated at the source instead.
    anchors, dupes = set(), []
    for slugs in piece_anchors:
        for s in slugs:
            if s in anchors:
                dupes.append(s)
            anchors.add(s)
    if dupes:
        raise BuildError(
            "Duplicate heading anchors (disambiguate in the source): "
            + ", ".join(sorted(set(dupes)))
        )
    # Section-number anchors are not link targets in the sources (a number moves
    # when sections are renumbered), but must not shadow a heading anchor.
    clashes = anchors & section_ids
    if clashes:
        raise BuildError(
            "Heading anchors clash with section-number anchors: "
            + ", ".join(sorted(clashes))
        )

    # repo-relative path -> top-heading slug, for resolving anchorless file links
    top = {p: slugs[0] for (p, _), slugs in zip(rendered, piece_anchors) if p and slugs}
    link_re = re.compile(r"\]\(([^)]+)\)")

    def rewrite_in(src_dir):
        def rewrite(m):
            tgt = m.group(1)
            if tgt.startswith(("http://", "https://", "#")):
                return m.group(0)
            path, _, anchor = tgt.partition("#")  # cross-file link -> intra-page
            if not anchor:
                rel = os.path.normpath(os.path.join(src_dir, path)).replace(os.sep, "/")
                anchor = top.get(rel, "")
            return "](#%s)" % anchor

        return rewrite

    body = "\n\n".join(
        link_re.sub(rewrite_in(os.path.dirname(p)), txt) for p, txt in rendered if txt
    )

    dangling = sorted(
        a for a in re.findall(r"\]\(#([^)]*)\)", body) if a not in anchors
    )
    if dangling:
        raise BuildError(
            "Links point at anchors with no matching heading: "
            + ", ".join("#" + a for a in dangling)
        )

    return body + "\n"


def _build_or_exit(reader=_fs_read):
    try:
        return generate(reader)
    except BuildError as e:
        sys.exit(str(e))


if __name__ == "__main__":
    readme = os.path.join(ROOT, "README.md")

    if "--check" in sys.argv:
        cur = open(readme, encoding="utf-8").read() if os.path.exists(readme) else ""
        if cur != _build_or_exit():
            sys.exit("README.md is out of sync. Run: python3 tools/build-readme.py")
        print("README.md is in sync.")

    elif "--precommit" in sys.argv:
        # Regenerate README from the STAGED sources so a partial commit gets a
        # README matching exactly what it commits. Only the staged sources need
        # to build, so unrelated work in progress does not block the commit.
        # Never overwrite a hand-edited README.
        import subprocess

        def show(ref):
            r = subprocess.run(
                ["git", "-C", ROOT, "show", ref],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            return r.stdout if r.returncode == 0 else None

        staged_out = _build_or_exit(_index_read)
        staged = show(":README.md")
        if staged == staged_out:
            sys.exit(0)  # staged README already matches the staged sources

        # A staged README that matches no generated rendering (staged sources,
        # working-tree sources, or HEAD) is a direct edit to a generated file.
        # The working tree may not build mid-edit, so tolerate that here.
        try:
            worktree_out = generate()
        except BuildError:
            worktree_out = None
        generated = {staged_out, worktree_out, show("HEAD:README.md")}
        if staged is not None and staged not in generated:
            sys.exit(
                "README.md is a generated file (see the banner at its top).\n"
                "Your direct edits to README.md would be lost on rebuild.\n"
                "Put the change in template.md or the source files it includes,\n"
                "or discard it with: git checkout -- README.md"
            )

        open(readme, "w", encoding="utf-8", newline="\n").write(staged_out)
        subprocess.run(["git", "-C", ROOT, "add", "README.md"])
        print("README.md regenerated from staged sources and staged.")

    else:
        out = _build_or_exit()
        open(readme, "w", encoding="utf-8", newline="\n").write(out)
        print("wrote README.md (%d lines)" % out.count("\n"))
