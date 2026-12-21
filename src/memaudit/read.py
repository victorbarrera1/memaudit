"""Read memory lists copied out of ChatGPT, Claude, Gemini and other assistants.

Assistants do not give you a clean memory export, so memaudit accepts what you can get:

* text or Markdown pasted from the memory settings page, one memory per line or bullet,
  or a paragraph-style summary (split into sentences);
* JSON: a list of strings, or of objects with a ``content``, ``text``, ``memory`` or ``fact`` field;
* CSV with a column named ``content``, ``text``, ``memory`` or ``fact``.

Name the assistant with a prefix (``chatgpt:memories.txt``). Without one, memaudit guesses
from the file name and falls back to the name itself.
"""

from __future__ import annotations

import csv
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

ASSISTANTS = ("chatgpt", "claude", "gemini", "copilot", "grok", "meta", "perplexity", "mistral", "deepseek")
_FIELDS = ("content", "text", "memory", "fact", "value", "summary")
_BULLET = re.compile(r"^\s*(?:[-*•·]|\d+[.)]|\[[ x]\])\s+")
_HEADING = re.compile(r"^\s*#{1,6}\s+|^\s*\*\*[^*]+\*\*:?\s*$|^[A-Z][\w /&]{0,40}:$")
_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÑ¿])")


@dataclass
class Memory:
    assistant: str
    text: str
    origin: str
    line: int

    @property
    def key(self) -> str:
        return f"{self.assistant}:{self.line}"


def assistant_for(spec: str) -> tuple[str, Path]:
    name, sep, rest = spec.partition(":")
    if sep and name.lower() in ASSISTANTS and not re.match(r"^[A-Za-z]$", name):
        return name.lower(), Path(rest)
    path = Path(spec)
    lowered = path.name.lower()
    for assistant in ASSISTANTS:
        if assistant in lowered:
            return assistant, path
    if "gpt" in lowered or "openai" in lowered:
        return "chatgpt", path
    if "bard" in lowered or "google" in lowered or "saved-info" in lowered or "saved_info" in lowered:
        return "gemini", path
    return path.stem, path


def _clean(text: str) -> str:
    text = _BULLET.sub("", text).strip()
    text = re.sub(r"\s+", " ", text)
    return text.strip(" \"'“”")


def split_text(text: str) -> list[tuple[int, str]]:
    """Split pasted text into memories: bullets and lines first, sentences inside long paragraphs."""
    out: list[tuple[int, str]] = []
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip() or _HEADING.match(raw):
            continue
        if _BULLET.match(raw):
            cleaned = _clean(raw)
            if len(cleaned) >= 3:
                out.append((number, cleaned))
            continue
        for sentence in _SENTENCE.split(raw.strip()):
            cleaned = _clean(sentence)
            if len(cleaned) >= 3:
                out.append((number, cleaned))
    return out


def _from_json(data) -> list[str]:
    if isinstance(data, dict):
        for key in ("memories", "items", "data", "saved_info", "facts"):
            if isinstance(data.get(key), list):
                return _from_json(data[key])
        return []
    items = []
    for item in data if isinstance(data, list) else []:
        if isinstance(item, str):
            items.append(item)
        elif isinstance(item, dict):
            value = next((item[f] for f in _FIELDS if isinstance(item.get(f), str)), None)
            if value:
                items.append(value)
    return items


def _from_csv(text: str) -> list[str]:
    reader = csv.DictReader(io.StringIO(text))
    column = next((c for c in reader.fieldnames or [] if c and c.strip().lower() in _FIELDS), None)
    if column is None:
        return []
    return [row[column] for row in reader if row.get(column)]


def read(spec: str) -> list[Memory]:
    assistant, path = assistant_for(spec)
    text = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.suffix.lower()
    if suffix == ".json":
        items = _from_json(json.loads(text))
        return [Memory(assistant, _clean(t), str(path), i) for i, t in enumerate(items, 1) if _clean(t)]
    if suffix == ".csv":
        return [Memory(assistant, _clean(t), str(path), i) for i, t in enumerate(_from_csv(text), 2) if _clean(t)]
    return [Memory(assistant, t, str(path), n) for n, t in split_text(text)]


def read_all(specs: list[str]) -> list[Memory]:
    memories: list[Memory] = []
    for spec in specs:
        memories.extend(read(spec))
    return memories


ASK_PROMPT = (
    "List every memory and saved fact you have stored about me, word for word, one per line, "
    "starting each line with '- '. Include preferences, facts about my work and life, and anything "
    "you inferred. Do not summarise, merge, add commentary or leave anything out."
)

HOW_TO = {
    "chatgpt": "Settings → Personalization → Memory → Manage saved memories: select all and copy. "
    "Or open a new chat and paste the prompt below.",
    "claude": "Open Settings and find Memory, then copy the text it shows. Or paste the prompt below in a new chat.",
    "gemini": "Open Settings and find Saved info (or Personal context), then copy each entry. Or paste the prompt below in a new chat.",
    "others": "Look for Memory, Personalization or Saved info in the settings, or paste the prompt below.",
}
