# Changelog

## 0.1.0 (2026-12-25)

First release, for fifth edition (2024): specification, schemas for questions and bindings, a validator, ten examples, and tests. It replaces an earlier unreleased draft that was not tied to one game.

Changed after the first ten-question pilot:

- The place written in a citation is compared with the one its `citationId` leads to. Bindings can say where that place is kept, with `locatorPointer`.
- A check, save, attack or eligibility result must fit the comparisons it names.
- Every list that a pointer passes through needs its own assertion, or gives a warning.
- New outcome `roll-mode`, for Advantage, Disadvantage or neither.
- Three examples based on pilot questions: `wet-ledge`, `held-fast` and `over-the-stream`.
