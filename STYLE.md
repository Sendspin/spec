# Style

The source files are written in this style. Check new text against it. [CONTRIBUTING.md](CONTRIBUTING.md) has the rules for what goes into the spec.

## Values and terms

- A string value in body text is a quoted code span, also in examples: reason `'another_server'`, `source: 'none'`. Field, message and role names are plain code spans (`source`, `client/hello`), and type lines list values as bare quoted strings (`'jpeg' | 'png'`).
- A recurring term has one spelling: `operator` for the person, `time filter`, `audio chunk`, `public key` and `Sentinel`. Wire values such as `user_request` keep theirs.
- The sentence that defines a term sets it in bold, not in italics or quotes.

## Field lines

- An optional field says when it is present, inline after a comma: `required if X, absent otherwise`, `required if X` when it is optional otherwise, `only if X` when X allows it without requiring it, or `absent when X` to give the meaning of absence.
- A field line reads ``- `name`: type - description``. The type is only `string`, `integer`, `boolean`, `object`, `T[]` or a `|` list of quoted values, so limits such as non-empty or a range go in the description. Nested fields indent two spaces per level.
- A string field whose content the sender chooses says `MUST be at most N bytes in UTF-8`, as its own sentence. A list whose length the sender chooses gives its count as a range (`1-8`). A fixed format, such as an enum value, needs no limit.
- A list that explains values, codecs or reasons reads ``- `x` - meaning``, like a field line.

## Headings and layout

- Headings use sentence case and no trailing punctuation: `### Pairing window`. Proper names and acronyms keep their capitals. Source headings carry no section numbers; the build adds them.
- A paragraph label is bold with the colon inside: `**Key rotation:** text`. A label can also stand alone to introduce a list.
- A role file opens with ``This section describes messages specific to clients with the `x` role, which ...``. It has one section per message, in the order hello support object, `client/state`, command, `server/state`, `stream/start`, `stream/clear`, client stream messages, binary message. Each object section ends its introduction with ``The `x` object in [`message`] has this structure:``, directly above the field list.

## Numbers

- A unit symbol follows a numeral after a space (`150 ms`, `48 kHz`), and a unit without a numeral is spelled out (`in milliseconds`). Seconds, minutes and `characters` are always spelled out. Numbers have no thousands separator, and hex digits are lowercase.
- A range of numbers or characters uses a plain hyphen (`0-100`, `A-Z`), or ``N to `field` `` when a bound is a field name. A description attaches it as `range 0-100`.
