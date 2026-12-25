# Guide to Open Rules Question JSON for 5e (2024)

Version 0.1.0 (draft)

Open Rules Question JSON, or ORQJSON, is a file format for practice questions about the fifth edition (2024) rules. One file holds one question: a situation at the table, an open question about it, and an answer that explains each step and says where the rules are printed.

A simple app can show the question and the answer as text. A teaching app can also show where each number came from and which rule decided each step.

The format does not copy the rules. It points to a book, a heading and a page. It also does not play out combat, draw maps, grade answers or keep track of students.

**New here?** Read section 1 and look at [`archive-door.json`](examples/archive-door.json), the simplest example. You can write a question with only that. Use the other sections when you need them.

| Section | What it covers |
| --- | --- |
| [1](#1-a-question-at-a-glance) | The parts of a question |
| [2](#2-principles) | What makes a good question file |
| [3](#3-ids-and-words) | Ids, game words and homebrew |
| [4](#4-outside-records) | Using a character sheet or another file |
| [5](#5-the-situation) | Describing the situation |
| [6](#6-the-answer) | Writing the answer |
| [7](#7-citations) | Saying where a rule is printed |
| [8](#8-calculations) | Showing the math |
| [9](#9-outcomes) | Listing the results |
| [10](#10-topics-terms-and-extensions) | Topics, licenses and app data |
| [11](#11-bindings) | Saying where other files are |
| [12](#12-conformance) | What the checker looks for |
| [13](#13-stricter-rules-for-a-question-bank) | Extra rules for a collection of questions |
| [14](#14-versions) | Version numbers |
| [15](#15-what-may-be-published) | Licensing |

In this guide, **must** marks a rule, **should** marks a recommendation, and **may** marks something that is allowed.

**Some terms used in this guide:**

| Term | Meaning |
| --- | --- |
| Field | A named part of the file, such as `title` |
| Learner | The person answering the question |
| Record | One entry in another file, such as a character |
| Reader | An app that opens and shows a question |
| Checker | A tool that looks for mistakes in a question file, such as the one in this repository |
| Schema | A file that lists the allowed fields and values, for editors and apps |

The schemas are [`question.schema.json`](schemas/0.1.0/question.schema.json) and [`bindings.schema.json`](schemas/0.1.0/bindings.schema.json), written in JSON Schema Draft 2020-12. They define the structure and describe every field. This guide defines what the fields mean. The two should never disagree. If they do, one of them has a mistake.

## 1. A question at a glance

The last column says whether the learner may see the field before the answer is shown.

| Field | Required | What it holds | Seen before the answer |
| --- | --- | --- | --- |
| `$schema` | | Web address of the schema, for editors | |
| `format`, `schemaVersion`, `ruleset` | yes | Always `orqjson`, `0.1.0` and `5e-2024` | yes |
| `id`, `revision` | yes | Which question this is, and how many times it has been corrected, starting at 1 | yes |
| `title` | yes | A short title that gives nothing away | yes |
| `scenario`, `prompt` | yes | The situation, and the open question | yes |
| `participants` | | Everyone and everything involved | yes |
| `materials` | | Book passages and records the learner may look up | yes |
| `facts` | | Details of the situation, such as distances and conditions | yes |
| `rolls` | | Dice already rolled | yes |
| `overrides` | | Values that differ from a record in this situation | yes |
| `learningObjective`, `classifications` | | What the question practices | no |
| `answer` | yes | The ruling, explanations, math and results | no |
| `license`, `authors`, `attribution`, `copyright`, `sourceUrl` | | License and credit | yes |
| `extensions` | | Data for a particular app | no |

**The smallest question** has only the required fields. Its answer has a `ruling` and at least one explanation that cites a rule. You can start with plain text and add details whenever you like.

## 2. Principles

**Give the learner enough to answer.** Every detail that the answer depends on must be in a field marked "yes" in the last column above, or in a record or passage that those fields name. You may expect the learner to know the rules in general.

**Do not give the answer away.** A fact is something known in the situation, not something the learner should work out. Which die counts, whether an attack hits and which exception applies all belong in the answer. The checker's `--learner-view` option prints exactly what may be shown.

**Make the text complete on its own.** Facts, math and results repeat parts of the text in a form that apps can use. They never replace the scenario, the ruling or the explanation.

**Keep everything in agreement.** The text, facts, math and results must all say the same thing. If they do not, the question has a mistake. A reader should report it and must not quietly pick one version.

**A missing field means "not stated".** It never means zero, false or none. The value `null` is not used. There are two exceptions, `use` on a calculation and `branch` on an outcome. Sections 8 and 9 say what those mean when they are missing.

**Use plain text.** A reader must not treat text as HTML or code.

## 3. Ids and words

| Kind | How it is written | Used for |
| --- | --- | --- |
| Id | 1 to 100 characters: letters, digits and `. _ -`, starting with a letter or digit | Questions, parts of a question, and collection names |
| Record id | 1 to 200 characters without spaces, exactly as the record writes it | Records in other files |
| Added word | `prefix:word` in lowercase, such as `my-setting:condition/moonstruck` | Homebrew and other publishers |

- **Every id is text**, even one that looks like a number, so it needs quotation marks. `"1042"` and `"01042"` are two different ids, and `1042` without quotation marks is not allowed. Apps must never convert an id.
- Capital letters matter. Two ids are the same only if every character matches.
- A question keeps its `id` when it is corrected, and its `revision` goes up by one. A different question needs a new id. Never reuse the id of a question that was removed.
- Two things of the same kind cannot share an id, but a fact and a roll can. Calculations and overrides must each have an id that is unique in the whole question. Dice need an id that is unique within their roll. Citations and quotations need one that is unique within their explanation.

**Game words.** The lists of 5e words in this guide are complete, so the checker can catch a misspelled word. Where the schema allows it, you can use an added word for something that is not on a list. A reader that does not know an added word should show the text beside it.

**The same words in the related formats.** [Open Character JSON](https://github.com/bmlindsey/open-character-json-5e-2024) (OCJSON) and [Open Rules Reference JSON](https://github.com/bmlindsey/open-rules-reference-json-5e-2024) (ORRJSON) use longer names called content ids. This format uses only the last part:

| In this format | Content id in the other two |
| --- | --- |
| A condition, such as `prone` | `srd-5.2:condition/prone` |
| A damage type, such as `fire` | `srd-5.2:damage-type/fire` |
| A skill, such as `sleight-of-hand` | `srd-5.2:skill/sleight-of-hand` |

So write `prone`, never `srd-5.2:condition/prone`. Abilities have the same names here and in OCJSON.

## 4. Outside records

A question can use records in other files, but it never has to. These can be characters in OCJSON, creatures, a rules list in ORRJSON or a list of topics. A question names a record like this:

```json
{ "collection": "characters", "id": "6c1de0a4-52a5-4c0e-9a55-0d4c1c1a7e01" }
```

`collection` is a group of records. The bindings file says where that group is (section 11). `id` is only a name, so do not guess anything from how it looks.

To use one value inside a record, give the path to it, such as `/statistics/armorClass/value`. This kind of path is called a [JSON Pointer](https://www.rfc-editor.org/rfc/rfc6901). In this guide it is called a pointer. It must lead to a number, text or true/false. Lists are counted from 0, so `/statistics/attacks/0` is the first attack.

### Checking that a pointer still means the same thing

Suppose a pointer leads to the first attack on a character sheet. If someone changes the order of the attacks, the same pointer now leads to another weapon, and nobody may notice. `assertions` protect against that. Each one says what must be found at a place in the record:

```json
{
  "type": "record",
  "participant": "oda",
  "pointer": "/statistics/attacks/0/attackBonus/value",
  "assertions": [{ "pointer": "/statistics/attacks/0/item", "equals": "greatsword" }],
  "basis": "baseline"
}
```

This says: "Use the attack bonus of the first attack, which must be the greatsword."

- All the pointers start from the same place.
- Check something that is unlikely to change, such as a key, rather than a display name.
- An assertion that does not hold is an error. An app must never quietly fix it.

If a pointer goes through more than one list, each list needs its own assertion. The example below depends on which attack comes first and on which damage comes first, so it needs two:

```json
{
  "pointer": "/statistics/attacks/0/damage/0/bonus/value",
  "assertions": [
    { "pointer": "/statistics/attacks/0/item", "equals": "greatsword" },
    { "pointer": "/statistics/attacks/0/damage/0/dice", "equals": "2d6" }
  ]
}
```

An assertion covers only the innermost list entry that it points into. The checker warns about each list entry that has no assertion. If the entries have no key, check something else that tells them apart, such as the dice.

## 5. The situation

### `participants`

These are the people, creatures and things in the situation. `kind` is `character`, `creature`, `object`, `location`, `area`, `hazard`, `group` or `other`. For a `group`, `memberCount` says how many members it has.

`record` links a participant to a record, and it is optional. An ogre that matters only for its reach needs a fact, not a stat block.

Sometimes a participant is only part of a record, such as a companion on a character sheet. In that case, `pointer` leads to that part, and every other pointer for the participant starts there. The `assertions` beside it start at the top of the record.

A character file can hold saved play details, such as `state` in OCJSON. These are ignored. The question must say what is true now.

### `materials`

These are things the learner may look up before answering: a passage in a book, described as in section 7, or a record. Do not point to the rule that is the answer.

### `facts`

A fact is one detail of the situation. This one says that the ogre is 5 feet from the scout:

```json
{ "id": "ogre-distance", "kind": "distance", "subject": "ogre", "object": "scout", "value": 5, "unit": "ft" }
```

- `subject` is the participant that the fact is about, and `object` is a second one. **A fact never works in both directions by itself.** If the scout can see the ogre, that does not say that the ogre can see the scout.
- `key` says which one is meant, such as which skill, when the kind needs it.
- `when` limits a fact to a moment, and `note` adds a comment.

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

Write abilities, skills, conditions and damage types in lowercase with hyphens, such as `sleight-of-hand`. Write a resource or weapon in `key` as the character record writes it. The units are `ft`, `mi`, `lb`, `hp`, `cp`, `sp`, `ep`, `gp`, `pp`, `round`, `minute`, `hour` and `day`.

**Homebrew.** For an ability or skill that is not in the 2024 rules, use an added word as `key`, written as in the character record. Examples are `my-setting:luck` for an ability and `my-setting:skill/seamanship` for a skill. A number outside the usual range is allowed, but it gives a warning because it is often a typing mistake.

**Timing.** There is no timeline. Say what matters: whose turn it is, whether a Reaction is left, or whether a choice comes before or after a roll.

### `rolls`

A roll lists dice in the order they were rolled. All dice in one roll have the same number of `sides`, so a d20 and a d6 are two rolls.

`label` says what the dice are for without giving anything away, such as "Damage dice, if needed". You may include dice that turn out not to matter, but nothing that the learner sees may say so.

`purpose` is `d20-test`, `damage`, `healing`, `reroll` or `other`.

### `overrides`

An override replaces a value from a record in this situation only. Use one here when **you tell the learner** the new value:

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

The record itself never changes. `baseline` is the value in the record, so the checker can notice if the record is different. `factIds` can name the facts that support the new value. A participant without a record has nothing to override, so use a fact instead.

If the learner should work out the new value, put the override in the answer (section 6).

## 6. The answer

| Field | Required | What it holds |
| --- | --- | --- |
| `ruling` | yes | The result and the main reason, in a sentence or two |
| `explanations` | yes | The reasoning, in the order you would teach it |
| `adjudication` | | Who or what decides the question |
| `replacedDice` | | Which die replaced which (section 8) |
| `overrides` | | New values that the answer works out |
| `outcomes` | | The results in a form that apps can use (section 9) |
| `keyPoints` | | What a complete answer includes, so learners can check their own |

**Explanations.** Each one has a `text` and may have a `heading`. The text must say why a rule applies here, not only which number is added. An explanation can hold its own `citations`, `quotations` and `calculations`.

It can also name what it relies on, with `factIds`, `rollIds`, `participantIds`, `materialIds`, `overrideIds` and `calculationIds`. It may rely only on calculations that are inside it or come before it.

**`adjudication`** separates what the rules decide from what a person decides:

| `kind` | Meaning |
| --- | --- |
| `rules-determined` | The rules decide |
| `dm-choice-given` | The scenario states the DM's decision, such as a DC. The rest follows from it |
| `dm-discretion` | The DM still has to decide. `note` must give the reasonable choices and what follows from them |
| `player-choice` | A player decides |
| `mixed` | Some of each. `note` must say which part is which |

If a scenario leaves out a needed fact, it is incomplete. That is not the same as leaving a decision to the DM.

**`overrides` in the answer** hold values that the answer works out, such as a new Armor Class. They look like the ones in section 5. They also name the `calculationId` that gives the value, or the `explanationId` that explains it. The new value can be used only after that step. [`borrowed-shield.json`](examples/borrowed-shield.json) shows how.

**`keyPoints`** are short statements linked to explanations. They are not for scoring.

## 7. Citations

A citation says where a rule is printed:

```json
{ "id": "grappled", "role": "governing", "book": "phb-2024", "chapter": "Rules Glossary", "heading": "Grappled [Condition]", "page": 367 }
```

| Field | What it holds |
| --- | --- |
| `book` | `phb-2024`, `dmg-2024`, `mm-2024`, `srd-5.2.1`, `basic-rules-2024` or an added word. A book also needs a `heading` |
| `chapter` | The chapter, as printed |
| `heading` | The heading exactly as printed, including a tag in brackets |
| `entry` | The named part under the heading, such as a row of a table or a trait of a species. Use it when the heading covers several |
| `page`, `endPage` | The printed page, and the last page if the passage continues |
| `url` | A web page with the same passage. It does not replace the heading |
| `role` | `governing` for the rule that decides, `exception` for one that limits another rule, and `supporting` for background |
| `ref`, `citationId` | A link to a rules list, explained below |

**Give only page numbers that someone has looked up in the book.** Leave the page out if you are not sure. Never guess.

**Linking to a rules list.** `ref` names the rule in a rules list such as ORRJSON, and `citationId` names one of the printed places listed there. A citation needs a `book`, a `ref` or both. If it has both, they must be about the same rule.

When you use a `citationId`, any `book`, `chapter`, `heading`, `entry` and pages that you write beside it must match the list. Capital letters, spacing and the style of quotation marks may differ.

**Quotations.** A citation copies no text, and it does not give permission to quote. A quotation holds the exact words. Its `citationId` names the citation, in the same explanation, that says where those words are. Its `license` and `attribution` give the terms and the credit. The checker cannot tell whether the words, the place or the permission are right.

## 8. Calculations

A calculation shows finished math that a tool can check. It is not a formula, and it knows nothing about the rules. Every number has a `value` and a `source` that says where it came from. The two must agree.

| `source.type` | Where the value comes from |
| --- | --- |
| `roll` | One die (`resultId`), or the `sum`, `min` or `max` of a roll. `resultIds` picks some of its dice |
| `fact` | A fact |
| `record` | A value in a participant's record, marked `"basis": "baseline"`, or in another record named by `ref` |
| `override` | The value of an override |
| `calculation` | The result of an earlier calculation |
| `constant` | A number that a rule sets. `reason` says why, and `citationId` or `ruleRef` can say where |

There are three kinds of calculation:

| `method` | What it does |
| --- | --- |
| `arithmetic` | Works through `steps` in order. The first step is `start`, and no other step is |
| `comparison` | Compares two numbers. The result is true or false |
| `selection` | Picks one of several `candidates`: the `highest`, `lowest`, `first` or `last`, or a `specified` one. For a `specified` one, `explanation` says why |

**Steps:**

| Step | What it does |
| --- | --- |
| `start` | Begins with this number |
| `add`, `subtract`, `multiply`, `divide` | Does that with the total so far |
| `at-least` | Raises the total to this number if it is lower |
| `at-most` | Lowers the total to this number if it is higher |
| `set` | Replaces the total with this number |

**Comparisons:**

| Word | Meaning |
| --- | --- |
| `eq`, `ne` | Equal, not equal |
| `lt`, `le` | Less than, less than or equal |
| `gt`, `ge` | Greater than, greater than or equal |

**Rounding.** Nothing is rounded unless a step says so with `round`. `down` turns 13.5 into 13 and -1.5 into -2. `up` turns them into 14 and -1.

**Exact numbers.** Decimals are exact, so 0.1 + 0.2 is 0.3. Text, true/false and numbers never count as equal to each other.

**Units.** When two values are added, subtracted or compared and both have a unit, the units must match. After you multiply or divide by a value with a unit, you must name the new unit yourself, because the checker cannot know it.

**What-if math.** Mark a calculation with `"use": "alternative"` when it only shows what would have happened, such as the damage after a different save. The ruling must not depend on it. A calculation without `use` counts toward the ruling.

**Replaced dice.** When a feature such as Heroic Inspiration replaces a die, keep both dice in `rolls` and say in the answer what happened:

```json
"replacedDice": [
  {
    "die": { "rollId": "attack", "resultId": "d1" },
    "replacement": { "rollId": "reroll", "resultId": "d1" },
    "reason": "Rerolled with Heroic Inspiration."
  }
]
```

A calculation that counts toward the ruling may not use a die that was replaced. If a rule lets someone choose between two rolls, nothing is replaced. Use a `selection` instead.

## 9. Outcomes

Outcomes repeat the results of the ruling in a form that apps can use. They do not change any record. Each one has a `text`, and names at least one explanation or calculation that supports it, with `explanationIds` or `calculationIds`.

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

**Results must match the math.** This applies when a check, save, attack or `eligibility` outcome names comparisons in `calculationIds`:

- `success`, `hit`, `critical-hit`, `permitted` and `optional` need every comparison to be true.
- `failure`, `miss` and `prohibited` need at least one to be false.

So write each comparison in the direction that favors a good result: "total is at least the DC", not "total is below the DC". If something else decides, such as a natural 20 against a high Armor Class, name the explanation and not the comparison.

**`roll-mode`** says how a D20 Test is rolled after everything is counted. It is `normal` when nothing applies, when a benefit has ended, or when Advantage and Disadvantage cancel. `text` says which roll is meant.

**Keep separate results apart.** Each damage type is its own outcome. Whether something may be done and whether it was done are also two outcomes.

**What-if results.** `when` says under what condition an outcome holds. Mark an outcome with `"branch": "alternative"` if it does not happen in the scenario as written. It then needs a `when`. An outcome without `branch` is part of the ruling. An outcome can also have its own `adjudication`.

## 10. Topics, terms and extensions

**`learningObjective`** says in words what the question practices.

**`classifications`** link the question to topics, so that people can search for it. Each one has a role:

| Role | Used for |
| --- | --- |
| `practice-topic` | A rule that the learner really practices |
| `practice-application` | A narrower decision within a topic |
| `option-used` | A class, species, spell, item or other option that matters to the answer |

A classification says what the question is about. A citation says why a step is right. An app must not work out one from the other. The learning objective and the classifications stay hidden until the answer is shown, because they can give it away.

**`license`** covers the question's own words. It is a name or an [SPDX expression](https://spdx.org/licenses/), a standard short form such as `MIT`. Quotations and outside records keep their own terms. A question that is shared on its own must include the license and credit it needs.

**`extensions`** hold data for a particular app. The name is a web domain that the app's owner controls, written backwards, such as `com.example.app`. Extensions must not change the meaning of any field, and must not hold anything that is needed to answer the question.

## 11. Bindings

You need a bindings file only if your questions use records in other files. It says exactly where each collection is:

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

[`examples/bindings.json`](examples/bindings.json) is a complete one.

| Field | What it holds |
| --- | --- |
| `records` | Use this when each record has its own file |
| `file` | Use this when one file holds all the records. `pointer` leads to the list or map of records in it |
| `idPointer` | Where each record keeps its id, so that it can be checked. A list needs this. In a map, the name of each entry is its id |
| `citations` | Where a rules list keeps its printed places, so that a `citationId` can be checked. `locatorPointer` leads to the part of a place that holds `book`, `chapter`, `heading`, `entry`, `page` and `endPage`. Leave it out if the place holds them directly |
| `schemaVersion` | The exact version of the records' format, never "latest" |
| `version` | The version of the collection itself |
| `path` | Where the file is, starting from the folder of the bindings file unless a tool is told otherwise. Use forward slashes. A path must not leave that folder, not even through a symbolic link |
| `sha256` | The file's checksum: a code that changes whenever the file changes |

**Versions must match.** A file that states a different `format` or `schemaVersion` is refused. If one file holds all the records and states a `version`, it must be the same as the one in the bindings.

**When a file changes**, its checksum no longer matches, and the file is not used until you put the new checksum in the bindings. Look again at every question that uses the file, even if the checker finds nothing wrong. The checker's `--dependencies` option lists what a question uses.

**If you use Git**, turn off its line ending changes for these files, because they also change the checksum.

## 12. Conformance

A question file is checked in three ways:

1. **Structure.** Does it have the right fields and values, as the schema says?
2. **Consistency.** Do its parts agree with each other?
3. **Resolution.** Do its links to other files lead to exactly what the question says?

A checker must report each one, and must say "not evaluated" for one that it did not check. It must never change a file or download anything.

No checker can tell whether the ruling is right, the page numbers are correct or the scenario says enough. For that, ask someone to answer the question without seeing your answer.

**A consistent question** meets all of these:

1. It is valid JSON, and no object uses the same name twice.
2. Every id is unique as section 3 says, and every id that is used inside the question exists there.
3. Calculations, and overrides in the answer, are used only after the step that gives them.
4. Every die shows a number that it can show.
5. Only a number has a unit, and units agree as section 8 says.
6. Every number equals its source, and every calculation gives its `result`.
7. Nothing in the ruling relies on an alternative calculation or a replaced die.
8. A die is replaced at most once, by a die of the same size that replaces no other. If a replacement is itself replaced, the two are listed in order.
9. If an outcome with a number names calculations with numbers, it has the result of one of them.
10. No two overrides change the same value of a participant, or a value inside another. An override differs from its baseline.
11. No citation is listed twice in one explanation, and no topic twice in the same role.
12. A quotation's citation says where the words are.
13. A result matches the comparisons it names, as section 9 says.
14. `endPage` is higher than `page`.

**A fully resolved question** also meets these:

1. Every collection is in the bindings. Every file has the stated checksum, format and version. Every id leads to exactly one record.
2. Every pointer leads to a single value that equals the one in the question, and every assertion holds.
3. Every `citationId` exists in the rules list, and the place written beside it matches the one listed there. A listed place with an `endPage` covers every page up to it.
4. No participant, material or number comes from another question in this format.

**Warnings** point out what is probably a mistake:

- a number outside the usual range of its fact
- a word in the label of a roll that may give away the answer
- a recorded value that is used although the scenario overrides it
- a change that may be counted twice
- a list entry that no assertion identifies
- a printed place in a rules list that says too little to compare

The checker in this repository, `python scripts/validate.py`, looks for all of these. Each message ends in a code, such as `[wrong-target]`, that other tools can use.

## 13. Stricter rules for a question bank

A question bank is a collection of questions. It may ask for more than this format does, and check that separately. It must not change the meaning of a field or accept a question that breaks the rules in this guide. For example, a bank may require:

- a checked page number for every rule that decides an answer
- calculations wherever math decides the answer
- a learning objective and at least one `practice-topic`
- certain characters, or certain books
- assertions for every list entry that a pointer goes through
- a review by a second person before a question is published

## 14. Versions

Version numbers follow [Semantic Versioning](https://semver.org/). Version 0.1.0 is a draft, so it may change. Once a version is final, it never changes, and its schema stays at the same web address.

Until version 1.0.0, a new version such as 0.2.0 may not work with older questions. It then comes with notes on how to update them. Each schema accepts only questions with its own exact `schemaVersion`.

The version of the format, the `revision` of a question and the version of a collection are separate from each other.

## 15. What may be published

The guide, schemas, tools and original examples are under the [MIT License](LICENSE). They contain no rules text. They use names and basic numbers of game concepts, as credited in [`NOTICE.md`](NOTICE.md), and give headings and page numbers of books.

This license does not cover the questions that people write with the format, or the books that they cite. If you publish questions, you choose their license, and you need permission for anything you copy.

This section is not legal advice.
