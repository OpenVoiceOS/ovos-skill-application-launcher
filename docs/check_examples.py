#!/usr/bin/env python3
"""Compare the tables and examples of the pages with the source files."""
import ast
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCALE = ROOT / "locale"
errors = []


def check(ok, message):
    if not ok:
        errors.append(message)


def expand(template):
    """Every sentence of a pattern with (a|b) and [optional] groups."""
    found = re.search(r"\(([^()\[\]]*)\)|\[([^()\[\]]*)\]", template)
    if not found:
        return [" ".join(template.split())]
    options = found[1].split("|") if found[1] is not None else found[2].split("|") + [""]
    return [s for o in options
            for s in expand(template[:found.start()] + o + template[found.end():])]


def patterns(lang, name):
    text = (LOCALE / lang / name).read_text(encoding="utf-8")
    return [s for line in text.splitlines() if line.strip() and not line.startswith("#")
            for s in expand(line)]


def matches(lang, name, sentence):
    for pattern in patterns(lang, name):
        regex = re.escape(pattern).replace(re.escape("{application}"), "(.+)")
        if re.fullmatch(regex, sentence, re.I):
            return True
    return False


def rows(page, heading):
    """Body rows of the first table after *heading*."""
    lines = (ROOT / page).read_text(encoding="utf-8").split(heading, 1)[1].splitlines()
    table = []
    for line in lines:
        if line.startswith("|"):
            table.append([c.strip() for c in re.split(r"(?<!\\)\|", line.strip("|"))])
        elif table:
            break
    return table[2:]


