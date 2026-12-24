# Open Rules Question JSON Specification

Version 0.1.0, working draft, 24 December 2026

Open Rules Question JSON is a file format for one worked rules question: a situation at the table, an open question about it, and an answer that explains every step. A simple reader can show the question and the answer as text. A teaching tool can also show where each number came from, which rule decided each step, and what a complete answer should include.

The format belongs to no application and to no game. Its first use is a question bank for fifth edition (2024 rules), and it works the same way for any other roleplaying game, board game or rulebook. Nothing in the schema or the validator knows what an ability score or a d20 is.

- Structure is defined by [`question.schema.json`](schemas/0.1.0/question.schema.json) and [`bindings.schema.json`](schemas/0.1.0/bindings.schema.json) (JSON Schema Draft 2020-12), where every field has a description.
- Meaning is defined by this document. If the two conflict, that is a defect in one of them.
- Complete questions are in [`examples/`](examples).

**Must**, **should** and **may** mark requirements, recommendations and permissions.

The format does not execute rules, simulate combat, draw maps, grade answers or track learners. It records reasoning that a person has already done.

## 1. A question at a glance

| Section | Required | What it holds | Seen before the answer |
| --- | --- | --- | --- |
| `$schema` | | Location of the schema, for editors | |
| `format`, `schemaVersion` | yes | `open-rules-question-json` and `0.1.0` | yes |
| `id`, `revision` | yes | Which question this is, and which correction of it | yes |
| `title` | yes | A short title that gives nothing away | yes |
| `context` | | Game, edition, variant and language | yes |
| `rights` | | License, authors and credit | yes |
| `scenario`, `prompt` | yes | The situation, and the open question | yes |
| `participants` | | Everyone and everything involved | yes |
| `materials` | | Other outside records the learner may use | yes |
| `facts` | | Known circumstances, as data | yes |
| `overrides` | | Values that differ from an outside record here | yes |
| `rolls` | | Dice already rolled | yes |
| `metadata` | | Learning objective, and links to topics | no |
| `answer` | yes | Ruling, explanation, outcomes, key points | no |
| `extensions` | | Application data | no |

The smallest useful question has only the required fields. See [`harbor-gate.json`](examples/harbor-gate.json) for one without dice or outside records.

## 2. Principles

**What the learner sees must be enough.** Every fact of the case that the answer depends on must be in the fields marked "yes" above, or in the records they refer to. General knowledge of the rules may be expected.

**What the learner sees must not give the answer away.** A fact is something known in the situation, never a conclusion to be reached. Which die counts, whether an attack hits and which exception applies all belong in the answer. A value that the learner is meant to work out must not appear as a fact or an override. `--learner-view` prints exactly what may be shown.

**Each kind of information has one authority.**

| Information | Authority |
| --- | --- |
| A recorded value, such as a character's Armor Class | The outside record. This is the baseline |
| A value that differs in this situation | An override. This is the effective value |
| Random results | `rolls` |
| Numbers worked out | Calculations |
| Why a rule applies | Explanation blocks |
| The result | The written `ruling`, with which structured outcomes must agree |

If two of them disagree, the question is defective. A reader should report it and must not silently pick one.

**Absent means "not stated".** It never means zero, false or none. There are no default values, and `null` is not used.

**Text is plain text.** A reader must not treat it as HTML or code.

## 3. Identity

| Kind | Form | Used for |
| --- | --- | --- |
| Record id | 1 to 200 characters: letters, digits and `. _ : ~ / -`, starting with a letter or digit | Questions and outside records |
| Local id | 1 to 100 characters: letters, digits and `. _ -`, starting with a letter or digit | Parts of one question, and collection names |
| Vocabulary word | `prefix:word` in lowercase, such as `5e-2024:movement` or `2d20:momentum` | Kinds of fact and outcome, and any added word |

