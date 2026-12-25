# Open Rules Question JSON Specification for 5e (2024)

Version 0.1.0, working draft, 25 December 2026

Open Rules Question JSON (ORQJSON) is a file format for one worked rules question for fifth edition (2024): a situation at the table, an open question about it, and an answer that explains every step and says where the rules are printed. A simple reader can show the question and the answer as text. A teaching tool can also show where each number came from and which rule decided each step.

The format does not reproduce the rules. A question cites a book, a heading and a page. It does not execute rules, simulate combat, draw maps, grade answers or track learners either. It records reasoning that a person has already done.

- Structure is defined by [`question.schema.json`](schemas/0.1.0/question.schema.json) and [`bindings.schema.json`](schemas/0.1.0/bindings.schema.json) (JSON Schema Draft 2020-12), where every field has a description.
- Meaning is defined by this document. If the two conflict, that is a defect in one of them.
- Complete questions are in [`examples/`](examples).

**Must**, **should** and **may** mark requirements, recommendations and permissions.

## 1. A question at a glance

One file holds one question.

| Section | Required | What it holds | Seen before the answer |
| --- | --- | --- | --- |
| `$schema` | | Location of the schema, for editors | |
| `format`, `schemaVersion`, `ruleset` | yes | `orqjson`, `0.1.0` and `5e-2024` | yes |
| `id`, `revision` | yes | Which question this is, and which correction of it | yes |
| `title` | yes | A short title that gives nothing away | yes |
| `scenario`, `prompt` | yes | The situation, and the open question | yes |
| `participants` | | Everyone and everything involved | yes |
| `materials` | | Passages and records the learner may look up | yes |
| `facts` | | Known circumstances, as data | yes |
| `rolls` | | Dice already rolled | yes |
| `overrides` | | Values that differ from a record in this situation | yes |
| `learningObjective`, `classifications` | | What the question practices | no |
| `answer` | yes | Ruling, explanations, calculations, outcomes | no |
| `license`, `authors`, `attribution`, `copyright`, `sourceUrl` | | Terms and credit | yes |
| `extensions` | | Application data | no |

**The smallest question** has the required fields, and an answer with a `ruling` and at least one explanation that cites a rule. [`archive-door.json`](examples/archive-door.json) is one. Everything else can be added later, so a question written as plain text can be converted first and enriched afterwards.

## 2. Principles

**What the learner sees must be enough.** Every fact of the case that the answer depends on must be in the fields marked "yes" above, or in the records and passages they name. General knowledge of the rules may be expected.

**What the learner sees must not give the answer away.** A fact is something known in the situation, never a conclusion to be reached. Which die counts, whether an attack hits and which exception applies all belong in the answer. `--learner-view` prints exactly what may be shown.

**The text must stand on its own.** Facts, calculations and outcomes repeat parts of the text as data. They never replace the scenario, the ruling or the explanation.

**Disagreement is a defect.** If the text, a fact, a calculation and an outcome do not say the same thing, a reader should report it and must not silently pick one.

**Absent means "not stated".** It never means zero, false or none, and `null` is not used. The two exceptions are `use` on a calculation and `branch` on an outcome, whose meaning when absent is given below.

**Text is plain text.** A reader must not treat it as HTML or code.

## 3. Ids and words

| Kind | Form | Used for |
| --- | --- | --- |
| Id | 1 to 100 characters: letters, digits and `. _ -`, starting with a letter or digit | Questions, parts of a question, and collection names |
| Record id | 1 to 200 characters without spaces, exactly as the record writes it | Outside records |
| Added word | `prefix:word` in lowercase, such as `my-setting:condition/moonstruck` | Homebrew and other publishers |

- **Every id is text**, including one that looks like a number. `"1042"` and `"01042"` are two different ids, and the number `1042` is not a valid one. Nothing is ever converted.
- Ids are case-sensitive and compared character by character.
- A question keeps its `id` through every correction, and `revision` goes up by one. A different exercise needs a new id, and a retired id must not be used again.
- Ids are unique within their own kind: two facts cannot share one, but a fact and a roll can. Calculations are unique across the whole question, and so are overrides, wherever they stand. Dice are unique within their roll, and citations and quotations within their explanation.

