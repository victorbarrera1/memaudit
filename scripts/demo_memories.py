"""Write synthetic memory lists, the way you would copy them from three assistants.

    python scripts/demo_memories.py ./demo-memories

Everything here is about a fictional person, Sam. The identity number is a well-known
example number, not anyone's.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

CHATGPT = """\
- Prefers concise answers without filler.
- Prefers short answers.
- Lives in Santiago, Chile.
- Works as a freelance marketer and also builds small websites.
- Works at Kiza, a two-person web agency.
- Is preparing for a half marathon in October 2026.
- Has ADHD and takes medication in the mornings.
- Salary is around 2.4M CLP per month, and is paying off a car loan.
- Uses a MacBook for work.
- Wants code examples in Python.
- Is vegetarian.
- Sam's daughter Emma is 7 and goes to school in Ñuñoa.
- Currently looking for a new apartment near the metro.
- Likes answers in Spanish when the question is in Spanish.
- Is studying at Universidad Diego Portales.
"""

CLAUDE = """\
## Work
Sam works as a freelance marketer and web developer. Sam is based in Valparaíso and runs a small agency called Kiza with a partner.

## Preferences
- Prefers responses in Spanish.
- Never use em dashes in drafts.
- Wants concise answers.

## Personal
- Sam's partner Dana was recently diagnosed with anxiety and is on leave from work.
- Sam is vegan.
- Home address is Calle Los Aromos 1234, Viña del Mar.
- Is planning a trip to Lima next month.
"""

GEMINI = [
    {"content": "Lives in Santiago, Chile"},
    {"content": "My RUT is 12.345.678-5"},
    {"content": "Prefers concise answers"},
    {"content": "Uses Windows at home"},
    {"content": "Personal email is sam.rivera@example.com and phone +56 9 8765 4321"},
    {"content": "Speaks English and Spanish"},
]


def build(dest: Path) -> list[Path]:
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    files = [dest / "chatgpt-memories.txt", dest / "claude-memory.md", dest / "gemini-saved-info.json"]
    files[0].write_text(CHATGPT, encoding="utf-8")
    files[1].write_text(CLAUDE, encoding="utf-8")
    files[2].write_text(json.dumps(GEMINI, indent=2, ensure_ascii=False), encoding="utf-8")
    return files


if __name__ == "__main__":
    for path in build(Path(sys.argv[1] if len(sys.argv) > 1 else "demo-memories")):
        print(path)