- **Every id is text**, including one that looks like a number. `"1042"`, `"01042"` and the number `1042` are three different things, and only the first two are valid ids. Nothing is ever converted.
- Ids are case-sensitive and compared character by character. Only plain ASCII is allowed, so no Unicode normalization is needed.
- Letters are A to Z in either case. Vocabulary words use lowercase letters, digits, and single hyphens between them. The prefix may also use dots, and may start with a digit.
- A question keeps its `id` through every correction, and `revision` goes up by one. A different exercise needs a new id, and a retired id must not be used again.
- Local ids are unique within their own kind: two facts cannot share one, but a fact and a roll can. Calculation ids are unique across the whole question. Results are unique within their roll.
- An id is not a file name. Bindings say where a record is.

**Your own words.** `kind` on a participant, `status` on an outcome, `role` on a citation and `basis` in an adjudication have standard words. Each also accepts a vocabulary word. A reader that does not know a word should show the label beside it.

## 4. Outside records

A question can use records in other files: characters, creatures, cards, rules references, topics. It names one with a reference:

```json
{ "collection": "characters", "id": "3b0e4d52-6c1f-4a7e-9d38-51f2a86c7e10" }
```

`collection` is a name that the bindings explain (section 10). `id` is opaque: the format reads nothing into it, even when it follows some other project's naming.

A single value inside a record is found with a [JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901), such as `/statistics/armorClass/value`. It must lead to a number, text or true/false. Positions in a list are written `0`, `1`, `2`, without leading zeros.

### Checking that a pointer still means the same thing

A position in a list is fragile. If a character's attacks are reordered, `/statistics/attacks/0/attackBonus/value` silently becomes the bonus of another weapon, and the number may even be the same. An `assert` guards against that:

```json
{
  "type": "record",
  "participantId": "oda",
  "pointer": "/statistics/attacks/0/attackBonus/value",
  "assert": { "pointer": "/statistics/attacks/0/key", "value": "greatsword" }
}
```

Both pointers start at the root of the same record. Prefer a stable key or id to a display name. A failed assert is an error, and must never be repaired silently. A pointer through a list without an assert gives a warning. An assert adds to exact versions and checksums and does not replace them.

## 5. The situation

### `participants`

Anyone or anything the situation involves. `kind` is `character`, `creature`, `companion`, `object`, `location`, `area`, `hazard`, `group`, `player` or a word of your own. `count` says how many members a `group` has.

`record` is optional. An ogre that matters only for its reach needs a fact, not a stat block. Two participants may share one record, such as two identical guards.

### `facts`

```json
{ "id": "ogre-distance", "kind": "5e-2024:distance", "label": "Distance from the ogre", "value": 5, "unit": "foot", "subject": "ogre", "object": "scout" }
```

- `label` must make sense to a reader that does not know the `kind`.
- `value` is a number, text, true/false, or a reference to an outside record.
- `subject` is the participant the fact is about. `object` is a second one, for distance, cover, sight, grappling, fear, ownership and so on. The vocabulary that defines the `kind` must say which way round it goes. **A relationship is never assumed to hold in reverse.**
- `qualifiers` add details in the same vocabulary, such as a damage type.

**Timing.** There is no timeline. State what matters as facts: whose turn it is, whether a Reaction is used, whether an effect is still active, whether a choice comes before or after a roll. The order of the explanation blocks then shows the order of the reasoning.

### `overrides`

A value given to the learner that replaces a recorded one in this situation:

```json
{
  "id": "guard-ac",
  "participantId": "guard",
  "target": { "pointer": "/statistics/armorClass/value" },
  "baseline": 16,
  "effective": 18,
  "reason": "The guard has taken up a Shield.",
  "factIds": ["shield"]
}
```

- The target is in the participant's own record, unless `ref` names another. A participant without a record needs a fact instead.
- `baseline` must equal the recorded value. It is left out only when the record has no such value, as with a Fly Speed that a spell gives. An override therefore never hides a record that has changed.
- One value can be overridden once for each participant. Combine the reasons into one override.
- **An override changes only the value it names.** Overriding a Dexterity modifier does not change an Armor Class that was worked out from it.
- It never changes the record.
- An override is given information. When the learner should work out the new value, leave the override out, state the cause as a fact, and put the result in a calculation.

