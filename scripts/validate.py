#!/usr/bin/env python3
"""Check Open Rules Question JSON files, and the bindings that go with them.

Usage: python scripts/validate.py [options] question.json [more.json ...]
       python scripts/validate.py bindings.json
       python scripts/validate.py --self-test
Needs: pip install "jsonschema[format]"

  --bindings FILE     say where outside records are, and check every link to them
  --root DIR          folder that paths in the bindings start from (default: the folder of the bindings)
  --require-resolved  fail when a link to an outside record could not be checked
  --json              print the findings as JSON
  --learner-view      print only what a learner may see before the answer
  --dependencies      print the outside records and values that a question uses

There are three checks: structure (the JSON Schema), consistency (SPECIFICATION.md
section 11) and resolution (links to outside records). Whether a ruling is right
under the rules of the game is not checked. Nothing is ever fetched or changed.

Exit codes: 0 passed, 1 failed, 2 wrong usage or unsupported version,
3 links not checked although --require-resolved was given.
"""
import argparse
import copy
import functools
import hashlib
import json
import math
import re
import shutil
import sys
import tempfile
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError, validators

ROOT = Path(__file__).resolve().parent.parent
SCHEMAS = ROOT / "schemas"
EXAMPLES = ROOT / "examples"
CASES = ROOT / "tests" / "cases.json"
QUESTION, BINDINGS = "open-rules-question-json", "open-rules-question-bindings"
FILES = {QUESTION: "question.schema.json", BINDINGS: "bindings.schema.json"}
VERSIONS = ("0.1.0",)
MAX_BYTES, MAX_DIGITS, MAX_EXPONENT = 20_000_000, 40, 30
GATES = ("structure", "consistency", "resolution")
LEARNER_FIELDS = ("format", "schemaVersion", "id", "revision", "title", "context", "rights", "scenario", "prompt",
                  "participants", "materials", "facts", "overrides", "rolls")
# Words in the purpose of a roll that suggest how it turned out
REVEALING = re.compile(r"\b(success\w*|succeeded|fail(ed|ure)|discarded|dropped|ignored|selected|chosen|kept|applied|used|unused|winning|losing)\b", re.I)


# Reading

def no_duplicates(pairs):
    names = [name for name, _ in pairs]
    if len(names) != len(set(names)):
        raise ValueError("duplicate member name")
    return dict(pairs)


def no_constant(text):
    raise ValueError(f"{text} is not a JSON number")


def whole(text):
    if len(text) > MAX_DIGITS:
        raise ValueError("a number has too many digits")
    return int(text)


def exact_decimal(text):
    """Keep the number exactly as written. 2.0 and 2 are the same number."""
    number = Decimal(text)
    if len(number.as_tuple().digits) > MAX_DIGITS or number and abs(number.adjusted()) > MAX_EXPONENT:
        raise ValueError(f"{text[:50]} is outside the supported size or precision")
    return int(number) if number == number.to_integral_value() else number


def parse(data):
    if len(data) > MAX_BYTES:
        raise ValueError("the file is too large")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicates, parse_constant=no_constant,
                          parse_float=exact_decimal, parse_int=whole)
    except RecursionError:
        raise ValueError("the file is nested too deeply") from None


def load(path):
    return parse(Path(path).read_bytes())


def step_into(node, part):
    """Follow one part of a JSON Pointer (RFC 6901). Raise LookupError if it leads nowhere."""
    part = part.replace("~1", "/").replace("~0", "~")
    if isinstance(node, dict):
        return node[part]
    if isinstance(node, list) and re.fullmatch(r"0|[1-9][0-9]*", part):
        return node[int(part)]
    raise LookupError(part)


def follow(doc, pointer):
    node = doc
    for part in pointer.split("/")[1:]:
        node = step_into(node, part)
    return node


def crosses_list(doc, pointer):
    node = doc
    for part in pointer.split("/")[1:]:
        if isinstance(node, list):
            return True
        node = step_into(node, part)
    return False


