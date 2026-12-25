# Open Rules Question JSON for 5e (2024)

An open JSON format for worked rules questions: a situation at the table, an open question, and an answer that explains every step and cites the page where each rule is printed. It is made for testing and learning the fifth edition (2024) rules, and it belongs to no application. It does not reproduce the rules. Version 0.1.0, working draft.

- [`SPECIFICATION.md`](SPECIFICATION.md): what every section means
- [`schemas/0.1.0/`](schemas/0.1.0): the JSON Schemas for questions and for bindings, which say where outside records are
- [`examples/`](examples): ten questions
- [`tests/cases.json`](tests/cases.json): small changes to the examples, each with the finding it must give
- [`CHANGELOG.md`](CHANGELOG.md) and [`NOTICE.md`](NOTICE.md)

To check a question:

```
pip install "jsonschema[format]"
python scripts/validate.py examples/archive-door.json
python scripts/validate.py --bindings examples/bindings.json examples/steel-at-the-gate.json
python scripts/validate.py --self-test
```

The last command checks the examples and the test cases. GitHub runs it on every pull request and on every change to `main`. The validator checks structure, arithmetic and links. It does not know the rules, so it cannot say whether a ruling is right.

## Examples

| Question | Shows |
| --- | --- |
| [`archive-door`](examples/archive-door.json) | The smallest question: text and one citation |
| [`stuck-gate`](examples/stuck-gate.json) | An ability check that exactly meets its DC, with numbers from a character record |
| [`steel-at-the-gate`](examples/steel-at-the-gate.json) | Advantage, a reroll, an Armor Class that differs from the record, and damage |
| [`fire-in-the-archive`](examples/fire-in-the-archive.json) | One damage roll for two creatures, saving throws, Resistance and rounding |
| [`past-the-ogre`](examples/past-the-ogre.json) | Opportunity Attacks: a ruling about reach and Reactions, without arithmetic |
| [`leaning-bookcase`](examples/leaning-bookcase.json) | A question the DM decides |
| [`borrowed-shield`](examples/borrowed-shield.json) | A new Armor Class that the learner works out, and a creature inside another record |
| [`wet-ledge`](examples/wet-ledge.json) | Advantage and Disadvantage that cancel, and a die that is not rolled |
| [`held-fast`](examples/held-fast.json) | A condition involving three creatures, and how it changes two attacks |
| [`over-the-stream`](examples/over-the-stream.json) | Who is in range, and damage from a list inside another list |

## Before a release

1. The self-test passes.
2. The ten pilot questions pass `--require-resolved` with the new version. They live in the question bank with their characters, not here, and are run from there. They show whether a change breaks real questions. If one no longer passes, fix the format or describe the change in the migration notes.
3. `CHANGELOG.md` has the version and its date.

## Related projects

- [Open Character JSON](https://github.com/bmlindsey/open-character-json-5e-2024) describes fifth-edition (2024) characters. A question can take numbers from its records but does not need them. One of its example characters is copied unchanged to [`examples/data/`](examples/data).
- [Open Rules Reference JSON](https://github.com/bmlindsey/open-rules-reference-json-5e-2024) lists where each rule is printed. A citation can lead to a place listed there but does not need to.

Licensed under the [MIT License](LICENSE). This is an independent, unofficial project. It is compatible with fifth edition.