A calculation in the answer can show how the effective value comes about, by naming the override in `derivesOverride`. The link points that way so that nothing the learner sees refers to the answer.

### `rolls`

```json
{
  "id": "attack",
  "purpose": "Attack roll",
  "participantId": "oda",
  "die": { "kind": "integer", "sides": 20 },
  "results": [{ "id": "1", "value": 4 }, { "id": "2", "value": 7 }]
}
```

One roll holds any number of dice of the same kind. Each result has an id, so that it can be replaced or left out later. A reroll is a roll of its own, and the first result stays where it is.

A die is `integer`, numbered from 1 to `sides`, or `faces`, with a list of the numbers or symbols it can show.

**Dice must not give the answer away.** Their presence says nothing about whether they are used. `purpose` must be neutral: "Damage dice, if needed" and not "Damage of the successful attack". The validator warns about some suspicious words, and a person still has to check.

## 6. The answer

`ruling` gives the result and the decisive reason in a sentence or two. `explanation` gives the full reasoning in teaching order. Both are required, and both must make sense to someone who sees only the text.

### Explanation blocks

Each block has an `id`, a `title` and a `text`. It may also have:

- `basis`: what this step relies on, as ids of facts, overrides, rolls, calculations and earlier blocks, and references to outside records
- `references`: the rules that support it (section 8)
- `calculations`: arithmetic done in this step (section 7)
- `bullets` and `quotes`

This makes a ruling traceable even when it has no numbers. In [`past-the-ogre.json`](examples/past-the-ogre.json), the fact that the ogre has used its Reaction leads to a block, and the block leads to the outcome that it cannot attack.

A block may refer only to earlier blocks, and to calculations in the same or an earlier block. Reasoning can therefore never go in a circle.

### `outcomes`

The consequences of the ruling, as data. They are optional. Each needs a `status`, an `effect` or both.

`status` separates what is allowed from what happens:

| `status` | Meaning |
| --- | --- |
| `permitted`, `prohibited` | Whether the rules allow it |
| `available` | It may be done, and need not be |
| `attempted` | It was tried |
| `succeeded`, `failed` | How the attempt went |

`effect` separates a value from a change:

| `type` | Example |
| --- | --- |
| `value` | Speed is 25 feet |
| `change` | Hit Points go down by 10, from 22 to 12. One level 2 slot is spent |
| `applied` | A condition starts. An item is gained |
| `removed` | Concentration ends. An item is lost |

A transfer is a `removed` outcome for one participant and an `applied` outcome for the other. An effect describes the ruling. It is not an instruction to change any record.

When an effect names a `calculationId`, its number must equal that result. For a `change`, the size must be equal, since the calculation gives 10 damage and the change is -10.

**Conditional outcomes.** `condition` says when an outcome holds, in words. Its `state` is:

- `met`: true here, so this outcome is part of the ruling
- `not-met`: false here. The outcome describes the other branch
- `open`: the scenario does not settle it, such as whether a creature uses its Reaction

An outcome without a condition is part of the ruling. If `condition` names a comparison, its result must fit the `state`.

### `adjudication`

What settles the ruling. It can stand on the whole answer and on single outcomes.

| `basis` | Meaning | Also needs |
| --- | --- | --- |
| `rules` | A rule determines it | |
| `adjudicator-decided` | The person running the game has decided, and the scenario says so | `factIds` |
| `adjudicator-open` | That person still has to decide | `explanation` and `alternatives` |
| `player-choice` | It depends on what a player chooses | `factIds` or `alternatives` |

A choice the answer depends on must be established by the scenario, or the valid alternatives must be explained. `adjudicator-open` is for real discretion. It must not be used to cover for a scenario that left something out.

### `keyPoints`