def join(path, *parts):
    return path + "".join("/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts)


# Values

def is_number(value):
    return isinstance(value, (int, float, Decimal, Fraction)) and not isinstance(value, bool)


def is_scalar(value):
    return isinstance(value, (str, bool)) or is_number(value)


def same(left, right):
    """Equal in both type and value: 1, true and "1" are three different values."""
    if is_number(left) and is_number(right):
        return Fraction(left) == Fraction(right)
    return type(left) is type(right) and left == right


def frozen(value):
    """A form of any JSON value that can go in a set."""
    if isinstance(value, dict):
        return ("object", frozenset((name, frozen(item)) for name, item in value.items()))
    if isinstance(value, list):
        return ("list", tuple(map(frozen, value)))
    return ("number", Fraction(value)) if is_number(value) else (type(value).__name__, value)


def show(value):
    if isinstance(value, Fraction) and value.denominator == 1:
        value = value.numerator
    return str(value).lower() if isinstance(value, bool) else f"'{value}'" if isinstance(value, str) else str(value)


# Findings

class Findings(list):
    """Errors and warnings. `where` is a JSON Pointer into the checked file."""

    def add(self, gate, code, where, message, severity="error"):
        self.append({"gate": gate, "code": code, "path": where, "message": message, "severity": severity})

    def failed(self, gate):
        return any(f["gate"] == gate and f["severity"] == "error" for f in self)


# Structure

def whole_pattern(validator, pattern, instance, schema):
    """`$` must mean the end of the text, not a place before a final line break."""
    if validator.is_type(instance, "string") and not re.search(re.sub(r"\$(?=$|\))", r"\\Z", pattern), instance):
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


@functools.lru_cache
def schema_validator(form, version):
    schema = json.loads((SCHEMAS / version / FILES[form]).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    kind = validators.extend(Draft202012Validator, {"pattern": whole_pattern})
    return kind(schema, format_checker=Draft202012Validator.FORMAT_CHECKER)


def closest(error):
    """For a choice between shapes, the errors of the shape the author most likely meant."""
    if not error.context:
        return [error]
    branches = {}
    for inner in error.context:
        branches.setdefault(inner.schema_path[0], []).append(inner)
    # The intended shape is the one whose fixed words, such as "type" and "method", match
    best = min(branches.values(), key=lambda errors: (sum(e.validator == "const" for e in errors), len(errors)))
    return [leaf for inner in best for leaf in closest(inner)]


def check_structure(doc, found):
    form, version = (doc.get("format"), doc.get("schemaVersion")) if isinstance(doc, dict) else (None, None)
    if not isinstance(form, str) or form not in FILES:
        found.add("structure", "unknown-format", "", f"format must be '{QUESTION}' or '{BINDINGS}'")
        return None
    if version not in VERSIONS:
        found.add("structure", "unsupported-version", "/schemaVersion", f"version {show(version)} is not supported")
        return None
    for error in schema_validator(form, version).iter_errors(doc):
        for leaf in closest(error):
            found.add("structure", "schema", join("", *leaf.absolute_path), leaf.message[:300])
    return form


# Outside records

class Bindings:
    """Finds outside records by exact name and id. Never opens a file outside the root, and never goes online."""

    def __init__(self, path, root=None):
        self.root = Path(root or Path(path).parent).resolve()
        self.found = Findings()
        self.doc, self.files = {}, {}
        try:
            doc = load(path)
        except (OSError, ValueError) as error:
            self.found.add("structure", "json", "", f"cannot use the bindings: {error}")
            return
        if check_structure(doc, self.found) != BINDINGS and not self.found:
            self.found.add("structure", "unknown-format", "/format", f"the bindings must have format '{BINDINGS}'")
        if not self.found:
            self.doc = doc

    @property
    def collections(self):
        return self.doc.get("collections", {})

    def read(self, entry):
        """Return (contents, error code, message) for a file entry with a path and a checksum."""
        key = (entry["path"], entry["sha256"])
        if key not in self.files:
            self.files[key] = self._read(entry)
        return self.files[key]

    def _read(self, entry):
        path = (self.root / entry["path"]).resolve()
        if not path.is_relative_to(self.root):
            return None, "outside-root", f"{entry['path']} leads outside the dataset"
        try:
            data = path.read_bytes()
        except OSError:
            return None, "file-missing", f"{entry['path']} cannot be read"
        if hashlib.sha256(data).hexdigest() != entry["sha256"]:
            return None, "checksum", f"{entry['path']} is not the exact file that was bound"
        try:
            return parse(data), None, None
        except ValueError as error:
            return None, "record-unusable", f"{entry['path']}: {error}"

    def record(self, ref):
        """Return (record, error code, message)."""
        name, record_id = ref["collection"], ref["id"]
        if name not in self.collections:
            return None, "unbound", f"no collection named '{name}' is bound"
        how = self.collections[name]["records"]
        missing = None, "record-missing", f"'{name}' has no record '{record_id}'"
        if how["type"] == "files":
            if record_id not in how["files"]:
                return missing
            record, code, message = self.read(how["files"][record_id])
            if code:
                return None, code, message
            if "idPointer" in how and not self._has_id(record, how["idPointer"], record_id):
                return None, "wrong-record", f"the file bound to '{record_id}' holds a record with another id"
            return record, None, None
        contents, code, message = self.read(how)
        if code:
            return None, code, message
        try:
            holder = follow(contents, how["pointer"])
        except LookupError:
            holder = None
        if isinstance(holder, dict):
            if record_id not in holder:
                return missing
            record = holder[record_id]
            if "idPointer" in how and not self._has_id(record, how["idPointer"], record_id):
                return None, "wrong-record", f"the record under '{record_id}' has another id"
            return record, None, None
        if not isinstance(holder, list) or "idPointer" not in how:
            return None, "bindings-shape", f"'{name}' does not lead to a map of records, or to a list with an idPointer"
        matches = [record for record in holder if self._has_id(record, how["idPointer"], record_id)]
        if len(matches) > 1:
            return None, "ambiguous", f"'{name}' has {len(matches)} records with id '{record_id}'"
        return (matches[0], None, None) if matches else missing

    @staticmethod
    def _has_id(record, pointer, record_id):
        try:
            return same(follow(record, pointer), record_id)
        except LookupError:
            return False

    def entry(self, ref, record, entry_id):
        """Say what is wrong with a citation entry, or return None."""
        where = self.collections[ref["collection"]].get("citationEntries")
        if not where:
            return "entries-unbound", f"the bindings do not say where '{ref['collection']}' keeps its citation entries"
        try:
            entries = follow(record, where["pointer"])
        except LookupError:
            entries = []
        count = sum(self._has_id(e, where["idPointer"], entry_id) for e in entries) if isinstance(entries, list) else 0
        return None if count == 1 else ("entry-missing", f"record '{ref['id']}' has {count} citation entries '{entry_id}'")

    def check_files(self):
        """Check every bound file and id, for a bindings file on its own."""
        for name, collection in self.collections.items():
            how, where = collection["records"], join("/collections", name, "records")
            if how["type"] == "files":
                for record_id in how["files"]:
                    _, code, message = self.record({"collection": name, "id": record_id})
                    if code:
                        self.found.add("resolution", code, join(where, "files", record_id), message)
                continue
            contents, code, message = self.read(how)
            if code:
                self.found.add("resolution", code, where, message)
                continue
            ids = []
            try:
                holder = follow(contents, how["pointer"])
                ids = list(holder) if isinstance(holder, dict) else [follow(record, how["idPointer"]) for record in holder]
            except (LookupError, TypeError):
                self.found.add("resolution", "bindings-shape", where, "does not lead to records that all have an id")
            for record_id in dict.fromkeys(i for i in ids if isinstance(i, str)):
                _, code, message = self.record({"collection": name, "id": record_id})
                if code:
                    self.found.add("resolution", code, where, message)


# Consistency

class Question:
    """Checks one question that already has the right structure."""

    def __init__(self, doc, found, bindings=None):
        self.doc, self.found, self.bindings = doc, found, bindings
        self.links, self.values = [], []  # outside records and values in them, for the last check
        answer = doc["answer"]
        self.participants = self.index("/participants", doc.get("participants", []))
        self.facts = self.index("/facts", doc.get("facts", []))
        self.overrides = self.index("/overrides", doc.get("overrides", []))
        self.rolls = self.index("/rolls", doc.get("rolls", []))
        self.outcomes = self.index("/answer/outcomes", answer.get("outcomes", []))
        self.index("/answer/keyPoints", answer.get("keyPoints", []))
        self.blocks = self.index("/answer/explanation", answer["explanation"])
        calculations = [(join("/answer/explanation", b, "calculations", c), item)
                        for b, block in enumerate(answer["explanation"]) for c, item in enumerate(block.get("calculations", []))]
        self.calculations = {}
        for where, item in calculations:
            self.expect(item["id"] not in self.calculations, "duplicate-id", join(where, "id"), f"'{item['id']}' is already a calculation")
            self.calculations.setdefault(item["id"], item)
        self.done, self.results, self.inputs = set(), {}, {}

    def error(self, code, where, message):
        self.found.add("consistency", code, where, message)

    def warn(self, code, where, message, gate="consistency"):
        self.found.add(gate, code, where, message, "warning")

    def expect(self, good, code, where, message):
        if not good:
            self.error(code, where, message)
        return good

    def index(self, where, items):
        by_id = {}
        for number, item in enumerate(items):
            self.expect(item["id"] not in by_id, "duplicate-id", join(where, number, "id"), f"'{item['id']}' is used twice")
            by_id.setdefault(item["id"], item)
        return by_id

    def known(self, items, name, where, what):
        return self.expect(name in items, "unknown-id", where, f"there is no {what} '{name}'")

    def all_known(self, items, holder, field, where, what):
        for number, name in enumerate(holder.get(field, [])):
            self.known(items, name, join(where, field, number), what)

    def unique(self, keys, where, code, what):
        seen = set()
        for number, key in enumerate(keys):
            self.expect(key not in seen, code, join(where, number), f"the same {what} is listed twice")
            seen.add(key)

    def link(self, ref, where, use="reference"):
        self.links.append((ref, where, use))

    # Parts shared by several fields

    def check_pair(self, item, where):
        for field in ("subject", "object"):
            if field in item:
                self.known(self.participants, item[field], join(where, field), "participant")

    def check_value(self, value, unit, where, field="value"):
        if isinstance(value, dict):
            self.link(value, join(where, field))
        self.expect(unit is None or is_number(value), "unit-without-number", join(where, "unit"), "only a number can have a unit")

    def check_qualifiers(self, item, where):
        for number, qualifier in enumerate(item.get("qualifiers", [])):
            self.check_value(qualifier["value"], None, join(where, "qualifiers", number))

    def check_citation(self, citation, where):
        if "ref" in citation:
            self.links.append((citation["ref"], join(where, "ref"), ("entry", citation["entry"]) if "entry" in citation else "reference"))

    def check_citations(self, item, where):
        citations = item.get("references", [])
        for number, citation in enumerate(citations):
            self.check_citation(citation, join(where, "references", number))
        self.unique([frozen({k: v for k, v in c.items() if k != "role"}) for c in citations], join(where, "references"),
                    "duplicate-citation", "citation")

    def check_adjudication(self, item, where):
        ruling = item.get("adjudication")
        if ruling:
            where = join(where, "adjudication")
            self.all_known(self.facts, ruling, "factIds", where, "fact")
            for number, choice in enumerate(ruling.get("alternatives", [])):
                self.all_known(self.outcomes, choice, "outcomeIds", join(where, "alternatives", number), "outcome")

    # What the learner sees

    def check_situation(self):
        doc = self.doc
        for number, person in enumerate(doc.get("participants", [])):
            where = join("/participants", number)
            if "record" in person:
                self.link(person["record"], join(where, "record"), "input")
            self.expect("count" not in person or person.get("kind") == "group", "count-without-group", join(where, "count"),
                        "only a participant of kind 'group' has a count")
        materials = doc.get("materials", [])
        for number, material in enumerate(materials):
            self.link(material["ref"], join("/materials", number, "ref"), "input")
        self.unique([frozen(m["ref"]) for m in materials], "/materials", "duplicate-reference", "record")
        for number, fact in enumerate(doc.get("facts", [])):
            where = join("/facts", number)
            self.check_pair(fact, where)
            self.check_value(fact["value"], fact.get("unit"), where)
            self.check_qualifiers(fact, where)
        for number, roll in enumerate(doc.get("rolls", [])):
            self.check_roll(roll, join("/rolls", number))
        self.check_overrides()

    def check_roll(self, roll, where):
        if "participantId" in roll:
            self.known(self.participants, roll["participantId"], join(where, "participantId"), "participant")
        self.index(join(where, "results"), roll["results"])
        self.check_qualifiers(roll, where)
        die = roll["die"]
        for number, result in enumerate(roll["results"]):
            value = result["value"]
            if die["kind"] == "integer":
                possible = isinstance(value, int) and 1 <= value <= die["sides"]
            else:
                possible = any(same(value, face) for face in die["faces"])
            self.expect(possible, "impossible-roll", join(where, "results", number, "value"), f"this die cannot show {show(value)}")
        hint = REVEALING.search(roll["purpose"])
        if hint:
            self.warn("revealing-roll", join(where, "purpose"), f"'{hint.group()}' may give away the answer")

    def check_overrides(self):
        targets = {}
        for number, item in enumerate(self.doc.get("overrides", [])):
            where, target = join("/overrides", number), item["target"]
            self.all_known(self.facts, item, "factIds", where, "fact")
            self.check_citations(item, where)
            self.check_value(item["effective"], item.get("unit"), where, "effective")
            if "baseline" in item:
                self.expect(not same(item["baseline"], item["effective"]), "override-without-change", join(where, "effective"),
                            "the effective value is the same as the baseline")
                self.expect(type(item["baseline"]) is type(item["effective"]) or is_number(item["baseline"]) and is_number(item["effective"]),
                            "value-type", join(where, "effective"), "the baseline and the effective value have different types")
            if not self.known(self.participants, item["participantId"], join(where, "participantId"), "participant"):
                continue
            ref = target.get("ref") or self.participants[item["participantId"]].get("record")
            if not self.expect(ref, "no-record", join(where, "target"), "the participant has no record, so state the value as a fact"):
                continue
            if "ref" in target:
                self.link(ref, join(where, "target", "ref"), "input")
            key = (item["participantId"], frozen(ref), target["pointer"])
            self.expect(key not in targets, "duplicate-override", join(where, "target"), "this value is already overridden")
            targets.setdefault(key, item["id"])
            self.values.append({"ref": ref, "pointer": target["pointer"], "assert": target.get("assert"), "where": join(where, "target"),
                                "value": item.get("baseline"), "override": True})
        self.targets = targets

    # The answer

    def check_answer(self):
        answer = self.doc["answer"]
        links = self.doc.get("metadata", {}).get("links", [])
        for number, item in enumerate(links):
            self.link(item["ref"], join("/metadata/links", number, "ref"))
            self.check_qualifiers(item, join("/metadata/links", number))
        self.unique([(frozen(item["ref"]), item["role"]) for item in links], "/metadata/links", "duplicate-link", "record and role")
        earlier = set()
        for number, block in enumerate(answer["explanation"]):
            where = join("/answer/explanation", number)
            self.check_citations(block, where)
            for index, item in enumerate(block.get("calculations", [])):
                self.check_calculation(item, join(where, "calculations", index))
            self.check_basis(block.get("basis", {}), join(where, "basis"), earlier)
            for index, quote in enumerate(block.get("quotes", [])):
                here = join(where, "quotes", index, "reference")
                self.check_citation(quote["reference"], here)
                self.expect({"entry", "locator"} & set(quote["reference"]), "quote-without-place", here,
                            "a quotation needs an entry or a locator")
            earlier.add(block["id"])
        for number, outcome in enumerate(answer.get("outcomes", [])):
            self.check_outcome(outcome, join("/answer/outcomes", number))
        for number, point in enumerate(answer.get("keyPoints", [])):
            self.all_known(self.blocks, point, "blockIds", join("/answer/keyPoints", number), "block")
        for number, change in enumerate(answer.get("counterfactuals", [])):
            self.check_citations(change, join("/answer/counterfactuals", number))
        self.check_adjudication(answer, "/answer")

    def check_basis(self, basis, where, earlier):
        self.all_known(self.facts, basis, "factIds", where, "fact")
        self.all_known(self.overrides, basis, "overrideIds", where, "override")
        self.all_known(self.rolls, basis, "rollIds", where, "roll")
        for number, ref in enumerate(basis.get("records", [])):
            self.link(ref, join(where, "records", number))
        for field, items, before, what in (("calculationIds", self.calculations, self.done, "calculation"),
                                           ("blockIds", self.blocks, earlier, "block")):
            for number, name in enumerate(basis.get(field, [])):
                here = join(where, field, number)
                if self.known(items, name, here, what):
                    self.expect(name in before, "later-reference", here, f"{what} '{name}' does not come before this step")

    def check_outcome(self, outcome, where):
        self.check_pair(outcome, where)
        self.check_qualifiers(outcome, where)
        self.check_adjudication(outcome, where)
        self.all_known(self.blocks, outcome, "blockIds", where, "block")
        self.all_known(self.calculations, outcome, "calculationIds", where, "calculation")
        condition, effect = outcome.get("condition", {}), outcome.get("effect", {})
        if "calculationId" in condition:
            here, name = join(where, "condition", "calculationId"), condition["calculationId"]
            if self.known(self.calculations, name, here, "calculation"):
                result = self.calculations[name]["result"]["value"]
                if self.expect(isinstance(result, bool), "value-type", here, "a condition needs a calculation that is true or false"):
                    self.expect(condition["state"] == ("met" if result else "not-met"), "condition-mismatch", join(where, "condition", "state"),
                                f"the calculation is {show(result)}, but the condition is '{condition['state']}'")
        if effect.get("type") in ("value", "applied", "removed") and "value" in effect:
            self.check_value(effect["value"], effect.get("unit"), join(where, "effect"))
        if "from" in effect:
            self.expect(Fraction(effect["from"]) + Fraction(effect["amount"]) == Fraction(effect["to"]), "change-mismatch", join(where, "effect", "to"),
                        f"{show(effect['from'])} changed by {show(effect['amount'])} is not {show(effect['to'])}")
        used = [(name, join(where, "calculationIds", i)) for i, name in enumerate(outcome.get("calculationIds", []))]
        if "calculationId" in effect:
            here, name = join(where, "effect", "calculationId"), effect["calculationId"]
            if self.known(self.calculations, name, here, "calculation"):
                used.append((name, here))
                result = self.calculations[name]["result"]
                stated = effect["value"] if effect["type"] == "value" else abs(effect["amount"])
                self.expect(same(stated, result["value"]), "effect-mismatch", here, f"the outcome says {show(stated)}, and the calculation {show(result['value'])}")
                self.same_unit(effect.get("unit"), result.get("unit"), here)
        if condition.get("state", "met") == "met":
            for name, here in used:
                if name in self.calculations:
                    self.expect(self.calculations[name]["use"] == "applied", "alternative-used", here,
                                f"calculation '{name}' is an alternative, but this outcome is part of the ruling")

    # Calculations

    def same_unit(self, left, right, where):
        self.expect(left is None or right is None or left == right, "unit-mismatch", where, f"'{left}' and '{right}' need an explicit conversion")

    def check_calculation(self, item, where):
        self.inputs[item["id"]] = {"overrides": set(), "baselines": set(), "facts": set()}
        before = len(self.found)
        try:
            result, unit = getattr(self, "run_" + item["method"])(item, where)
        except ArithmeticError as error:
            self.error("arithmetic", where, str(error))
            result, unit = None, None
        self.check_qualifiers(item, where)
        stated, inputs = item["result"], self.inputs[item["id"]]
        self.check_value(stated["value"], stated.get("unit"), join(where, "result"))
        # A result is compared only when every input was sound, so that one mistake gives one finding
        if result is not None and len(self.found) == before:
            self.expect(same(result, stated["value"]), "result-mismatch", join(where, "result", "value"),
                        f"the calculation gives {show(result)}, not {show(stated['value'])}")
            self.same_unit(unit, stated.get("unit"), join(where, "result", "unit"))
        if "derivesOverride" in item:
            here, name = join(where, "derivesOverride"), item["derivesOverride"]
            if self.known(self.overrides, name, here, "override"):
                self.expect(name not in inputs["overrides"], "circular-override", here, "the calculation already uses this override")
                self.expect(same(stated["value"], self.overrides[name]["effective"]), "override-mismatch", here,
                            f"the result is not the effective value {show(self.overrides[name]['effective'])}")
        if item["method"] in ("arithmetic", "dice"):
            for name in sorted(inputs["overrides"]):
                twice = name in inputs["baselines"] or inputs["facts"] & set(self.overrides[name].get("factIds", []))
                if twice:
                    self.warn("override-twice", where, f"uses override '{name}' together with its baseline or a fact it already includes")
        self.done.add(item["id"])

    def operand(self, operand, where, user, may_use_alternative=False):
        """Check one input against its source and return its value."""
        value, source, here = operand["value"], operand["source"], join(where, "source")
        inputs, kind = self.inputs[user["id"]], source["type"]
        self.check_value(value, operand.get("unit"), where)
        stored = unit = None
        if kind == "die":
            result = self.die(source, here)
            stored = result and result["value"]
        elif kind == "fact":
            if self.known(self.facts, source["factId"], join(here, "factId"), "fact"):
                fact = self.facts[source["factId"]]
                stored, unit = fact["value"], fact.get("unit")
                inputs["facts"].add(source["factId"])
        elif kind == "override":
            if self.known(self.overrides, source["overrideId"], join(here, "overrideId"), "override"):
                item = self.overrides[source["overrideId"]]
                stored, unit = item["effective"], item.get("unit")
                inputs["overrides"].add(source["overrideId"])
        elif kind == "calculation":
            name = source["calculationId"]
            if self.known(self.calculations, name, join(here, "calculationId"), "calculation") and \
                    self.expect(name in self.done, "later-reference", here, f"calculation '{name}' does not come before this one"):
                earlier = self.calculations[name]
                stored, unit = earlier["result"]["value"], earlier["result"].get("unit")
                for group, names in self.inputs[name].items():
                    inputs[group] |= names
                self.expect(user["use"] == "alternative" or earlier["use"] == "applied" or may_use_alternative, "alternative-used", here,
                            f"calculation '{name}' is an alternative, but this one is applied")
        elif kind == "record":
            self.record_source(operand, source, here, inputs)
        elif "reference" in source:
            self.check_citation(source["reference"], join(here, "reference"))
        if stored is not None:
            self.expect(same(stored, value), "value-mismatch", join(where, "value"), f"the source has {show(stored)}, not {show(value)}")
            self.same_unit(operand.get("unit"), unit, join(where, "unit"))
        return value

    def record_source(self, operand, source, where, inputs):
        owner = source.get("participantId")
        ref = source.get("ref")
        if owner is not None:
            if not self.known(self.participants, owner, join(where, "participantId"), "participant"):
                return
            ref = self.participants[owner].get("record")
            if not self.expect(ref, "no-record", join(where, "participantId"), f"participant '{owner}' has no record"):
                return
        else:
            self.link(ref, join(where, "ref"), "input")
        replaced = [name for (person, record, pointer), name in self.targets.items()
                    if record == frozen(ref) and pointer == source["pointer"] and owner in (None, person)]
        if replaced and "baseline" not in source:
            self.error("override-ignored", where, f"override '{replaced[0]}' replaces this value. Use it, or set baseline to true")
        self.expect(replaced or "baseline" not in source, "nothing-overridden", join(where, "baseline"), "no override replaces this value")
        inputs["baselines"].update(replaced)
        self.values.append({"ref": ref, "pointer": source["pointer"], "assert": source.get("assert"), "where": where,
                            "value": operand["value"], "override": False})

    def die(self, ref, where):
        if not self.known(self.rolls, ref["rollId"], join(where, "rollId"), "roll"):
            return None
        results = {r["id"]: r for r in self.rolls[ref["rollId"]]["results"]}
        return results[ref["resultId"]] if self.known(results, ref["resultId"], join(where, "resultId"), "result") else None

    def number(self, value, where):
        if not is_number(value):
            raise ArithmeticError(f"{show(value)} is not a number")
        return Fraction(value)

    def run_arithmetic(self, item, where):
        total, unit = None, None
        for number, step in enumerate(item["steps"]):
            here, operation = join(where, "steps", number), step["operation"]
            if (operation == "start") != (number == 0):
                raise ArithmeticError("'start' must be the first step and only the first")
            value = self.number(self.operand(step["operand"], join(here, "operand"), item), here)
            other = step["operand"].get("unit")
            if operation in ("multiply", "divide"):
                unit = None if other else unit  # a new unit that only the author can name
            else:
                self.same_unit(unit, other, join(here, "operand"))
                unit = unit or other
            if operation in ("start", "set"):
                total = value
            elif operation == "add":
                total += value
            elif operation == "subtract":
                total -= value
            elif operation == "multiply":
                total *= value
            elif operation == "divide":
                if value == 0:
                    raise ArithmeticError("division by zero")
                total /= value
            elif operation == "at-least":
                total = max(total, value)
            elif operation == "at-most":
                total = min(total, value)
            if "round" in step:
                size = Fraction(step["round"]["multipleOf"])
                total = size * (math.floor if step["round"]["direction"] == "down" else math.ceil)(total / size)
        return total, unit

    def run_dice(self, item, where):
        pool = []

        def remove(ref, here):
            key = (ref["rollId"], ref["resultId"])
            if self.die(ref, here) is None:
                return None
            if key not in pool:
                raise ArithmeticError(f"die '{key[1]}' of roll '{key[0]}' is not among the dice that count")
            pool.remove(key)
            return key

        def add(roll, result):
            if (roll, result) in pool:
                raise ArithmeticError(f"die '{result}' of roll '{roll}' counts twice")
            pool.append((roll, result))

        for number, ref in enumerate(item["pool"]):
            here = join(where, "pool", number)
            if not self.known(self.rolls, ref["rollId"], join(here, "rollId"), "roll"):
                return None, None
            if "resultId" in ref:
                if self.die(ref, here) is None:
                    return None, None
                add(ref["rollId"], ref["resultId"])
            else:
                for result in self.rolls[ref["rollId"]]["results"]:
                    add(ref["rollId"], result["id"])
        gone = set()
        for number, change in enumerate(item.get("replace", [])):
            here = join(where, "replace", number)
            old, new = remove(change["result"], join(here, "result")), self.die(change["with"], join(here, "with"))
            if old is None or new is None:
                return None, None
            gone.add(old)
            key = (change["with"]["rollId"], change["with"]["resultId"])
            if key in gone:
                raise ArithmeticError(f"die '{key[1]}' of roll '{key[0]}' was already replaced")
            add(*key)
        for number, change in enumerate(item.get("exclude", [])):
            if remove(change["result"], join(where, "exclude", number, "result")) is None:
                return None, None
        if "select" in item:
            chosen = [remove(ref, join(where, "select", number)) for number, ref in enumerate(item["select"])]
            if None in chosen:
                return None, None
            pool = chosen
        values = [next(r["value"] for r in self.rolls[roll]["results"] if r["id"] == result) for roll, result in pool]
        if not values:
            raise ArithmeticError("no dice are left")
        if item["aggregate"] == "single":
            if len(values) != 1:
                raise ArithmeticError(f"{len(values)} dice are left, not one")
            return values[0], None
        numbers = [self.number(value, where) for value in values]
        return {"sum": sum, "highest": max, "lowest": min}[item["aggregate"]](numbers), None

    def run_comparison(self, item, where):
        left, right = (self.operand(item[side], join(where, side), item) for side in ("left", "right"))
        self.same_unit(item["left"].get("unit"), item["right"].get("unit"), where)
        if is_number(left) and is_number(right):
            left, right = Fraction(left), Fraction(right)
            return {"eq": left == right, "ne": left != right, "lt": left < right, "le": left <= right,
                    "gt": left > right, "ge": left >= right}[item["operator"]], None
        if type(left) is not type(right) or item["operator"] not in ("eq", "ne"):
            raise ArithmeticError(f"{show(left)} and {show(right)} cannot be compared with '{item['operator']}'")
        return (left == right) == (item["operator"] == "eq"), None

    def run_selection(self, item, where):
        index, unit = item["selectedIndex"], None
        if index >= len(item["candidates"]):
            raise ArithmeticError(f"there is no candidate {index}")
        values = []
        for number, candidate in enumerate(item["candidates"]):
            values.append(self.operand(candidate, join(where, "candidates", number), item, may_use_alternative=number != index))
            self.same_unit(unit, candidate.get("unit"), join(where, "candidates", number))
            unit = unit or candidate.get("unit")
        if len({"number" if is_number(value) else type(value) for value in values}) > 1:
            raise ArithmeticError("the candidates are of different types")
        if item["criterion"] != "specified":
            numbers = [self.number(value, where) for value in values]
            if numbers[index] != (max if item["criterion"] == "highest" else min)(numbers):
                raise ArithmeticError(f"candidate {index} is not the {item['criterion']}")
        return values[index], unit

    # Outside records

    def check_links(self):
        if self.bindings is None:
            return
        broken = set()

        def fail(code, where, message):
            self.found.add("resolution", code, where, message)

        for ref, where, use in self.links:
            record, code, message = self.bindings.record(ref)
            if code:
                broken.add(frozen(ref))
                fail(code, where, message)
            elif use == "input" and isinstance(record, dict) and record.get("format") == QUESTION:
                fail("question-as-input", where, "another question cannot supply facts or numbers")
            elif isinstance(use, tuple):
                problem = self.bindings.entry(ref, record, use[1])
                if problem:
                    fail(problem[0], where, problem[1])
        for item in self.values:
            if frozen(item["ref"]) in broken:
                continue
            record, where, claim = self.bindings.record(item["ref"])[0], item["where"], item["assert"]
            if claim:
                try:
                    actual = follow(record, claim["pointer"])
                except LookupError:
                    actual = None
                if not is_scalar(actual) or not same(actual, claim["value"]):
                    fail("wrong-target", join(where, "assert"), f"expected {show(claim['value'])} at {claim['pointer']}, found {show(actual)}")
                    continue
            try:
                stored = follow(record, item["pointer"])
            except LookupError:
                if not item["override"] or item["value"] is not None:
                    fail("pointer-missing", join(where, "pointer"), f"nothing at {item['pointer']}")
                continue
            if not is_scalar(stored):
                fail("pointer-target", join(where, "pointer"), "leads to a list, an object or null, not to a single value")
            elif item["value"] is None:
                fail("baseline-missing", where, f"the record has {show(stored)}, so the override must state it as the baseline")
            elif not same(stored, item["value"]):
                fail("record-mismatch", where, f"the record has {show(stored)}, not {show(item['value'])}")
            elif not claim and crosses_list(record, item["pointer"]):
                self.warn("unprotected-position", where, "the pointer goes through a list, so an assert should say what is expected there", "resolution")


# Whole files

def check(data, bindings=None):
    """Check the bytes of one file. Return its findings and the state of each check."""
    found = Findings()
    state = dict.fromkeys(GATES, "not-evaluated")
    try:
        doc = parse(data)
    except ValueError as error:
        found.add("structure", "json", "", f"not usable JSON: {error}")
        state["structure"] = "fail"
        return found, state
    form = check_structure(doc, found)
    if any(f["code"] == "unsupported-version" for f in found):
        state["structure"] = "unsupported-version"
        return found, state
    state["structure"] = "fail" if found else "pass"
    if found or form != QUESTION:
        return found, state
    question = Question(doc, found, bindings)
    question.check_situation()
    question.check_answer()
    state["consistency"] = "fail" if found.failed("consistency") else "pass"
    if bindings is not None or not question.links:
        question.check_links()
        state["resolution"] = "fail" if found.failed("resolution") or bindings is not None and bindings.found else "pass"
    return found, state


def dependencies(doc):
    question = Question(doc, Findings())
    question.check_situation()
    question.check_answer()
    records = {}
    for ref, _, _ in question.links:
        records.setdefault((ref["collection"], ref["id"]), set())
    for value in question.values:
        records.setdefault((value["ref"]["collection"], value["ref"]["id"]), set()).add(value["pointer"])
    return [{"collection": c, "id": i, "pointers": sorted(p)} for (c, i), p in sorted(records.items())]


def check_file(path, options, bindings):
    data = Path(path).read_bytes()
    found, state = check(data, bindings)
    if state["structure"] == "pass" and state["consistency"] == "not-evaluated":  # a bindings file
        own = Bindings(path, options.root)
        own.check_files()
        found, state = own.found, {"structure": "pass", "consistency": "not-evaluated", "resolution": "fail" if own.found else "pass"}
    return found, state


def main(arguments):
    parser = argparse.ArgumentParser(usage=__doc__, add_help=False)
    parser.add_argument("files", nargs="*")
    parser.add_argument("--bindings")
    parser.add_argument("--root")
    for flag in ("--require-resolved", "--json", "--learner-view", "--dependencies", "--self-test", "--help"):
        parser.add_argument(flag, action="store_true")
    options = parser.parse_args(arguments)
    if options.self_test:
        return self_test()
    if options.help or not options.files:
        print(__doc__)
        return 0 if options.help else 2
    bindings = Bindings(options.bindings, options.root) if options.bindings else None
    if bindings and bindings.found:
        for finding in bindings.found:
            print(f"bindings {finding['path']}: {finding['message']} [{finding['code']}]", file=sys.stderr)
        return 2 if any(f["code"] == "unsupported-version" for f in bindings.found) else 1
    worst, reports = 0, []
    for path in options.files:
        try:
            found, state = check_file(path, options, bindings)
        except OSError as error:
            print(f"cannot read {path}: {error.strerror}", file=sys.stderr)
            return 2
        if options.learner_view or options.dependencies:
            if state["consistency"] != "pass":
                print(f"{path} did not pass the first two checks", file=sys.stderr)
                return 1
            view = dependencies(load(path)) if options.dependencies else {
                name: value for name, value in json.loads(Path(path).read_text(encoding="utf-8")).items() if name in LEARNER_FIELDS}
            print(json.dumps(view, indent=2, ensure_ascii=False))
            continue
        if state["structure"] == "unsupported-version":
            code = 2
        elif "fail" in state.values():
            code = 1
        else:
            code = 3 if options.require_resolved and state["resolution"] != "pass" else 0
        worst = worst if worst == 1 else code if code == 1 else max(worst, code)
        reports.append({"file": path, "checks": state, "findings": found})
        if not options.json:
            print(f"{'ok  ' if code == 0 else 'FAIL'} {path}  " + ", ".join(f"{gate}: {state[gate]}" for gate in GATES))
            for f in found:
                print(f"     {'warning: ' if f['severity'] == 'warning' else ''}{f['path'] or '/'}: {f['message']} [{f['code']}]")
    if options.json:
        print(json.dumps(reports, indent=2, ensure_ascii=False))
    return worst


# Self-test

def apply_changes(doc, changes):
    """Apply 'add', 'replace' and 'remove' operations, as in JSON Patch (RFC 6902)."""
    doc = copy.deepcopy(doc)
    for change in changes:
        parent, _, last = change["path"].rpartition("/")
        node, name = follow(doc, parent), last.replace("~1", "/").replace("~0", "~")
        if isinstance(node, list):
            name = len(node) if name == "-" else int(name)
        if change["op"] == "add":
            node.insert(name, change["value"]) if isinstance(node, list) else node.update({name: change["value"]})
            continue
        node[name]  # must already be there
        if change["op"] == "replace":
            node[name] = change["value"]
        else:
            del node[name]
    return doc


def rehash(folder):
    """Bind the files as they are now, as an author would after a deliberate change."""
    path = folder / "bindings.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    for collection in doc["collections"].values():
        how = collection["records"]
        for entry in how["files"].values() if how["type"] == "files" else [how]:
            entry["sha256"] = hashlib.sha256((folder / entry["path"]).read_bytes()).hexdigest()
    path.write_text(json.dumps(doc), encoding="utf-8")


def self_test():
    """Every example must be clean, and every case must give exactly the finding it names."""
    failed = 0
    examples = sorted(p for p in EXAMPLES.glob("*.json") if p.name != "bindings.json")
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    own = Bindings(EXAMPLES / "bindings.json")
    own.check_files()

    def report(name, good, detail):
        nonlocal failed
        failed += not good
        print(f"{'ok  ' if good else 'FAIL'} {name}: {detail}")

    report("examples/bindings.json", not own.found, own.found[0]["message"] if own.found else "valid")
    for path in examples:
        found, state = check(path.read_bytes(), own)
        report(f"examples/{path.name}", not found and set(state.values()) == {"pass"}, found[0]["message"] if found else "valid")
        # What a learner sees must make sense, and pass, without the answer
        view = {k: v for k, v in load(path).items() if k in LEARNER_FIELDS}
        view["answer"] = {"ruling": "-", "explanation": [{"id": "-", "title": "-", "text": "-"}]}
        found = Findings()
        question = Question(view, found, own)
        question.check_situation()
        question.check_links()
        report(f"learner view of {path.name}", not found, found[0]["message"] if found else "stands alone")
    for case in cases:
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder) / "examples"
            shutil.copytree(EXAMPLES, folder)
            for name, target in case.get("symlinks", {}).items():
                (folder / name).unlink()
                (folder / name).symlink_to(target)
            for name, changes in {case["base"]: case.get("changes", []), **case.get("files", {})}.items():
                if isinstance(changes, str):  # the whole contents
                    (folder / name).write_text(changes, encoding="utf-8")
                    continue
                text = json.dumps(apply_changes(json.loads((folder / name).read_text(encoding="utf-8")), changes))
                if name == case["base"] and "replaceText" in case:
                    old, new = case["replaceText"]
                    if text.count(old) != 1:
                        raise ValueError(f"{case['name']}: the text to replace must appear once")
                    text = text.replace(old, new)
                if changes or "replaceText" in case:
                    (folder / name).write_text(text, encoding="utf-8")
            if case.get("rehash"):
                rehash(folder)
            bindings = None if case.get("unbound") else Bindings(folder / "bindings.json")
            if case["base"] == "bindings.json":
                bindings.check_files()
                found, state = bindings.found, {"resolution": "fail" if bindings.found else "pass"}
            else:
                found, state = check((folder / case["base"]).read_bytes(), bindings)
                found = Findings([*(bindings.found if bindings else []), *found])
        wanted, message = case["expect"], case.get("message", "")
        if wanted == "valid":
            good = not found and state["resolution"] == case.get("resolution", "pass")
        else:
            # One structural mistake can be reported in several ways. The other checks must report only the one named.
            hit = any if wanted == "schema" else all
            good = bool(found) and all(f["code"] == wanted for f in found) and hit(message in f["message"] for f in found) \
                and ("path" not in case or any(f["path"] == case["path"] for f in found))
        report(case["name"], good, "; ".join(f"{f['path']} {f['message'][:110]} [{f['code']}]" for f in found[:3]) or "valid")
    print(f"{len(examples)} examples, {len(cases)} cases, {failed} failed")
    return int(bool(failed))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
