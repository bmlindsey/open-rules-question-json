# Open Rules Question JSON for 5e (2024)

A free, open file format for sharing practice questions about the fifth edition (2024) rules.

Each file holds one question:

- **a situation** at the table
- **an open question** about it
- **an answer** that explains each step and tells you where to find the rule in the book

The format works with any app or website. It does not copy the rules, so you still need the books to read them.

This is version 0.1.0. It is a draft, so details may change.

## What a question looks like

This is a complete question, [`archive-door.json`](examples/archive-door.json):

```json
{
  "format": "orqjson",
  "schemaVersion": "0.1.0",
  "ruleset": "5e-2024",
  "id": "1001",
  "revision": 1,
  "title": "The archive door",
  "scenario": "Brin has the right key for the archive door. The lock works, nobody objects, and nothing is in the way. Brin's player reaches for a d20.",
  "prompt": "How should the DM resolve opening the door?",
  "answer": {
    "ruling": "The door opens without a roll.",
    "explanations": [
      {
        "id": "no-doubt",
        "text": "The DM calls for an ability check when an outcome is uncertain. Brin has the right key, the lock works and nothing interferes, so there is nothing to roll for.",
        "citations": [{"id": "check", "role": "governing", "book": "phb-2024", "chapter": "Rules Glossary", "heading": "Ability Check", "page": 360}]
      }
    ]
  }
}
```

A question can also include dice rolls, distances, conditions and the math behind the answer. An app can use these to show where each number came from.

## Examples

Start with the first two. The others each show something more.

| Question | What it shows |
| --- | --- |
| [The archive door](examples/archive-door.json) | The simplest question: only text and one page reference |
| [The stuck gate](examples/stuck-gate.json) | An ability check that exactly meets its DC, with numbers from a character sheet |
| [Steel at the gate](examples/steel-at-the-gate.json) | Advantage, a reroll, a changed Armor Class, and damage |
| [Fire in the archive](examples/fire-in-the-archive.json) | One damage roll for two creatures, with saving throws, Resistance and rounding |
| [Past the ogre](examples/past-the-ogre.json) | Opportunity Attacks: who can make one, with no math |
| [The leaning bookcase](examples/leaning-bookcase.json) | A question that the DM decides |
| [The borrowed Shield](examples/borrowed-shield.json) | Working out a new Armor Class before using it |
| [The wet ledge](examples/wet-ledge.json) | Advantage and Disadvantage that cancel each other |
| [Held fast](examples/held-fast.json) | How the Grappled condition changes two attacks |
| [Over the stream](examples/over-the-stream.json) | Thrown weapon range, an attack and its damage |

## Write your own

1. Copy [`archive-door.json`](examples/archive-door.json) and give it a new `id`.
2. Replace the title, situation, question and answer with your own.
3. Say which book, heading and page each rule is on.
4. Check the file, as described below.

The [format guide](SPECIFICATION.md) explains every part of a question.

## Check a question

The checker finds missing parts, math mistakes and broken links between parts of a file. It does not know the rules, so it cannot tell you whether an answer is right.

You need [Python](https://www.python.org/downloads/) and a copy of this repository. To get a copy, choose **Code**, then **Download ZIP**, and unzip it. Open a terminal in that folder and install the one package that the checker needs:

```
pip install "jsonschema[format]"
```

Then give the checker your file:

```
python scripts/validate.py examples/archive-door.json
```

A line that starts with `ok` means that no errors were found. A line that starts with `FAIL` is followed by what is wrong and where.

Some questions take numbers from other files, such as a character sheet. A second file, called a bindings file, says where those files are. Add it to check those numbers too:

```
python scripts/validate.py --bindings examples/bindings.json examples/steel-at-the-gate.json
```

To see only what a player may see before the answer:

```
python scripts/validate.py --learner-view examples/archive-door.json
```

`python scripts/validate.py --help` lists every option.

## What is in this repository

| File or folder | What it is |
| --- | --- |
| [`SPECIFICATION.md`](SPECIFICATION.md) | The full guide to the format |
| [`examples/`](examples) | Ten sample questions, and the files they use |
| [`schemas/0.1.0/`](schemas/0.1.0) | The format's structure in JSON Schema, for editors and apps |
| [`scripts/`](scripts) | The checker, and a tool that compares this format with the two related ones |
| [`tests/`](tests) | Sample mistakes that show what the checker finds |
| [`CHANGELOG.md`](CHANGELOG.md) | What each version contains |
| [`NOTICE.md`](NOTICE.md) | Credits |

## Related formats

These two formats work with this one, but you do not need them:

- [Open Character JSON](https://github.com/bmlindsey/open-character-json-5e-2024) is for characters. A question can use numbers from a character file.
- [Open Rules Reference JSON](https://github.com/bmlindsey/open-rules-reference-json-5e-2024) lists where each rule is printed. A question can link to an entry in that list.

## License

You may use, change and share this project under the [MIT License](LICENSE). It is an independent, unofficial project that is compatible with fifth edition. See [`NOTICE.md`](NOTICE.md) for credits.