What a complete answer includes, so that learners can check their own. Each point names the blocks that explain it. Key points are not a scoring scheme. The format has no points, grades or answer choices, and an application decides how to use them.

### Other fields

`commonMistakes` and `notes` are lists of text. `counterfactuals` say how the answer would differ if one thing changed. They add to the explanation and do not replace any part of it.

## 7. Calculations

A calculation describes arithmetic that has already been done, in a form a tool can check. It is never a formula to run. A reader may show `result` and ignore the rest.

Every calculation has an `id`, a `label`, a `method`, a `result` and a `use`:

- `applied`: the ruling depends on it
- `alternative`: another method or another branch, shown for comparison

An applied calculation must not use an alternative one, except that a `selection` may list alternatives it does not pick. This shows which of two Armor Class calculations was used, for example.

`expression` and `explanation` are optional. A tool can build a readable expression from the steps. The block must still explain why the calculation applies.

### Inputs

Every input is written with its value and its source, and the two must match:

| `source.type` | The value comes from |
| --- | --- |
| `die` | One result in `rolls` |
| `fact` | A fact |
| `record` | An outside record: the baseline |
| `override` | The effective value of an override |
| `calculation` | An earlier calculation |
| `constant` | A number or word fixed by a rule, with a `reason` and, if possible, a `reference` |

A `record` source names a `participantId`, or a `ref` when the record belongs to no participant. If an override replaces that value, the calculation must use the override, or say `"baseline": true` to show that the recorded value is meant. The validator also warns when a calculation uses an override together with its baseline or with a fact the override already includes, because the change may then be counted twice.

A constant must not stand in for a value that exists as a roll, fact or record.

### `arithmetic`

Steps run from first to last. The first, and only the first, is `start`.

| Operation | Effect on the total |
| --- | --- |
| `start` | Begin with this number |
| `add`, `subtract`, `multiply`, `divide` | Ordinary arithmetic. Dividing by 0 is an error |
| `at-least` | Raise it to this number if it is lower. `at-least 0` turns -2 into 0 |
| `at-most` | Lower it to this number if it is higher. `at-most 20` turns 25 into 20 |
| `set` | Replace it |

`round` applies after the step it is on, and there is no rounding without it:

```json
{ "direction": "down", "multipleOf": 1 }
```

`down` is toward negative infinity and `up` toward positive infinity, so -1.5 rounds down to -2 and up to -1. `multipleOf` is 1 for whole numbers, 5 for steps of five, 0.1 for tenths. It is always written, because not every game rounds to whole numbers. To round to the nearest whole number with halves going up, add 0.5 and round down.

### `dice`

Works on results from `rolls`, in this order:

1. `pool` names the dice to begin with: whole rolls, or single results.
2. `replace` swaps a die for another, such as a reroll. Each swap has a `reason`, and they apply in order.
3. `exclude` leaves dice out, or `select` names the only ones that count.
4. `aggregate` combines what is left: `sum`, `highest`, `lowest`, or `single` when exactly one die remains.

A die can count only once. Advantage with one die rerolled is a pool of two dice, one replacement, and `highest`. See [`steel-at-the-gate.json`](examples/steel-at-the-gate.json).

### `comparison`

`left`, `operator` and `right`, with a result of true or false. The operators are `eq`, `ne`, `lt`, `le`, `gt` and `ge`. Words and true/false values can be compared with `eq` and `ne` only. The comparison shows that 16 ≥ 16 is true. The block says why that means success.

### `selection`

Picks one of several `candidates`, at `selectedIndex`, counted from 0. The `criterion` is `highest`, `lowest`, or `specified` when a rule or a choice decides, which then needs a `reason`. Use it for alternative ways to work something out.

### Several parts

Damage of several types is one calculation for each type, with a `qualifiers` entry that names the type, its own rounding, and a last calculation that adds them up. In this way, Resistance to one type never touches the others.

### Exact numbers

