#!/usr/bin/env python3
"""Minimal dependency-free structural validation for SENSE skill documents."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
LINK = re.compile(r"\]\(([^)]+)\)")

def validate():
    errors = []
    docs = sorted(SKILLS.glob("*/SKILL.md"))
    if not docs:
        errors.append("No SKILL.md files found")
    for path in docs:
        content = path.read_text(encoding="utf-8")
        sections = content.split("---", 2)
        if len(sections) < 3 or sections[0].strip():
            errors.append(f"{path}: missing YAML frontmatter")
            continue
        fields = {}
        for line in sections[1].splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip().strip("'\"")
        name, desc = fields.get("name", ""), fields.get("description", "")
        if not NAME.fullmatch(name) or name != path.parent.name or len(name) > 64:
            errors.append(f"{path}: invalid skill name")
        if not desc or len(desc) > 1024:
            errors.append(f"{path}: invalid description")
        if not sections[2].strip():
            errors.append(f"{path}: empty body")
        for target in LINK.findall(content):
            if "://" in target or target.startswith("#"):
                continue
            if not (path.parent / target.split("#", 1)[0]).is_file():
                errors.append(f"{path}: broken link {target}")
    return docs, errors

if __name__ == "__main__":
    docs, errors = validate()
    for err in errors:
        print("ERROR:", err, file=sys.stderr)
    print(f"Checked {len(docs)} skills; {len(errors)} errors")
    sys.exit(bool(errors))
