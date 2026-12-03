# Style

The source files are written in this style. Check new text against it. [CONTRIBUTING.md](CONTRIBUTING.md) has the rules for what goes into the spec.

## Values and terms

- A string value in body text is a quoted code span, also in examples: reason `'another_server'`, `source: 'none'`. Field, message and role names are plain code spans (`source`, `client/hello`), and type lines list values as bare quoted strings (`'jpeg' | 'png'`).

## Field lines

- An optional field says when it is present, inline after a comma: `required if X, absent otherwise`, `required if X` when it is optional otherwise, `only if X` when X allows it without requiring it, or `absent when X` to give the meaning of absence.
- A field line reads ``- `name`: type - description``. The type is only `string`, `integer`, `boolean`, `object`, `T[]` or a `|` list of quoted values, so limits such as non-empty or a range go in the description. Nested fields indent two spaces per level.