Numbers are read as the exact decimals written, and calculations use exact fractions. 0.1 + 0.2 is 0.3. Results are never compared "approximately". A result that does not end, such as 10 ÷ 3, must be rounded in a step. Numbers written in a question must lie between -9007199254740991 and 9007199254740991. A checker may set limits on size and precision, and must report a number beyond them as unsupported.

### Units

A `unit` is a label on a number, such as `foot`. The format defines no units. Values that are added, compared or chosen between must have the same label when both have one. Multiplying or dividing by a number that has a unit gives a new unit, which the author states on the result. That is how a conversion is written. A tool that has definitions of units, for example from a profile, may check more.

## 8. Sources and quotations

A citation supports the reasoning:

```json
{ "ref": { "collection": "rules", "id": "srd-5.2:rule/reaction" }, "entry": "main", "role": "governing" }
```

- `ref` names a record in a rules reference. `entry` names one citation entry inside it, by its id, when the rule is printed in several places.
- `source` holds the title of a book when there is no such record, and then `locator` must say where to look.
- `locator` is free text for a person to read.
- `role` is `governing`, `exception`, `supporting` or a word of your own.

**A citation never gives permission to quote.** A quotation has its own `text`, exact `reference`, `rightsBasis` and, where needed, `rights`. A checker cannot tell whether the words, the place or the permission are right.

## 9. Links, rights and extensions

### `metadata`

`links` connect the question to outside records for search, practice and coverage. Each has a `ref` and a `role`. The roles come from the profile, such as `practice-topic`. One record may appear in several roles, but not twice in the same one.

A link says what the question is about. A citation says why a step is right. Neither may be worked out from the other.

### `rights`

