#!/usr/bin/env python3
"""Check Open Rules Question JSON files for 5e (2024), and the bindings that go with them.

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
section 12) and resolution (links to outside records). Whether a ruling is right
under the 2024 rules is not checked. Nothing is ever fetched or changed.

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
QUESTION, BINDINGS = "orqjson", "orqjson-bindings"
FILES = {QUESTION: "question.schema.json", BINDINGS: "bindings.schema.json"}
VERSIONS = ("0.1.0",)
MAX_BYTES, MAX_DIGITS, MAX_EXPONENT = 20_000_000, 40, 30
GATES = ("structure", "consistency", "resolution")
LEARNER_FIELDS = ("format", "schemaVersion", "ruleset", "id", "revision", "title", "scenario", "prompt",
                  "participants", "materials", "facts", "rolls", "overrides", "license", "authors", "attribution", "copyright", "sourceUrl")
# Words in the label of a roll that suggest how it turned out
REVEALING = re.compile(r"\b(success\w*|succeeded|fail(ed|ure)|discarded|dropped|ignored|selected|chosen|kept|applied|used|unused|winning|losing)\b", re.I)

# What a true comparison means for each kind of result
FAVORABLE = {"check-result": {"success"}, "save-result": {"success"}, "attack-result": {"hit", "critical-hit"}, "eligibility": {"permitted", "optional"}}
# What the 2024 rules use. Homebrew may go beyond it, so a value outside gives a warning and not an error
USUAL = {"level": (1, 20), "exhaustion-level": (0, 6), "proficiency-bonus": (2, 9), "ability-score": (1, 30)}
QUOTES = str.maketrans("\u2018\u2019\u201c\u201d", "''\"\"")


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


def list_entries(doc, pointer):
    """The pointers to every list entry that a pointer passes through, outermost first."""
    node, here, entries = doc, "", []
    for part in pointer.split("/")[1:]:
        here += "/" + part
        if isinstance(node, list):
            entries.append(here)
        node = step_into(node, part)
    return entries


def unprotected(doc, pointer, assertions):
    """The list entries on the way that no assertion identifies. An assertion speaks only for the innermost entry it is in."""
    entries = list_entries(doc, pointer)
    covered = set()
    for claim in assertions:
        around = [entry for entry in entries if (claim["pointer"] + "/").startswith(entry + "/")]
        covered.update(around[-1:])
    return [entry for entry in entries if entry not in covered]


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


def plain(value):
    """Text without differences that only typography makes: letter case, spacing and curly quotation marks."""
    if not isinstance(value, str):
        return value
    return " ".join(value.translate(QUOTES).split()).casefold()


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
            self.check_names()

    @property
    def collections(self):
        return {collection["name"]: collection for collection in self.doc.get("collections", [])}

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
        collection = self.collections[name]
        if "file" in collection:
            return self._from_file(collection, record_id)
        entry = next((entry for entry in collection["records"] if entry["id"] == record_id), None)
        if entry is None:
            return None, "record-missing", f"'{name}' has no record '{record_id}'"
        record, code, message = self.read(entry)
        if code:
            return None, code, message
        code, message = self._stated(collection, record, f"'{record_id}'", ("format", "schemaVersion"))
        if code:
            return None, code, message
        return self._confirm(collection, record, record_id)

    @staticmethod
    def _stated(collection, contents, what, fields):
        """A file that states its own format or version must state the one that was bound. Return (error code, message)."""
        for field in fields:
            stated = contents.get(field) if isinstance(contents, dict) else None
            if isinstance(stated, str) and field in collection and stated != collection[field]:
                return "wrong-version" if field == "version" else "wrong-format", \
                    f"{what} has {field} '{stated}', and '{collection['name']}' is bound as '{collection[field]}'"
        return None, None

    def _confirm(self, collection, record, record_id):
        if "idPointer" in collection and not self._has_id(record, collection["idPointer"], record_id):
            return None, "wrong-record", f"the record bound as '{record_id}' has another id"
        return record, None, None

    def holder(self, collection):
        """Return (contents, error code, message) for the one file that holds every record."""
        contents, code, message = self.read(collection["file"])
        if not code:
            code, message = self._stated(collection, contents, collection["file"]["path"], ("format", "schemaVersion", "version"))
        return (None, code, message) if code else (contents, None, None)

    def _from_file(self, collection, record_id):
        contents, code, message = self.holder(collection)
        if code:
            return None, code, message
        try:
            holder = follow(contents, collection["file"]["pointer"])
        except LookupError:
            holder = None
        missing = None, "record-missing", f"'{collection['name']}' has no record '{record_id}'"
        if isinstance(holder, dict):
            return self._confirm(collection, holder[record_id], record_id) if record_id in holder else missing
        if not isinstance(holder, list) or "idPointer" not in collection:
            return None, "bindings-shape", f"'{collection['name']}' does not lead to a map of records, or to a list with an idPointer"
        matches = [record for record in holder if self._has_id(record, collection["idPointer"], record_id)]
        if len(matches) > 1:
            return None, "ambiguous", f"'{collection['name']}' has {len(matches)} records with id '{record_id}'"
        return (matches[0], None, None) if matches else missing

    @staticmethod
    def _has_id(record, pointer, record_id):
        try:
            return same(follow(record, pointer), record_id)
        except LookupError:
            return False

    def entry(self, ref, record, entry_id):
        """Return (printed location, error code, message) for the citationId of a citation."""
        where = self.collections[ref["collection"]].get("citations")
        if not where:
            return None, "citations-unbound", f"the bindings do not say where '{ref['collection']}' lists printed locations"
        try:
            entries = follow(record, where["pointer"])
        except LookupError:
            entries = []
        matches = [e for e in entries if self._has_id(e, where["idPointer"], entry_id)] if isinstance(entries, list) else []
        if len(matches) != 1:
            return None, "citation-missing", f"record '{ref['id']}' has {len(matches)} printed locations '{entry_id}'"
        try:
            place = follow(matches[0], where.get("locatorPointer", ""))
        except LookupError:
            place = None
        return place if isinstance(place, dict) else {}, None, None

    def check_names(self):
        """Names and ids that are listed twice, which a schema cannot see."""
        names = set()
        for number, collection in enumerate(self.doc.get("collections", [])):
            where, ids = join("/collections", number), set()
            if collection["name"] in names:
                self.found.add("consistency", "duplicate-id", join(where, "name"), f"collection '{collection['name']}' is listed twice")
            names.add(collection["name"])
            for index, entry in enumerate(collection.get("records", [])):
                if entry["id"] in ids:
                    self.found.add("consistency", "duplicate-id", join(where, "records", index, "id"), f"record '{entry['id']}' is listed twice")
                ids.add(entry["id"])

    def check_files(self):
        """Check every bound file and id, for a bindings file on its own."""
        if self.found:
            return
        for number, collection in enumerate(self.doc.get("collections", [])):
            where = join("/collections", number)
            if "records" in collection:
                for index, entry in enumerate(collection["records"]):
                    _, code, message = self.record({"collection": collection["name"], "id": entry["id"]})
                    if code:
                        self.found.add("resolution", code, join(where, "records", index), message)
                continue
            contents, code, message = self.holder(collection)
            if code:
                self.found.add("resolution", code, join(where, "file"), message)
                continue
            ids = []
            try:
                holder = follow(contents, collection["file"]["pointer"])
                ids = list(holder) if isinstance(holder, dict) else [follow(record, collection["idPointer"]) for record in holder]
            except (LookupError, TypeError):
                self.found.add("resolution", "bindings-shape", join(where, "file"), "does not lead to records that all have an id")
            for record_id in dict.fromkeys(i for i in ids if isinstance(i, str)):
                _, code, message = self.record({"collection": collection["name"], "id": record_id})
                if code:
                    self.found.add("resolution", code, join(where, "file"), message)


# Consistency

class Question:
    """Checks one question that already has the right structure."""

    def __init__(self, doc, found, bindings=None):
        self.doc, self.found, self.bindings = doc, found, bindings
        self.links, self.values, self.marks = [], [], []  # outside records, values in them, and identities to confirm
        answer = doc["answer"]
        self.participants = self.index("/participants", doc.get("participants", []))
        self.materials = self.index("/materials", doc.get("materials", []))
        self.facts = self.index("/facts", doc.get("facts", []))
        self.rolls = self.index("/rolls", doc.get("rolls", []))
        self.given = self.index("/overrides", doc.get("overrides", []))
        self.overrides = {**self.given}
        self.index("/answer/overrides", answer.get("overrides", []), self.overrides)
        self.index("/answer/outcomes", answer.get("outcomes", []))
        self.index("/answer/keyPoints", answer.get("keyPoints", []))
        self.explanations = self.index("/answer/explanations", answer["explanations"])
        self.calculations = {}
        for number, block in enumerate(answer["explanations"]):
            self.index(join("/answer/explanations", number, "calculations"), block.get("calculations", []), self.calculations)
        self.targets = []  # (participant, pointer, override id)
        self.replaced = {}  # die that no longer counts: die that replaced it
        self.done, self.inputs = set(), {}

    def error(self, code, where, message):
        self.found.add("consistency", code, where, message)

    def warn(self, code, where, message, gate="consistency"):
        self.found.add(gate, code, where, message, "warning")

    def expect(self, good, code, where, message):
        if not good:
            self.error(code, where, message)
        return good

    def index(self, where, items, by_id=None):
        by_id = {} if by_id is None else by_id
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

    def check_pages(self, item, where):
        if "endPage" in item:
            self.expect(item["endPage"] > item["page"], "page-range", join(where, "endPage"), "the last page must be higher than the first")

    def check_place(self, item, where):
        """Follow the outside link of a participant or a material, and the part of the record it names."""
        field = "record" if "record" in item else "ref"
        if field in item:
            self.link(item[field], join(where, field), "input")
            if "pointer" in item:
                self.marks.append((item[field], "", item["pointer"], item.get("assertions", []), where))

    def owner(self, participant):
        """The record of a participant, and where the participant is inside it."""
        person = self.participants[participant]
        return person.get("record"), person.get("pointer", "")

    # What the learner sees

    def check_situation(self):
        doc = self.doc
        for number, person in enumerate(doc.get("participants", [])):
            where = join("/participants", number)
            self.check_place(person, where)
            self.expect("memberCount" not in person or person["kind"] == "group", "count-without-group", join(where, "memberCount"),
                        "only a participant of kind 'group' has a count")
        for number, material in enumerate(doc.get("materials", [])):
            self.check_place(material, join("/materials", number))
            self.check_pages(material, join("/materials", number))
        for number, fact in enumerate(doc.get("facts", [])):
            where = join("/facts", number)
            self.check_pair(fact, where)
            self.check_value(fact["value"], fact.get("unit"), where)
            low, high = USUAL.get(fact["kind"], (None, None))
            if low is not None and not low <= fact["value"] <= high:
                self.warn("unusual-value", join(where, "value"), f"{show(fact['value'])} is outside {low} to {high}, which only homebrew should be")
        for number, roll in enumerate(doc.get("rolls", [])):
            self.check_roll(roll, join("/rolls", number))
        for number, item in enumerate(doc.get("overrides", [])):
            self.check_override(item, join("/overrides", number))

    def check_roll(self, roll, where):
        self.index(join(where, "results"), roll["results"])
        for number, result in enumerate(roll["results"]):
            self.expect(result["value"] <= roll["sides"], "impossible-roll", join(where, "results", number, "value"),
                        f"a d{roll['sides']} cannot show {show(result['value'])}")
        hint = REVEALING.search(roll["label"])
        if hint:
            self.warn("revealing-roll", join(where, "label"), f"'{hint.group()}' may give away the answer")

    def check_override(self, item, where):
        pointer = item["target"]["pointer"]
        self.all_known(self.facts, item, "factIds", where, "fact")
        self.check_value(item["value"], item.get("unit"), where)
        if "baseline" in item:
            self.expect(not same(item["baseline"], item["value"]), "override-without-change", join(where, "value"), "the value is the same as the baseline")
            self.expect(type(item["baseline"]) is type(item["value"]) or is_number(item["baseline"]) and is_number(item["value"]),
                        "value-type", join(where, "value"), "the baseline and the value have different types")
        if not self.known(self.participants, item["participant"], join(where, "participant"), "participant"):
            return
        ref, root = self.owner(item["participant"])
        if not self.expect(ref, "no-record", join(where, "participant"), "the participant has no record, so state the value as a fact"):
            return
        for person, other, name in self.targets:
            inside = (other + "/").startswith(pointer + "/") or (pointer + "/").startswith(other + "/")
            self.expect(person != item["participant"] or not inside, "duplicate-override", join(where, "target"), f"override '{name}' already changes this value")
        self.targets.append((item["participant"], pointer, item["id"]))
        self.values.append({"ref": ref, "root": root, "pointer": pointer, "assertions": item["target"].get("assertions", []),
                            "where": join(where, "target"), "value": item.get("baseline"), "override": True})

    # The answer

    def check_answer(self):
        answer = self.doc["answer"]
        links = self.doc.get("classifications", [])
        for number, item in enumerate(links):
            self.link(item["ref"], join("/classifications", number, "ref"))
        self.unique([(frozen(item["ref"]), item["role"]) for item in links], "/classifications", "duplicate-classification", "record and role")
        for number, item in enumerate(answer.get("overrides", [])):
            where = join("/answer/overrides", number)
            self.check_override(item, where)
            if "explanationId" in item:
                self.known(self.explanations, item["explanationId"], join(where, "explanationId"), "explanation")
            elif self.known(self.calculations, item["calculationId"], join(where, "calculationId"), "calculation"):
                result = self.calculations[item["calculationId"]]["result"]
                self.expect(same(result["value"], item["value"]), "override-mismatch", join(where, "value"),
                            f"the calculation gives {show(result['value'])}, not {show(item['value'])}")
                self.expect(self.calculations[item["calculationId"]].get("use") != "alternative", "alternative-used", join(where, "calculationId"),
                            "the calculation is an alternative")
        self.check_replaced_dice(answer.get("replacedDice", []))
        for number, block in enumerate(answer["explanations"]):
            self.check_explanation(block, join("/answer/explanations", number))
        for number, outcome in enumerate(answer.get("outcomes", [])):
            self.check_outcome(outcome, join("/answer/outcomes", number))
        for number, point in enumerate(answer.get("keyPoints", [])):
            self.all_known(self.explanations, point, "explanationIds", join("/answer/keyPoints", number), "explanation")

    def check_replaced_dice(self, items):
        for number, item in enumerate(items):
            where = join("/answer/replacedDice", number)
            if "explanationId" in item:
                self.known(self.explanations, item["explanationId"], join(where, "explanationId"), "explanation")
            old, new = (self.die(item[field], join(where, field)) for field in ("die", "replacement"))
            if old is None or new is None:
                continue
            self.expect(self.rolls[old[0]]["sides"] == self.rolls[new[0]]["sides"], "replacement", where, "the two dice have different numbers of sides")
            self.expect(old not in self.replaced, "replacement", join(where, "die"), "this die was already replaced")
            self.expect(new not in self.replaced.values(), "replacement", join(where, "replacement"), "this die already replaces another one")
            self.expect(new != old and new not in self.replaced, "replacement", join(where, "replacement"), "this die no longer counts")
            self.replaced.setdefault(old, new)

    def check_explanation(self, block, where):
        for field, items, what in (("factIds", self.facts, "fact"), ("rollIds", self.rolls, "roll"), ("materialIds", self.materials, "material"),
                                   ("participantIds", self.participants, "participant")):
            self.all_known(items, block, field, where, what)
        self.citations = self.index(join(where, "citations"), block.get("citations", []))
        for number, citation in enumerate(block.get("citations", [])):
            self.check_pages(citation, join(where, "citations", number))
            if "ref" in citation:
                self.link(citation["ref"], join(where, "citations", number, "ref"), ("entry", citation) if "citationId" in citation else "reference")
        self.unique([frozen({k: v for k, v in c.items() if k not in ("id", "role")}) for c in block.get("citations", [])], join(where, "citations"),
                    "duplicate-citation", "place")
        self.index(join(where, "quotations"), block.get("quotations", []))
        for number, quote in enumerate(block.get("quotations", [])):
            here = join(where, "quotations", number, "citationId")
            if self.known(self.citations, quote["citationId"], here, "citation in this explanation"):
                self.expect({"book", "citationId"} & set(self.citations[quote["citationId"]]), "quote-without-place", here,
                            "the citation does not say where the words are")
        for number, name in enumerate(block.get("calculationIds", [])):
            here = join(where, "calculationIds", number)
            if self.known(self.calculations, name, here, "calculation"):
                self.expect(name in self.done, "later-reference", here, f"calculation '{name}' does not come before this explanation")
        for number, item in enumerate(block.get("calculations", [])):
            self.check_calculation(item, join(where, "calculations", number))
        self.done.add(("explanation", block["id"]))
        for number, name in enumerate(block.get("overrideIds", [])):
            here = join(where, "overrideIds", number)
            if self.known(self.overrides, name, here, "override"):
                self.check_ready(name, here)

    def check_ready(self, name, where):
        """An override from the answer counts only after the step that establishes it."""
        item = self.overrides[name]
        if name in self.given:
            return True
        step = item["calculationId"] if "calculationId" in item else ("explanation", item["explanationId"])
        return self.expect(step in self.done, "later-reference", where, f"override '{name}' is not established yet")

    def check_outcome(self, outcome, where):
        self.check_pair(outcome, where)
        self.all_known(self.explanations, outcome, "explanationIds", where, "explanation")
        self.all_known(self.calculations, outcome, "calculationIds", where, "calculation")
        if "value" in outcome:
            self.check_value(outcome["value"], outcome.get("unit"), where)
        if isinstance(outcome.get("damageType"), dict):
            self.link(outcome["damageType"], join(where, "damageType"))
        named = [(i, self.calculations[name]) for i, name in enumerate(outcome.get("calculationIds", [])) if name in self.calculations]
        if outcome.get("branch") != "alternative":
            for number, item in named:
                self.expect(item.get("use") != "alternative", "alternative-used", join(where, "calculationIds", number),
                            f"calculation '{item['id']}' is an alternative, but this outcome is part of the ruling")
        truths = [item["result"]["value"] for _, item in named if isinstance(item["result"]["value"], bool)]
        if truths and outcome["kind"] in FAVORABLE:
            self.expect(all(truths) == (outcome["value"] in FAVORABLE[outcome["kind"]]), "outcome-mismatch", join(where, "value"),
                        f"{show(outcome['value'])} does not fit a comparison that is {show(all(truths))}")
        numbers = [item["result"] for _, item in named if is_number(item["result"]["value"])]
        if is_number(outcome.get("value")) and numbers:
            match = [r for r in numbers if same(r["value"], outcome["value"])]
            if self.expect(match, "outcome-mismatch", join(where, "value"), f"no calculation it names gives {show(outcome['value'])}"):
                self.same_unit(outcome.get("unit"), match[0].get("unit"), join(where, "unit"))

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
        stated, inputs = item["result"], self.inputs[item["id"]]
        self.check_value(stated["value"], stated.get("unit"), join(where, "result"))
        # A result is compared only when every input was sound, so that one mistake gives one finding
        if result is not None and len(self.found) == before:
            self.expect(same(result, stated["value"]), "result-mismatch", join(where, "result", "value"),
                        f"the calculation gives {show(result)}, not {show(stated['value'])}")
            self.same_unit(unit, stated.get("unit"), join(where, "result", "unit"))
        if item["method"] == "arithmetic":
            for name in sorted(inputs["overrides"]):
                if name in inputs["baselines"] or inputs["facts"] & set(self.overrides[name].get("factIds", [])):
                    self.warn("override-twice", where, f"uses override '{name}' together with its baseline or a fact it already includes")
        self.done.add(item["id"])

    def operand(self, operand, where, user, may_use_alternative=False):
        """Check one input against its source and return its value."""
        value, source, here = operand["value"], operand["source"], join(where, "source")
        inputs, kind = self.inputs[user["id"]], source["type"]
        applied = user.get("use") != "alternative" and not may_use_alternative
        self.check_value(value, operand.get("unit"), where)
        stored = unit = None
        if kind == "roll":
            stored = self.dice(source, here, applied)
        elif kind == "fact":
            if self.known(self.facts, source["factId"], join(here, "factId"), "fact"):
                fact = self.facts[source["factId"]]
                stored, unit = fact["value"], fact.get("unit")
                inputs["facts"].add(source["factId"])
        elif kind == "override":
            name = source["overrideId"]
            if self.known(self.overrides, name, join(here, "overrideId"), "override") and self.check_ready(name, here):
                stored, unit = self.overrides[name]["value"], self.overrides[name].get("unit")
                inputs["overrides"].add(name)
        elif kind == "calculation":
            name = source["calculationId"]
            if self.known(self.calculations, name, join(here, "calculationId"), "calculation") and \
                    self.expect(name in self.done, "later-reference", here, f"calculation '{name}' does not come before this one"):
                earlier = self.calculations[name]
                stored, unit = earlier["result"]["value"], earlier["result"].get("unit")
                for group, names in self.inputs[name].items():
                    inputs[group] |= names
                self.expect(not applied or earlier.get("use") != "alternative", "alternative-used", here,
                            f"calculation '{name}' is an alternative, but this one is applied")
        elif kind == "record":
            self.record_source(operand, source, here, inputs, user)
        else:
            if "ruleRef" in source:
                self.link(source["ruleRef"], join(here, "ruleRef"))
            if "citationId" in source:
                self.known(self.citations, source["citationId"], join(here, "citationId"), "citation in this explanation")
        if stored is not None:
            self.expect(same(stored, value), "value-mismatch", join(where, "value"), f"the source has {show(stored)}, not {show(value)}")
            self.same_unit(operand.get("unit"), unit, join(where, "unit"))
        return value

    def record_source(self, operand, source, where, inputs, user):
        ref, root, person = source.get("ref"), "", source.get("participant")
        if person is None:
            self.link(ref, join(where, "ref"), "input")
        else:
            if not self.known(self.participants, person, join(where, "participant"), "participant"):
                return
            ref, root = self.owner(person)
            if not self.expect(ref, "no-record", join(where, "participant"), f"participant '{person}' has no record"):
                return
            for owner, pointer, name in self.targets:
                if (owner, pointer) == (person, source["pointer"]):
                    inputs["baselines"].add(name)
                    if name in self.given and user.get("use") != "alternative":
                        self.warn("override-ignored", where, f"override '{name}' replaces this value in the scenario")
        self.values.append({"ref": ref, "root": root, "pointer": source["pointer"], "assertions": source.get("assertions", []), "where": where,
                            "value": operand["value"], "override": False})

    def die(self, die, where):
        """Return (roll, result) for one die, or None if there is no such die."""
        if not self.known(self.rolls, die["rollId"], join(where, "rollId"), "roll"):
            return None
        good = any(r["id"] == die["resultId"] for r in self.rolls[die["rollId"]]["results"])
        return (die["rollId"], die["resultId"]) if self.expect(good, "unknown-id", join(where, "resultId"), f"there is no result '{die['resultId']}'") else None

    def dice(self, source, where, applied):
        roll = source["rollId"]
        if not self.known(self.rolls, roll, join(where, "rollId"), "roll"):
            return None
        results = {r["id"]: r["value"] for r in self.rolls[roll]["results"]}
        single = "resultId" in source
        chosen = [source["resultId"]] if single else source.get("resultIds", list(results))
        for number, name in enumerate(chosen):
            here = join(where, "resultId") if single else join(where, "resultIds", number) if "resultIds" in source else where
            if not self.known(results, name, here, "result"):
                return None
            self.expect(not applied or (roll, name) not in self.replaced, "replaced-die-used", here, f"die '{name}' of roll '{roll}' was replaced")
        values = [results[name] for name in chosen]
        return values[0] if single else {"sum": sum, "min": min, "max": max}[source["aggregate"]](values)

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
                total = Fraction((math.floor if step["round"] == "down" else math.ceil)(total))
        return total, unit

    def run_comparison(self, item, where):
        left, right = (self.number(self.operand(item[side], join(where, side), item), where) for side in ("left", "right"))
        self.same_unit(item["left"].get("unit"), item["right"].get("unit"), where)
        return {"eq": left == right, "ne": left != right, "lt": left < right, "le": left <= right,
                "gt": left > right, "ge": left >= right}[item["operator"]], None

    def run_selection(self, item, where):
        index, criterion, unit, last = item["selectedIndex"], item["criterion"], None, len(item["candidates"]) - 1
        if index > last:
            raise ArithmeticError(f"there is no candidate {index}")
        values = []
        for number, candidate in enumerate(item["candidates"]):
            values.append(self.operand(candidate, join(where, "candidates", number), item, may_use_alternative=number != index))
            self.same_unit(unit, candidate.get("unit"), join(where, "candidates", number))
            unit = unit or candidate.get("unit")
        if len({"number" if is_number(value) else type(value) for value in values}) > 1:
            raise ArithmeticError("the candidates are of different types")
        if criterion in ("highest", "lowest"):
            numbers = [self.number(value, where) for value in values]
            good = numbers[index] == (max if criterion == "highest" else min)(numbers)
        else:
            good = criterion == "specified" or index == (0 if criterion == "first" else last)
        if not good:
            raise ArithmeticError(f"candidate {index} is not the {criterion}")
        return values[index], unit

    # Outside records

    def check_links(self):
        if self.bindings is None:
            return
        broken = set()

        def fail(code, where, message):
            self.found.add("resolution", code, where, message)

        def confirmed(record, assertions, where):
            for number, claim in enumerate(assertions):
                try:
                    actual = follow(record, claim["pointer"])
                except LookupError:
                    actual = None
                if not is_scalar(actual) or not same(actual, claim["equals"]):
                    fail("wrong-target", join(where, "assertions", number), f"expected {show(claim['equals'])} at {claim['pointer']}, found {show(actual)}")
                    return False
            return True

        def guard(record, pointer, assertions, where):
            for entry in unprotected(record, pointer, assertions):
                self.warn("unprotected-position", where, f"{entry} is a place in a list, so an assertion should say what is expected there", "resolution")

        def compare_place(citation, place, where):
            """The place written in a citation must be the one that its citationId leads to."""
            written = [field for field in ("book", "chapter", "heading", "entry", "page", "endPage") if field in citation]
            listed = {**place, "endPage": place.get("endPage", place["page"])} if "page" in place else place
            shared = [field for field in written if field in listed]
            for field in shared:
                if field in ("page", "endPage") and is_number(listed.get("page")) and is_number(listed["endPage"]):
                    good = listed["page"] <= citation[field] <= listed["endPage"]
                else:
                    good = same(plain(citation[field]), plain(listed[field]))
                if not good:
                    fail("citation-mismatch", join(where, field), f"the rules reference has {show(listed[field])}, not {show(citation[field])}")
            if written and not shared:
                self.warn("citation-not-compared", where, "the printed location has no book, chapter, heading or page to compare with", "resolution")

        for ref, where, use in self.links:
            record, code, message = self.bindings.record(ref)
            if code:
                broken.add(frozen(ref))
                fail(code, where, message)
            elif use == "input" and isinstance(record, dict) and record.get("format") == QUESTION:
                fail("question-as-input", where, "another question cannot supply facts or numbers")
            elif isinstance(use, tuple):
                place, code, message = self.bindings.entry(ref, record, use[1]["citationId"])
                if code:
                    fail(code, where, message)
                else:
                    compare_place(use[1], place, where.rpartition("/")[0])
        lost = set()  # participants that could not be found inside their record
        for ref, _, pointer, assertions, where in self.marks:
            if frozen(ref) in broken:
                continue
            record = self.bindings.record(ref)[0]
            if not confirmed(record, assertions, where):
                lost.add((frozen(ref), pointer))
                continue
            try:
                follow(record, pointer)
                guard(record, pointer, assertions, where)
            except LookupError:
                lost.add((frozen(ref), pointer))
                fail("pointer-missing", join(where, "pointer"), f"nothing at {pointer}")
        for item in self.values:
            if frozen(item["ref"]) in broken or (frozen(item["ref"]), item["root"]) in lost:
                continue
            record, where = follow(self.bindings.record(item["ref"])[0], item["root"]), item["where"]
            if not confirmed(record, item["assertions"], where):
                continue
            try:
                stored = follow(record, item["pointer"])
            except LookupError:
                if not item["override"] or item["value"] is not None:
                    fail("pointer-missing", join(where, "pointer"), f"nothing at {item['pointer']}")
                continue
            if not is_scalar(stored):
                fail("pointer-target", join(where, "pointer"), "leads to a list, an object or null, not to a single value")
            elif item["value"] is not None and not same(stored, item["value"]):
                fail("record-mismatch", where, f"the record has {show(stored)}, not {show(item['value'])}")
            else:
                guard(record, item["pointer"], item["assertions"], where)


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
        records.setdefault((value["ref"]["collection"], value["ref"]["id"]), set()).add(value["root"] + value["pointer"])
    return [{"collection": c, "id": i, "pointers": sorted(p)} for (c, i), p in sorted(records.items())]


def check_file(path, options, bindings):
    data = Path(path).read_bytes()
    found, state = check(data, bindings)
    if state["structure"] == "pass" and state["consistency"] == "not-evaluated":  # a bindings file
        own = Bindings(path, options.root)
        own.check_files()
        found, state = own.found, {"structure": "pass", **{gate: "fail" if own.found.failed(gate) else "pass" for gate in GATES[1:]}}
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
    for collection in doc["collections"]:
        for entry in collection.get("records") or [collection["file"]]:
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
        view["answer"] = {"ruling": "-", "explanations": [{"id": "-", "text": "-"}]}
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