quoted = re.compile(r'"([^"]+)"')
source = ast.parse((ROOT / "__init__.py").read_text(encoding="utf-8"))
constants = {node.targets[0].id: node.value.value for node in source.body
             if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
priority = next(k.value.value for node in ast.walk(source) if isinstance(node, ast.FunctionDef)
                for d in node.decorator_list if isinstance(d, ast.Call)
                for k in d.keywords if k.arg == "priority")
project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
skill_id = next(iter(project["entry-points"]["ovos.plugin.skill"]))

# names, priority, timeout
readme = (ROOT / "README.md").read_text(encoding="utf-8")
check(project["name"] in readme, "README: package name")
check(skill_id in readme and skill_id in (ROOT / "AGENTS.md").read_text(encoding="utf-8"),
      "README or AGENTS: skill id")
check(f"| `{priority}` |" in readme, f"README: fallback priority is {priority}")
voice = (ROOT / "docs/voice-commands.md").read_text(encoding="utf-8")
check(f"priority {priority}." in voice, f"voice-commands: priority is {priority}")
bus = (ROOT / "docs/bus-messages.md").read_text(encoding="utf-8")
check(f"waits {constants['_PHAL_TIMEOUT']} seconds" in bus, "bus-messages: timeout")
topics = {r[0].strip("`") for r in rows("docs/bus-messages.md", "## Requests to the plugin")}
check(topics == {v for k, v in constants.items() if k.startswith("_PHAL_") and k != "_PHAL_TIMEOUT"},
      f"bus-messages: request topics {sorted(topics)}")
init = (ROOT / "__init__.py").read_text(encoding="utf-8")
# response keys that each method reads through `<response>.data.get(<key>)`
read_by = {f.name: {c.args[0].value for c in ast.walk(f)
                    if isinstance(c, ast.Call) and ast.unparse(c.func).endswith(".data.get")}
           for f in ast.walk(source) if isinstance(f, ast.FunctionDef)}
for topic, data, reads in rows("docs/bus-messages.md", "## Requests to the plugin"):
    check(data == "`{name}`" and '{"name": app}' in init, f"bus-messages: request data of {topic}")
    method = "handle_fallback" if topic.strip("`") == constants["_PHAL_IS_RUNNING"] else "_delegate"
    check(set(re.findall(r"`([^`]+)`", reads)) == read_by[method],
          f"bus-messages: {topic} response keys {sorted(read_by[method])}")
check("up to five times" in bus and "range(5)" in init, "bus-messages: number of prompts")
for name in set(re.findall(r"`((?:error|already|confirm)_\w+)`", bus)):
    check(f'"{name}"' in init and (LOCALE / "en-US" / f"{name}.dialog").is_file(),
          f"bus-messages: dialog {name}")
stage = "ovos-fallback-pipeline-plugin-high"
check(f'"{stage}"' in (ROOT / "test/end2end/golden_support.py").read_text(encoding="utf-8")
      and stage in readme and stage in voice, "README or voice-commands: fallback stage name")
check(f"priority {priority}." in (ROOT / "AGENTS.md").read_text(encoding="utf-8"), "AGENTS: priority")
print(f"compared: names, priority {priority}, timeout, {len(topics)} requests with their data, "
      "prompt count, dialog names, stage name")

# English sentences and answers
spoken = set()
for dialog in (LOCALE / "en-US").glob("*.dialog"):
    for line in dialog.read_text(encoding="utf-8").splitlines():
        spoken.update(expand(line))
apps = ("firefox", "gimp", "spotify")
spoken = {s.replace("{application}", app) for s in spoken for app in apps}
said = 0
for row in rows("README.md", "## What to say"):
    sentence = quoted.findall(row[0])[0]
    check(any(matches("en-US", f"{c}.intent", sentence) for c in ("launch", "close")),
          f"README: no en-US pattern for {sentence!r}")
    for answer in quoted.findall(row[2]):
        check(answer in spoken, f"README: no en-US dialog says {answer!r}")
    said += 1
for command, examples in ((r[0].strip("`"), r[1]) for r in rows("docs/voice-commands.md", "## Sentences")):
    for sentence in quoted.findall(examples):
        check(matches("en-US", f"{command}.intent", sentence), f"voice-commands: {command} {sentence!r}")
        said += 1
for sentence, lang in re.findall(r'"([^"]+)" \(([a-z]{2}-[A-Z]{2})\)', readme):
    check(matches(lang, "launch.intent", sentence), f"README: no {lang} pattern for {sentence!r}")
    said += 1
print(f"compared: {said} sentences")

# excluded words
listed = {w for r in rows("docs/voice-commands.md", "## Names that the skill ignores")
          for w in re.findall(r"`([^`]+)`", r[1])}
# "the door" adds nothing to "door": the skill matches whole words inside the name
words = {w.removeprefix("the ") for w in patterns("en-US", "application.blacklist")}
check(listed == words, f"voice-commands: excluded words differ: {sorted(listed ^ words)}")
print(f"compared: {len(words)} excluded words")

# languages
table = rows("docs/voice-commands.md", "## Languages")
locales = {d.name for d in LOCALE.iterdir() if d.is_dir()}
supported = {r[0] for r in table if r[1] != "not supported"}
check(supported == locales, f"voice-commands: languages differ: {sorted(supported ^ locales)}")
for lang, launch, close, errors_cell in table:
    if lang not in locales:
        check(launch == close == "not supported", f"voice-commands: {lang} has no locale")
        continue
    for name, cell in (("launch.intent", launch), ("close.intent", close)):
        check(matches(lang, name, cell.strip('"')), f"voice-commands: {lang} {name} {cell}")
    present = [(LOCALE / lang / f"{n}.dialog").is_file()
               for n in ("error_launch", "error_close", "error_no_phal")]
    check(errors_cell == ("yes" if all(present) else "no") and len(set(present)) == 1,
          f"voice-commands: {lang} error messages")
    check((LOCALE / lang / "confirm_launch.dialog").is_file(), f"{lang}: no confirm_launch")
print(f"compared: {len(table)} language rows against {len(locales)} locales")

for error in errors:
    print("DIFFERENT:", error)
sys.exit(1 if errors else 0)