The lists of 5e words in this document are closed, so that a misspelled word is an error. Where the schema allows it, an added word can stand in for something the lists do not have. A reader that does not know an added word should show the text beside it.

**The same thing in the other formats.** OCJSON and ORRJSON name things by content id, and this format uses the last part of that id as its word:

| Here | Content id |
| --- | --- |
| A condition, such as `prone` | `srd-5.2:condition/prone` |
| A damage type, such as `fire` | `srd-5.2:damage-type/fire` |
| A skill, such as `sleight-of-hand` | `srd-5.2:skill/sleight-of-hand` |

A condition, damage type or skill is therefore never written as an added word with the prefix `srd-5.2`. The abilities have the same names in OCJSON.

## 4. Outside records

A question can use records in other files, such as characters in [Open Character JSON](https://github.com/bmlindsey/open-character-json-5e-2024) (OCJSON), creatures, a rules reference in [Open Rules Reference JSON](https://github.com/bmlindsey/open-rules-reference-json-5e-2024) (ORRJSON) or a list of topics. It never has to. It names a record with a reference:

```json
{ "collection": "characters", "id": "6c1de0a4-52a5-4c0e-9a55-0d4c1c1a7e01" }
```

`collection` is a name that the bindings explain (section 11). Nothing may be read into an `id`.

A single value inside a record is found with a [JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901), such as `/statistics/armorClass/value`. It must lead to a number, text or true/false.

### Checking that a pointer still means the same thing

If a character's attacks are reordered, `/statistics/attacks/0/attackBonus/value` silently becomes the bonus of another weapon, and the number may even be the same. `assertions` guard against that:

```json
{
  "type": "record",
  "participant": "oda",
  "pointer": "/statistics/attacks/0/attackBonus/value",
  "assertions": [{ "pointer": "/statistics/attacks/0/item", "equals": "greatsword" }],
  "basis": "baseline"
}
```

All the pointers start at the same root. Prefer a stable key to a display name. A failed assertion is an error and must never be repaired silently.

A pointer can pass through more than one list, and each place needs its own assertion. `/statistics/attacks/0/damage/0/bonus/value` depends on which attack comes first and on which damage comes first, so it needs two:

```json
"assertions": [
  { "pointer": "/statistics/attacks/0/item", "equals": "greatsword" },
  { "pointer": "/statistics/attacks/0/damage/0/dice", "equals": "2d6" }
]
```

An assertion speaks only for the innermost list entry that it lies in. A place without one gives a warning. When the entries of a list have no key, assert something else that tells them apart, such as the dice.

## 5. The situation

### `participants`

`kind` is `character`, `creature`, `object`, `location`, `area`, `hazard`, `group` or `other`. `memberCount` says how many members a `group` has.

`record` is optional. An ogre that matters only for its reach needs a fact, not a stat block. When the participant is only part of a record, such as a companion inside a character, `pointer` leads to it. Every pointer that is used for the participant then starts there. The `assertions` beside it start at the root of the record.

Saved play state in a record, such as `state` in Open Character JSON, is ignored. The question must state what applies now.

### `materials`

Something the learner may look up before answering: a passage in a book, described as in section 7, or an outside record. It must not point to the rule that is the answer.

### `facts`

```json
{ "id": "ogre-distance", "kind": "distance", "subject": "ogre", "object": "scout", "value": 5, "unit": "ft" }
```

`subject` is the participant the fact is about, and `object` is a second one. **A relationship is never assumed to hold in reverse.** `key` says which one is meant when a kind needs it. `when` limits a fact to a moment, and `note` adds context.

| `kind` | Value | Unit | Also needed |
| --- | --- | --- | --- |
| `distance` | Distance between the two, 0 or more | `ft` | `subject`, `object` |
| `cover` | `none`, `half`, `three-quarters` or `total`: what `subject` has against `object` | | `subject`, `object` |
| `visibility` | True if `subject` can see `object` | | `subject`, `object` |
| `grappled-by`, `frightened-of` | True if `object` is the cause for `subject` | | `subject`, `object` |
| `condition` | One of the 15 conditions. `object` may name the source | | `subject` |
| `damage-resistance`, `damage-vulnerability`, `damage-immunity` | A damage type | | `subject` |
| `reaction-available`, `action-available`, `bonus-action-available`, `concentrating` | True or false | | `subject` |
| `current-hp`, `temporary-hp` | Whole number, 0 or more | `hp` | `subject` |
| `speed`, `movement-remaining` | 0 or more | `ft` | `subject` |
| `armor-class`, `spell-save-dc` | Whole number | | `subject` |
| `dc` | Whole number. `subject` may name what it is for | | |
| `level` | 1 or more. Usually up to 20 | | `subject` |
| `exhaustion-level` | 0 or more. Usually up to 6 | | `subject` |
| `proficiency-bonus` | 0 or more. Usually 2 to 9 | | `subject` |
| `ability-score` | 0 or more. Usually 1 to 30 | | `subject`, and the ability as `key` |
| `ability-modifier`, `save-bonus` | Whole number | | `subject`, and the ability as `key` |
| `skill-bonus` | Whole number | | `subject`, and the skill as `key` |
| `attack-bonus` | Whole number. `key` may name the weapon | | `subject` |
| `resource-remaining` | Whole number | | `subject`, and the resource as `key` |
| `quantity` | Any other number, such as an attack total or a weight | any | A name as `key` |
| `circumstance` | Anything best said in words: timing, choices, effects, shapes, light | | |

Abilities, skills, conditions and damage types are written in lowercase with hyphens, such as `sleight-of-hand`. A resource or weapon in `key` is written as in the character record. The units are `ft`, `mi`, `lb`, `hp`, `cp`, `sp`, `ep`, `gp`, `pp`, `round`, `minute`, `hour` and `day`.

**Homebrew.** An ability or skill that is not in the 2024 rules is an added word as `key`, written as in the character record: `my-setting:luck` for an ability and `my-setting:skill/seamanship` for a skill. A number outside the usual range is valid and gives a warning, because in most questions it is a typing mistake.

There is no timeline. State what matters: whose turn it is, whether a Reaction is left, whether a choice comes before or after a roll.

### `rolls`

A roll holds dice with the same number of `sides`, in the order rolled. Dice of another size are another roll. `label` must be neutral, such as "Damage dice, if needed". Dice may be supplied that turn out not to matter, and nothing on the learner's side may say so.

`purpose` sorts rolls into `d20-test`, `damage`, `healing`, `reroll` and `other`.

### `overrides`

A value **given to the learner** that replaces a recorded one in this situation:

```json
{
  "id": "guard-ac",
  "participant": "guard",
  "target": { "pointer": "/armorClass" },
  "baseline": 16,
  "value": 18,
  "reason": "The guard has taken up a Shield."
}
```

The record never changes. `baseline` is the recorded value and lets a checker notice when the record has changed. `factIds` name the facts that support the new value. A participant without a record has nothing to override, so use a fact.

When the learner is supposed to work the value out, the override belongs in the answer instead (section 6).

## 6. The answer

| Field | Required | What it holds |
| --- | --- | --- |
| `ruling` | yes | The result and the decisive reason, in a sentence or two |
| `explanations` | yes | The reasoning, in teaching order |
| `adjudication` | | Who or what settles the question |
| `replacedDice` | | Which die replaced which (section 8) |
| `overrides` | | Recorded values that the answer replaces |
| `outcomes` | | The consequences as data (section 9) |
| `keyPoints` | | What a complete answer includes, for self-checking |

**An explanation** has a `text`, and an optional `heading`. The text must say why a rule applies here, not only which number is added. `factIds`, `rollIds`, `participantIds`, `materialIds`, `overrideIds` and `calculationIds` say what it relies on. It can hold its own `citations`, `quotations` and `calculations`. An explanation may rely only on calculations that come before it or stand in it.

**`adjudication`** separates what the rules decide from what a person decides:

| `kind` | Meaning |
| --- | --- |
| `rules-determined` | The rules decide |
| `dm-choice-given` | The scenario supplies the DM's decision, such as a DC. The rest follows |
| `dm-discretion` | The DM still has to decide. `note` must give the reasonable choices and what follows |
| `player-choice` | A player decides |
| `mixed` | Some of each. `note` must say which part is which |

A scenario that leaves out a fact is incomplete. That is not DM discretion.

**`overrides` in the answer** hold values that the answer works out, such as a new Armor Class. They look like the ones in section 5 and also name the `calculationId` that gives the value, or the `explanationId` that establishes it. Such an override counts only after that step. See [`borrowed-shield.json`](examples/borrowed-shield.json).

**`keyPoints`** are short statements linked to explanations. They are not a scoring scheme.

## 7. Citations

A citation says where a rule is printed:

```json
{ "id": "grappled", "role": "governing", "book": "phb-2024", "chapter": "Rules Glossary", "heading": "Grappled [Condition]", "page": 367 }
```

- `book` is `phb-2024`, `dmg-2024`, `mm-2024`, `srd-5.2.1`, `basic-rules-2024` or an added word. It needs a `heading`.
- `heading` is written exactly as printed, including a tag in brackets.
- `entry` is the named part under the heading that holds the passage, such as a row of a table or a trait of a species. Use it when the heading covers several.
- `page` is the printed page, and `endPage` is the last one when the passage runs on. **Leave them out until someone has looked them up.** Never estimate one.
- `url` may lead to the same passage online. It does not replace the heading.
- `ref` names the rule in a rules reference, if there is one, and `citationId` names one of the printed locations listed there. A citation needs a `book`, a `ref` or both. If it has both, they must describe the same rule. The `book`, `chapter`, `heading`, `entry` and pages written beside a `citationId` must be the ones listed there. Letter case, spacing and the style of quotation marks may differ.
- `role` is `governing` for the rule that decides, `exception` for one that limits another, and `supporting` for background.

**A citation copies no text and gives no permission to quote.** A quotation holds the exact words, and its `citationId` names the citation in the same explanation that says where they are. Its `license` and `attribution` state the terms. A checker cannot tell whether the words, the place or the permission are right.

## 8. Calculations

A calculation is a finished piece of arithmetic that a tool can check. It is not a formula to run, and it knows nothing about the rules. Every input states its `value` and its `source`, and the two must agree.

| `source.type` | The value comes from |
| --- | --- |
| `roll` | One die (`resultId`), or the `sum`, `min` or `max` of a roll. `resultIds` picks some of its dice |
| `fact` | A fact |
| `record` | A recorded value of a participant, marked `"basis": "baseline"`, or of another record named by `ref` |
| `override` | The value of an override |
| `calculation` | The result of an earlier calculation |
| `constant` | A number that a rule fixes. `reason` says why, and `citationId` or `ruleRef` can say where |

| `method` | What it does |
| --- | --- |
| `arithmetic` | Applies `steps` from first to last. The first, and only the first, is `start` |
| `comparison` | Compares two numbers with `eq`, `ne`, `lt`, `le`, `gt` or `ge`. The result is true or false |
| `selection` | Picks one of several `candidates`: the `highest`, `lowest`, `first` or `last`, or a `specified` one that `explanation` gives the reason for |

**Steps** are `start`, `add`, `subtract`, `multiply`, `divide`, `at-least` (raise the total to this when it is lower), `at-most` (lower it to this when it is higher) and `set` (replace it). `round` makes the total a whole number after the step: `down` turns 13.5 into 13 and -1.5 into -2, and `up` turns them into 14 and -1. Nothing is rounded unless a step says so.

**Numbers are exact.** 0.1 + 0.2 is 0.3. Text, true/false and numbers never equal each other.

**Units** must match when values are added, subtracted or compared, if both have one. After multiplying or dividing by a value with a unit, only the author can name the new unit.

**Applied or alternative.** `"use": "alternative"` marks a calculation that is shown for comparison and not used in the ruling, such as the damage after a different save. Without `use`, a calculation is applied. The ruling must not depend on an alternative.

**Replaced dice.** When a feature such as Heroic Inspiration replaces a die, both dice stay in `rolls`, and the answer says what happened:

```json
"replacedDice": [
  {
    "die": { "rollId": "attack", "resultId": "d1" },
    "replacement": { "rollId": "reroll", "resultId": "d1" },
    "reason": "Rerolled with Heroic Inspiration."
  }
]
```

No applied calculation may use a die that was replaced. When a rule lets someone choose between two rolls, nothing is replaced: use a `selection`.

## 9. Outcomes

Outcomes repeat the ruling as data. They change no record. Each has a `text`, and at least one of `explanationIds` and `calculationIds`.

| `kind` | Value | Also needed |
| --- | --- | --- |
| `check-result`, `save-result` | `success` or `failure` | `subject` |
| `attack-result` | `hit`, `miss` or `critical-hit`. `subject` attacks `object` | `subject` |
| `eligibility` | `permitted`, `prohibited`, or `optional` when it may be done but need not be | |
| `roll-mode` | `advantage`, `disadvantage` or `normal`: how `subject` rolls. `object` may name the target | `subject` |
| `damage` | Hit Points of damage taken by `subject`. `damageType` may be given | `subject`, `unit` |
| `healing` | Hit Points restored | `subject`, `unit` |
| `hp`, `temporary-hp` | Hit Points afterwards | `subject`, `unit` |
| `condition` | A condition | `subject`, and `change`: `apply` or `end` |
| `concentration` | None | `subject`, and `change`: `apply` or `end` |
| `resource` | Whole number | `subject`, the resource as `key`, and `change`: `set`, `increase` or `decrease` |
| `movement` | Distance moved, in `ft` | `subject`, `unit` |
| `quantity` | Any other number, such as a new Armor Class | A name as `key` |
| `other` | None. `text` says it all | |

**A result must fit the comparisons it names.** When a check, save, attack or `eligibility` outcome names comparisons in `calculationIds`, `success`, `hit`, `critical-hit`, `permitted` and `optional` need all of them to be true. `failure`, `miss` and `prohibited` need at least one to be false. So write each comparison in the direction that favors the result: "total is at least the DC", not "total is below the DC". When something else decides, such as a natural 20 against a high Armor Class, name the explanation and not the comparison.

**`roll-mode`** says how a D20 Test is rolled once everything that applies is counted. It is `normal` when nothing applies, when a benefit has ended, or when Advantage and Disadvantage cancel. `text` says which roll is meant.

Different types of damage are separate outcomes. Whether something may be done and whether it was done are separate outcomes too.

`when` says under what condition an outcome holds. `"branch": "alternative"` marks one that does not happen as the scenario stands, and it needs a `when`. Without `branch`, the outcome is part of the ruling. An outcome can have its own `adjudication`.

## 10. Topics, terms and extensions

**`learningObjective`** says in words what the question practices. **`classifications`** connect it to records for search and coverage. The roles are `practice-topic` for a rule the learner really practices, `practice-application` for a narrower decision within a topic, and `option-used` for a class, species, spell, item or other option that matters to the answer. A classification says what the question is about, and a citation says why a step is right. Neither may be worked out from the other. Both fields stay hidden until the answer is shown, because they can give it away.

**`license`** is an [SPDX expression](https://spdx.org/licenses/) or a name. It covers the question's own words. Quotations and outside records keep their own terms. A question that is published on its own must carry the license and credit it needs.

**`extensions`** hold application data under a reverse-DNS name the application controls, such as `com.example.app`. They must not change the meaning of any field or hold anything needed to solve the question.

## 11. Bindings

A bindings file says exactly which files the collections are:

```json
{
  "format": "orqjson-bindings",
  "schemaVersion": "0.1.0",
  "collections": [
    {
      "name": "characters",
      "format": "open-character-json",
      "schemaVersion": "0.1.0",
      "records": [{ "id": "6c1de0a4-…", "path": "characters/oda.json", "sha256": "…" }],
      "idPointer": "/id"
    },
    {
      "name": "rules",
      "format": "orrjson",
      "schemaVersion": "0.1.0",
      "file": { "path": "rules.json", "sha256": "…", "pointer": "/concepts" },
      "idPointer": "/id",
      "citations": { "pointer": "/citations", "idPointer": "/id", "locatorPointer": "/locator" }
    }
  ]
}
```

- Use `records` when each record has its own file. Use `file` when one file holds them all: it is listed once, with one checksum, and `pointer` leads to the list or map of records.
- `idPointer` says where each record keeps its id, so that it can be checked. A list needs it. In a map, the member name is the id.
- `citations` says where a rules reference keeps its printed locations, so that a `citationId` can be checked. `locatorPointer` leads from one location to the part that holds its `book`, `chapter`, `heading`, `entry`, `page` and `endPage`. Leave it out if the location itself holds them.
- `schemaVersion` is the exact version of the records' format, never "latest". A file that states another `format` or `schemaVersion` is refused. `version` is the version of the collection itself. When one file holds every record and states a `version`, it must be the one that was bound.
- Paths start from the folder of the bindings file unless a tool is told otherwise. They use forward slashes and must not leave that folder, not even through a symbolic link.
- `sha256` is the checksum of the exact bytes. A file that differs is not used. Git can change line endings, so a repository of bound files should turn that off.

**When a record changes**, its checksum fails until the file is bound again. Every question that uses it must then be reviewed, also when the checker finds nothing wrong. `--dependencies` lists what a question uses.

## 12. Conformance

There are three checks:

1. **Structure.** Does the file pass the JSON Schema?
2. **Consistency.** Does it pass the rules below, which a schema cannot check?
3. **Resolution.** Do all links to outside records lead to exactly what the question says?

A checker must report each one, and must say "not evaluated" when it did not check something. It must never repair a file or fetch anything. Whether the ruling is right, the pages are correct and the scenario is sufficient takes a person who solves the question without seeing the answer.

A consistent question meets all of these:

1. It is valid JSON. No object repeats a member name.
2. Every id is unique as section 3 says, and every local id that is referred to exists.
3. Calculations, and overrides in the answer, are used only after they are established.
4. Every die shows a number that it can show.
5. Only a number has a unit, and units agree as section 8 says.
6. Every input equals its source, and every calculation gives its `result`.
7. Nothing in the ruling relies on an alternative calculation or a replaced die.
8. A die is replaced at most once, by a die of the same size that replaces no other. Replacements of replacements are listed in order.
9. An outcome with a number that names calculations with numbers has the result of one of them.
10. No two overrides change the same value of a participant, or a value inside another. An override differs from its baseline.
11. No citation is listed twice in one explanation, and no topic twice in the same role.
12. A quotation's citation says where the words are.
13. A result fits the comparisons it names, as section 9 says.
14. `endPage` is higher than `page`.

A fully resolved question also meets these:

1. Every collection is bound, every file has the stated checksum, format and version, and every id leads to exactly one record.
2. Every pointer leads to a single value that equals the one in the question, and every assertion holds.
3. Every `citationId` of a rules reference exists, and the place written beside it is the one listed there. A location that gives an `endPage` covers every page up to it.
4. No participant, material or input is itself a question in this format.

**Warnings** mark what is probably a mistake: a number outside the usual range of its fact, a revealing word in the label of a roll, a recorded value used although the scenario overrides it, a change that may be counted twice, a place in a list that no assertion identifies, and a printed location that says too little to compare.

`python scripts/validate.py` makes these checks. Its messages end in a code, such as `[wrong-target]`, that tools can rely on.

## 13. Stricter rules for a question bank

A question bank may ask for more than this format does, and check it separately. It must not change the meaning of a field or accept a question that fails this specification. A bank may, for example, require:

- a checked page in every citation of a decisive rule
- calculations wherever arithmetic decides the answer
- a learning objective and at least one `practice-topic`
- certain characters, or certain books
- assertions for every place in a list that a pointer passes through
- a review by a second person before release

## 14. Versions

The specification uses Semantic Versioning. A released version never changes, and neither does the address of its schema. Version 0.1.0 is not released yet, so its schema may still change. During 0.x, a new minor version may break questions and then comes with migration notes. Each schema accepts only its own exact `schemaVersion`.

The version of the format, the `revision` of a question and the version of a collection are independent of each other.

## 15. What may be published

This section describes the project's policy. It is not legal advice.

This project publishes the specification, schemas, tools and original examples under the [MIT License](LICENSE). They contain no rules text. They use names and basic numbers of game concepts, as credited in [`NOTICE.md`](NOTICE.md), and name headings and pages of books.

The license of the format says nothing about the questions people write with it, or about the books they cite.
