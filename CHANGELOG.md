# Changelog

## 0.1.0 (unreleased)

Working draft for fifth edition (2024): specification, schemas for questions and bindings, a validator, ten examples, and tests. It replaces an earlier unreleased draft that was not tied to one game.

Changed after the first ten-question pilot:

- The place written in a citation is compared with the one its `citationId` leads to. Bindings can say where that place is kept, with `locatorPointer`.
- A check, save, attack or eligibility result must fit the comparisons it names.
- Every list that a pointer passes through needs its own assertion, or gives a warning.
- New outcome `roll-mode`, for Advantage, Disadvantage or neither.
- A citation and a material can name an `entry` under the heading and an `endPage`, as Open Rules Reference JSON does.
- A single bound file that states another format, format version or version than the bindings is refused.
- A condition or damage type can no longer be written as an SRD content id. Use the word, such as `prone`.
- The rules reference in the examples is a valid Open Rules Reference JSON corpus.
- Facts can hold homebrew abilities and skills, and resource and weapon keys as a character record writes them. A level, ability score, Proficiency Bonus or Exhaustion level outside the usual range gives a warning, not an error.
- Three examples based on pilot questions: `wet-ledge`, `held-fast` and `over-the-stream`.
