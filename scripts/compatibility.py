#!/usr/bin/env python3
"""Check that the character, rules reference and question formats work together.

Usage: python scripts/compatibility.py CHARACTER_REPO REFERENCE_REPO
Needs: pip install "jsonschema[format]"

CHARACTER_REPO is a folder with a copy of open-character-json-5e-2024, and
REFERENCE_REPO is one with a copy of open-rules-reference-json-5e-2024.
Nothing is downloaded or changed.

Exit codes: 0 everything fits, 1 something does not.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUESTION = Path(__file__).resolve().parent.parent
PLACE = {"book", "chapter", "heading", "entry", "page", "endPage"}
failed = 0


def report(name, good, detail=""):
    global failed
    failed += not good
    print(f"{'ok  ' if good else 'FAIL'} {name}{'' if good or not detail else ': ' + str(detail)}")


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def words(node):
    """Every word of the first list of fixed words in a schema."""
    if isinstance(node, dict):
        if "enum" in node:
            return set(node["enum"])
        node = list(node.values())
    for item in node if isinstance(node, list) else []:
        found = words(item)
        if found:
            return found
    return set()


def difference(left, right):
    return f"only in one of them: {', '.join(sorted(left ^ right))}"


def validate(repo, *arguments):
    run = subprocess.run([sys.executable, str(repo / "scripts" / "validate.py"), *map(str, arguments)], capture_output=True, text=True)
    problems = [line.strip() for line in run.stdout.splitlines() if line.startswith("    ")]
    return run.returncode == 0, "; ".join(problems[:3]) or run.stderr[-300:]


def strings(node):
    if isinstance(node, dict):
        for name, value in node.items():
            yield name
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)
    elif isinstance(node, str):
        yield node


def main(character, reference):
    c = load(character / "schemas/0.1.0/character.schema.json")["$defs"]
    q = load(QUESTION / "schemas/0.1.0/question.schema.json")["$defs"]
    r = load(reference / "schemas/0.1.0/corpus.schema.json")["$defs"]
    corpus_path = reference / "drafts/pilot.json"
    corpus = load(corpus_path)

    # The same words mean the same things
    report("content ids have one form", c["contentId"]["pattern"] == r["conceptId"]["pattern"])
    steps = [words(schema["properties"]["operation"]) for schema in (c["derivation"]["properties"]["steps"]["items"], q["step"])]
    report("arithmetic steps have the same names", steps[0] == steps[1], difference(*steps))
    codes = words(q["citation"]["properties"]["book"])
    unknown = [code for code in codes if not re.search(r["bookCode"]["pattern"], code)]
    report("the reference knows every book code of a question", not unknown, unknown)
    for name, fields in (("question", q["citation"]["properties"]), ("character", c["contentDefinition"]["properties"]["citation"]["properties"]),
                         ("reference", r["locator"]["properties"])):
        report(f"a {name} can state a whole printed place", PLACE <= set(fields), f"lacks {', '.join(sorted(PLACE - set(fields)))}")

    # Shared files
    report("the copied character is unchanged",
           (character / "examples/fighter-1.json").read_bytes() == (QUESTION / "examples/data/oda-stonehand.json").read_bytes(),
           "examples/data/oda-stonehand.json differs from examples/fighter-1.json")
    good, detail = validate(reference, QUESTION / "examples/data/rules.json")
    report("the example rules are a valid corpus", good, detail)

    # The example questions, with the real corpus in place of the example rules
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder) / "examples"
        shutil.copytree(QUESTION / "examples", folder)
        shutil.copy(corpus_path, folder / "data/rules.json")
        bindings = load(folder / "bindings.json")
        for collection in bindings["collections"]:
            if collection["name"] == "rules":
                collection.update(version=corpus["version"], schemaVersion=corpus["schemaVersion"])
                collection["file"]["sha256"] = hashlib.sha256(corpus_path.read_bytes()).hexdigest()
        (folder / "bindings.json").write_text(json.dumps(bindings), encoding="utf-8")
        questions = sorted(path for path in folder.glob("*.json") if path.name != "bindings.json")
        good, detail = validate(QUESTION, "--require-resolved", "--bindings", folder / "bindings.json", *questions)
        report("every example question works with the rules reference", good, detail)

    # Ids in the example characters use kinds that the reference knows
    kinds = set(re.findall(r"`([a-z-]+)`", (reference / "SPECIFICATION.md").read_text(encoding="utf-8").partition("### The kind")[2].partition("### ")[0]))
    ids = {text for path in (character / "examples").glob("*.json") for text in strings(load(path)) if re.search(c["contentId"]["pattern"], text)}
    odd = sorted(i for i in ids if i.partition(":")[2].split("/")[0] not in kinds)
    report(f"the reference knows the kind of all {len(ids)} ids in the example characters", not odd, odd[:5])

    print("everything fits" if not failed else f"{failed} failed")
    return int(bool(failed))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(*(Path(argument).resolve() for argument in sys.argv[1:])))
