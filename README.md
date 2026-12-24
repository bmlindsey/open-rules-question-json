# Open Rules Question JSON Specification

An open JSON format for worked rules questions: a situation at the table, an open question, and an answer that explains every step. It is made for testing and learning the rules of tabletop games. It belongs to no game and no application. Version 0.1.0, working draft.

- [`SPECIFICATION.md`](SPECIFICATION.md): what every section means
- [`schemas/0.1.0/`](schemas/0.1.0): the JSON Schemas for questions and for bindings, which say where outside records are
- [`examples/`](examples): five questions for fifth edition (2024) and two for invented games
- [`tests/cases.json`](tests/cases.json): small changes to the examples, each with the finding it must give
- [`CHANGELOG.md`](CHANGELOG.md) and [`NOTICE.md`](NOTICE.md)

To check a question:

```
pip install "jsonschema[format]"
python scripts/validate.py examples/harbor-gate.json
python scripts/validate.py --bindings examples/bindings.json examples/steel-at-the-gate.json
python scripts/validate.py --self-test
```

The last command checks the examples and the test cases. GitHub runs it on every pull request and on every change to `main`. The validator checks structure, arithmetic and links. It does not know the rules of any game, so it cannot say whether a ruling is right.

## Examples

| Question | Shows |
| --- | --- |
| [`harbor-gate`](examples/harbor-gate.json) | An invented board game. No dice, numbers or outside records |
| [`stuck-gate`](examples/stuck-gate.json) | An ability check that exactly meets its DC, with numbers from a character record |
| [`steel-at-the-gate`](examples/steel-at-the-gate.json) | Advantage, a reroll, an Armor Class that differs from the record, and damage |
| [`fire-in-the-archive`](examples/fire-in-the-archive.json) | One damage roll for two creatures, a saving throw, Resistance and rounding |
| [`past-the-ogre`](examples/past-the-ogre.json) | Opportunity Attacks: a ruling about reach and Reactions, without arithmetic |
| [`leaning-bookcase`](examples/leaning-bookcase.json) | A question the GM decides |
| [`heron-and-the-tide`](examples/heron-and-the-tide.json) | An invented game with symbol dice, another kind of record, and two ways to work out a number |

## Related projects

[Open Character JSON](https://github.com/bmlindsey/open-character-json-5e-2024) describes fifth-edition (2024) characters. A question can take numbers from its records, but this format does not depend on it.

Licensed under the [MIT License](LICENSE). This is an independent, unofficial project. It is compatible with fifth edition.