`license` is an [SPDX identifier](https://spdx.org/licenses/) or a name. `authors`, `copyright`, `attribution` and `url` give credit. A question that is published on its own must carry the license and credit it needs, even when its collection also states them.

These rules decide which terms apply:

1. A quotation, an outside record and a question each have their own terms. None of them covers another.
2. The most specific statement wins: `rights` on the question before `questionRights` in the bindings, and `rights` on a file before those of its collection.
3. A general statement is only a default. It never loosens a specific one.

### `extensions`

Application data, under a reverse-DNS name the application controls, such as `com.example.app`. An extension must not change the meaning of any field or hold anything needed to solve the question. An application that saves a question must keep extensions it does not understand, or say what was lost. Extensions are hidden from learners by default.

## 10. Bindings

A bindings file says exactly which files the collections are. It has its own format name and version.

```json
{
  "format": "open-rules-question-bindings",
  "schemaVersion": "0.1.0",
  "collections": {
    "cards": {
      "format": "lantern-fleet-cards",
      "formatVersion": "2",
      "records": { "type": "single-file", "path": "data/ship-cards.json", "sha256": "…", "pointer": "/cards" }
    }
  }
}
```

`records` has two forms:

| `type` | How a record is found |
| --- | --- |
| `single-file` | `pointer` leads to a list or a map in one file. In a map, the member name is the id. For a list, `idPointer` says where each record keeps its id |
| `files` | `files` lists every record id with its own path and checksum. With an `idPointer`, the id in each file is checked too |

- Paths start from the dataset root, which is the folder of the bindings file unless a tool is told otherwise. They use forward slashes and must not leave the root, not even through a symbolic link.
- `sha256` is the checksum of the exact bytes. A file that differs is not used. Git can change line endings, so a repository of bound files should turn that off.
- `formatVersion` is an exact version, never "latest". A tool must not fetch anything by itself.
- `citationEntries` says where a rules reference keeps its citation entries, so that `entry` can be checked.
- A larger manifest may contain this object unchanged or point to the file. It should not repeat the same bindings in another form.

**When a record changes**, its checksum fails until the file is bound again. Then every question that uses it must be reviewed, also when the validator finds nothing wrong. `--dependencies` lists what a question uses.

## 11. Conformance

There are three checks:

1. **Structure.** Does the file pass the JSON Schema?
2. **Consistency.** Does it pass the rules below, which a schema cannot check?
3. **Resolution.** Do all links to outside records lead to exactly what the question says?

A checker must report each one, and must say "not evaluated" when it did not check something. It must never repair a file. Whether the ruling is right, the citations are accurate and the scenario is sufficient takes a person who solves the question without seeing the answer.

A consistent question meets all of these:

1. It is valid JSON. No object repeats a member name.
2. Every id is unique within its kind, and every local id that is referred to exists.
3. Blocks refer only to earlier blocks, and calculations are used only after they appear.
4. Every die result is one that the die can show.
5. Only a number has a unit, and units agree as section 7 says.
6. Every input equals its source, and every calculation gives its `result`. A number, a text and true/false are never equal to each other.
7. No applied calculation, and no outcome that is part of the ruling, relies on an alternative calculation.
8. Conditions, effects and changes agree with the calculations they name.
9. A value is overridden at most once for each participant, the effective value differs from the baseline, and no calculation reads an overridden value without saying `baseline`.
10. A calculation with `derivesOverride` gives the effective value and does not use that override.
11. No citation is listed twice in one place, and no record twice in the same role.
12. A quotation has an `entry` or a `locator`.

A fully resolved question also meets these:

1. Every collection is bound, every file has the stated checksum, and every id leads to exactly one record.
2. Every pointer leads to a single value that equals the one in the question, and every assert holds.
3. Every override states the recorded baseline if there is one.
4. Every `entry` exists.
5. No participant, material or input is itself a question in this format.

**Warnings** mark what is probably a mistake: a revealing word in the purpose of a roll, a change that may be counted twice, and a pointer through a list without an assert.

`python scripts/validate.py` makes these checks. Its messages end in a code, such as `[wrong-target]`, that tools can rely on.

## 12. Profiles

A profile is a separate document, and perhaps a separate checker, for one collection of questions. It may define a vocabulary, require optional fields, limit collections and add checks. It must not change the meaning of a field or accept a question that fails this specification.

### What a profile for fifth edition (2024) should settle

The following belongs to the profile and not to this format. The words with `5e-2024:` in the examples are illustrations, not a finished vocabulary.

- **Vocabulary.** The kinds of fact and outcome, with the type of value, the unit, and which participant is `subject` and which is `object`. It should cover distance, reach, cover, sight, conditions, actions, movement, resources and timing.
- **Character records.** Saved play state in a character file, such as `state` in Open Character JSON, is ignored. The question states what differs, as facts or overrides.
- **Asserts.** Required wherever a pointer goes through a list whose entries have an identity.
- **Links.** Roles such as `practice-topic`, `practice-application` and `option-used`.
- **Citations.** Which reference collection is used, and that its locations and any quotation rights have been verified.
- **Required fields.** For example a learning objective, `adjudication`, and `blockIds` on outcomes.
- **Discretion.** How to tell a real decision of the GM from a scenario that is missing a fact.
- **Units.** Their exact labels.

## 13. Versions

The specification uses Semantic Versioning. A released version never changes, and neither does the address of its schema. Version 0.1.0 is not released yet, so its schema may still change.

| Change | From 1.0.0 onward | During 0.x |
| --- | --- | --- |
| Patch | Corrections only | Corrections only |
| Minor | New optional fields only | May break questions, with migration notes |
| Major | May break questions, with migration notes | |

Each schema accepts only its own exact `schemaVersion`. The version of the format, the `revision` of a question and the version of a collection are independent of each other.

## 14. What may be published

This section describes the project's policy. It is not legal advice.

This project publishes the specification, schemas, tools and original examples under the [MIT License](LICENSE). The examples contain no rules text. They use some names of game concepts from SRD 5.2.1, as credited in [`NOTICE.md`](NOTICE.md). Their rules index is invented, and its locations have not been checked against any book.

The license of the format says nothing about the questions people write with it, or about the books they cite.
