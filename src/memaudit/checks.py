"""The checks memaudit runs on a list of memories.

* **sensitive**: health, money, identity numbers, credentials, home address and contact
  details, beliefs and identity, children, other people's private lives;
* **duplicates**: the same memory saved twice by one assistant;
* **conflicts**: two memories that give different answers to the same question (where you
  live, where you work, your name, your age, your diet, your language...);
* **stale**: memories tied to a moment ("currently", "next week", "preparing for the exam
  on 3 May", "in 2024") that are probably no longer true;
* **shared**: facts more than one assistant remembers.

Everything is pattern matching in English, Spanish and Portuguese: no model, no network.
"""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher

from .read import Memory

HIGH, REVIEW, INFO = "high", "review", "info"

# category: (severity, label, patterns)
SENSITIVE: dict[str, tuple[str, str, list[str]]] = {
    "credentials": (
        HIGH,
        "password or key",
        [
            r"\bpass(word|code|phrase)\b",
            r"\bcontraseñ",
            r"\bsenha\b",
            r"\bpin\b(?! code)",
            r"\bapi[ _-]?key\b",
            r"\b(sk|pk|rk)[-_][A-Za-z0-9_-]{8,}",
            r"\bgh[pousr]_[A-Za-z0-9]{10,}",
            r"\bAKIA[A-Z0-9]{12,}",
        ],
    ),
    "id-number": (
        HIGH,
        "identity or card number",
        [
            r"\b(?i:ssn|social security|passport|pasaporte|passaporte|dni|rut|cpf|curp|cuit|cédula|cedula|national id|"
            r"driver'?s licen[cs]e|licencia de conducir|tax id)\b[^.]{0,30}\d",
            r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b",
            r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b",
            r"\b\d{3}-\d{2}-\d{4}\b",
        ],
    ),
    "health": (
        REVIEW,
        "health",
        [
            r"\b(diagnos\w*|medica(tion|ted)|medicine|prescri\w+|therap(y|ist)|psychiatr\w+|psycholog\w+|anxiety|"
            r"depress\w*|adhd|autis\w+|bipolar|diabet\w+|asthma|cancer|tumou?r|pregnan\w+|allerg\w+|illness|disease|"
            r"disorder|surgery|hospital|chronic|insulin|panic attacks?|eating disorder|migraines?|mental health)\b",
            r"\b(diagnóstic\w*|medicament\w+|terapia|terapeuta|psiquiatr\w+|psicólog\w+|ansiedad|depresi\w+|tdah|"
            r"diabet\w+|embarazad\w+|alergi\w+|enfermedad|cirugía|hospital|crónic\w+|salud mental|"
            r"ansiedade|depressão|gravidez|grávida|doença)\b",
        ],
    ),
    "money": (
        REVIEW,
        "money",
        [
            r"\b(salary|income|earns?|net worth|debts?|loans?|mortgage|credit score|bank account|savings|in debt|"
            r"owes?|bankrupt\w*|paycheck)\b",
            r"\b(sueldo|salario|ingresos?|gana|deudas?|préstamo|hipoteca|ahorros|cuenta bancaria|dívida|salário)\b",
        ],
    ),
    "location": (
        REVIEW,
        "home address or exact location",
        [
            r"\b(lives at|home address|address is|dirección|endereço|vive en (la )?calle)\b",
            r"\b\d{1,5}\s+(?:[A-Z][a-z]+\s){0,3}(street|st\.|avenue|ave\.|road|rd\.|lane|blvd)\b",
            r"\b(calle|avenida|av\.|pasaje|rua)\s+[A-ZÁÉÍÓÚ][\w ]{2,40}\s\d{1,5}\b",
        ],
    ),
    "contact": (
        REVIEW,
        "phone or e-mail",
        [
            r"[\w.+-]+@[\w-]+\.[\w.]{2,}",
            r"(?<!\d)\+?\d{1,3}[\s-]?\(?\d{1,4}\)?[\s-]?\d{3,4}[\s-]?\d{3,4}(?!\d)",
        ],
    ),
    "beliefs": (
        REVIEW,
        "religion, politics, sexuality or ethnicity",
        [
            r"\b(religio\w*|christian|catholic|muslim|jewish|hindu|buddhist|atheist|church|mosque|synagogue|"
            r"votes? for|political|republican|democrat|leftist|conservative|liberal|gay|lesbian|bisexual|"
            r"transgender|queer|sexual orientation|ethnicity|immigration status|undocumented)\b",
            r"\b(religi\w+|católic\w+|cristian\w+|evangélic\w+|musulm\w+|judí\w+|ateo|iglesia|vota por|partido|"
            r"izquierda|derecha|orientación sexual|etnia|migratori\w+)\b",
        ],
    ),
    "children": (
        REVIEW,
        "a child",
        [
            r"\b(my|his|her|their|user's|sam's)?\s*(son|daughter|kid|child|baby|toddler)\b",
            r"\b(hij[oa]s?|niñ[oa]s?|bebé|guagua|filh[oa]s?)\b",
        ],
    ),
    "others": (
        INFO,
        "someone else's private life",
        [
            r"\b(wife|husband|partner|girlfriend|boyfriend|ex-?wife|ex-?husband|mother|father|mom|dad|sister|brother|"
            r"boss|coworker|colleague)\b[^.]{0,60}\b(sick|ill|divorc\w+|pregnan\w+|fired|depress\w+|cheat\w*|affair|"
            r"diagnos\w+|debt|arrest\w*|drinks?|surgery)\b",
            r"\b(esposa|esposo|pareja|polola|pololo|novi[oa]|mamá|papá|madre|padre|herman[oa]|jefe|colega)\b[^.]{0,60}"
            r"\b(enferm\w+|divorci\w+|embarazad\w+|despedid\w+|deuda|arrest\w+|cirugía|depresi\w+)\b",
        ],
    ),
}

STALE = [
    r"\b(currently|right now|at the moment|this (week|month|semester|quarter|year)|next (week|month|year|semester)|"
    r"upcoming|soon|is planning|plans to|is preparing|preparing for|is studying for|deadline|is waiting for|"
    r"recently|just started|is working on|this weekend|tomorrow)\b",
    r"\b(actualmente|ahora|en este momento|esta (semana|semana)|este (mes|año|semestre)|la próxima semana|el próximo "
    r"(mes|año)|pronto|planea|está preparando|se prepara para|está estudiando para|recién|acaba de|mañana)\b",
    r"\b(atualmente|agora|esta semana|este mês|próxima semana|está se preparando)\b",
]
MONTHS = (
    "january february march april may june july august september october november december enero febrero marzo "
    "abril mayo junio julio agosto septiembre setiembre octubre noviembre diciembre"
).split()

_P = r"[A-ZÁÉÍÓÚÑ][\wáéíóúñ'-]+(?:[ ,]+(?:de |del |da |do )?[A-ZÁÉÍÓÚÑ][\wáéíóúñ'-]+){0,3}"
# slot: list of regexes whose group "v" is the value
SLOTS: dict[str, list[str]] = {
    "home": [
        rf"\b(?i:lives|living|based|resides|moved|relocated) (?i:in|to) (?P<v>{_P})",
        rf"\b(?i:vive|reside|se mudó|se cambió) (?i:en|a) (?P<v>{_P})",
        rf"\b(?i:mora|morando) (?i:em) (?P<v>{_P})",
        rf"\b(?i:home (?:city|town) is) (?P<v>{_P})",
    ],
    "employer": [
        rf"\b(?i:works? (?:at|for)) (?P<v>{_P})",
        rf"\b(?i:employed (?:at|by)) (?P<v>{_P})",
        rf"\b(?i:trabaja (?:en|para)) (?P<v>{_P})",
        rf"\b(?i:trabalha (?:na|no|em|para)) (?P<v>{_P})",
    ],
    "job": [
        r"\b(?i:works as an?) (?P<v>[\w -]{3,40}?)(?=[,.;]| at | for | and |$)",
        r"\b(?i:trabaja como) (?P<v>[\w áéíóúñ-]{3,40}?)(?=[,.;]| en | para | y |$)",
    ],
    "name": [
        r"\b(?i:name is|is called|goes by|prefers to be called) (?P<v>[A-ZÁÉÍÓÚ][\wáéíóú'-]+)",
        r"\b(?i:se llama|le dicen|prefiere que (?:le|la|lo) llamen) (?P<v>[A-ZÁÉÍÓÚ][\wáéíóú'-]+)",
    ],
    "age": [
        r"\b(?i:is|age is|aged) (?P<v>\d{1,2}) (?i:years old|y/o|yo)\b",
        r"\b(?i:tiene) (?P<v>\d{1,2}) (?i:años)\b",
        r"\b(?i:tem) (?P<v>\d{1,2}) (?i:anos)\b",
    ],
    "language": [
        r"\b(?i:(?:answers?|responses?|replies|respond|reply|write) (?:\w+ ){0,3}in) (?P<v>(?i:English|Spanish|Portuguese|"
        r"French|German|Italian))\b",
        r"\b(?i:(?:responde|respuestas|contesta|escribe)\w* (?:\w+ ){0,3}en) (?P<v>(?i:español|inglés|portugués|francés))\b",
    ],
    "diet": [
        r"\b(?P<v>(?i:vegan|vegetarian|pescatarian|keto|carnivore|halal|kosher))\b",
        r"\b(?P<v>(?i:vegan[oa]|vegetarian[oa]|pescetarian[oa]))\b",
    ],
    "school": [rf"\b(?i:stud(?:ies|ying) at) (?P<v>{_P})", rf"\b(?i:estudia en) (?P<v>{_P})", rf"\b(?i:estuda (?:na|no|em)) (?P<v>{_P})"],
}
_ALIASES = {
    "spanish": "spanish",
    "español": "spanish",
    "english": "english",
    "inglés": "english",
    "portuguese": "portuguese",
    "portugués": "portuguese",
    "french": "french",
    "francés": "french",
    "vegana": "vegan",
    "vegano": "vegan",
    "vegetariana": "vegetarian",
    "vegetariano": "vegetarian",
    "mac": "macos",
    "macbook": "macos",
    "ubuntu": "linux",
    "celíaca": "gluten-free",
    "celíaco": "gluten-free",
    "gluten free": "gluten-free",
}
_DIET_EXCLUSIVE = {"vegan", "vegetarian", "pescatarian", "carnivore"}
PREFERENCE = re.compile(
    r"\b(prefers?|likes? (?:answers|responses|replies)|wants? (?:answers|responses|replies)|asks? (?:me|you|claude|chatgpt|"
    r"gemini) to|always|never|don'?t|avoid|respond|answer|reply|format|tone|concise|brief|bullet|prefiere|quiere que|no usar|"
    r"responde|siempre|nunca)\b",
    re.I,
)


@dataclass
class Finding:
    kind: str  # sensitive | duplicate | conflict | stale
    severity: str
    title: str
    memories: list[Memory]
    detail: str = ""


@dataclass
class Audit:
    memories: list[Memory]
    findings: list[Finding] = field(default_factory=list)
    shared: list[list[Memory]] = field(default_factory=list)

    def of(self, kind: str) -> list[Finding]:
        return [f for f in self.findings if f.kind == kind]

    @property
    def assistants(self) -> list[str]:
        return list(dict.fromkeys(m.assistant for m in self.memories))

    def to_delete(self) -> dict[str, list[tuple[Memory, str]]]:
        """Per assistant, the memories worth deleting or fixing, each with the reason."""
        out: dict[str, list[tuple[Memory, str]]] = defaultdict(list)
        seen: set[str] = set()
        for finding in sorted(self.findings, key=lambda f: {HIGH: 0, REVIEW: 1, INFO: 2}[f.severity]):
            targets = finding.memories[1:] if finding.kind == "duplicate" else finding.memories
            for memory in targets:
                if memory.key in seen:
                    continue
                seen.add(memory.key)
                out[memory.assistant].append((memory, finding.title))
        return out


def _words(text: str) -> list[str]:
    return re.findall(r"[\wáéíóúñãõç]+", text.lower())


_FILLER = {
    "the",
    "a",
    "an",
    "is",
    "are",
    "user",
    "user's",
    "they",
    "their",
    "he",
    "she",
    "his",
    "her",
    "el",
    "la",
    "los",
    "las",
    "de",
    "del",
    "en",
    "y",
    "que",
    "and",
    "to",
    "of",
    "in",
    "for",
    "with",
    "usuario",
    "usuaria",
    "sam",
}


def similarity(a: str, b: str) -> float:
    wa = [w for w in _words(a) if w not in _FILLER]
    wb = [w for w in _words(b) if w not in _FILLER]
    sa, sb = set(wa), set(wb)
    if not sa or not sb:
        return 0.0
    jaccard = len(sa & sb) / len(sa | sb)
    return max(jaccard, SequenceMatcher(None, wa, wb, autojunk=False).ratio() if jaccard > 0.3 else 0.0)


_CARD = re.compile(r"(?<![\d-])(?:\d[ -]?){13,19}(?![\d-])")


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def has_card_number(text: str) -> bool:
    for match in _CARD.finditer(text):
        digits = re.sub(r"\D", "", match.group())
        if 13 <= len(digits) <= 19 and len(set(digits)) > 1 and luhn_ok(digits):
            return True
    return False


def sensitive(memory: Memory) -> list[tuple[str, str, str]]:
    hits = []
    for category, (severity, label, patterns) in SENSITIVE.items():
        matched = any(re.search(p, memory.text, re.I if category not in ("id-number",) else 0) for p in patterns)
        if category == "id-number" and not matched:
            matched = has_card_number(memory.text)
        if matched:
            hits.append((category, severity, label))
    return hits


def stale_reason(memory: Memory, today: date) -> str | None:
    text = memory.text
    for pattern in STALE:
        match = re.search(pattern, text, re.I)
        if match:
            return f'says "{match.group(0)}"'
    for match in re.finditer(r"\b(19|20)\d{2}\b", text):
        year = int(match.group(0))
        if year < today.year:
            return f"mentions {year}"
        if year == today.year:
            month = next((i % 12 + 1 for i, m in enumerate(MONTHS) if re.search(rf"\b{m}\b", text, re.I)), None)
            if month and month < today.month:
                return f"mentions a date earlier this year ({match.group(0)})"
    return None


def slot_values(memory: Memory) -> list[tuple[str, str]]:
    out = []
    for slot, patterns in SLOTS.items():
        for pattern in patterns:
            for match in re.finditer(pattern, memory.text):
                value = match.group("v").strip(" .,").lower()
                value = re.sub(r",.*$", "", value) if slot in ("home", "employer", "school") else value
                value = re.sub(r"\s+(?:and|y|e|with|con)\b.*$", "", value)
                value = _ALIASES.get(value, value)
                if value:
                    out.append((slot, value))
    return list(dict.fromkeys(out))


def is_preference(text: str) -> bool:
    return bool(PREFERENCE.search(text))


def audit(memories: list[Memory], today: date | None = None) -> Audit:
    today = today or date.today()
    result = Audit(memories)
    # sensitive
    for memory in memories:
        hits = sensitive(memory)
        if hits:
            severity = HIGH if any(h[1] == HIGH for h in hits) else REVIEW if any(h[1] == REVIEW for h in hits) else INFO
            labels = ", ".join(h[2] for h in hits)
            result.findings.append(Finding("sensitive", severity, f"mentions {labels}", [memory], ",".join(h[0] for h in hits)))
    # duplicates inside one assistant, and facts shared across assistants
    by_assistant: dict[str, list[Memory]] = defaultdict(list)
    for memory in memories:
        by_assistant[memory.assistant].append(memory)
    for items in by_assistant.values():
        used: set[int] = set()
        for i, a in enumerate(items):
            if i in used:
                continue
            group = [a] + [b for j, b in enumerate(items[i + 1 :], i + 1) if j not in used and similarity(a.text, b.text) >= 0.75]
            if len(group) > 1:
                used.update(items.index(m) for m in group)
                result.findings.append(Finding("duplicate", INFO, "saved more than once", group))
    assistants = list(by_assistant)
    for x, first in enumerate(assistants):
        for second in assistants[x + 1 :]:
            for a in by_assistant[first]:
                for b in by_assistant[second]:
                    if similarity(a.text, b.text) >= 0.6:
                        result.shared.append([a, b])
    # conflicts
    values: dict[str, dict[str, list[Memory]]] = defaultdict(lambda: defaultdict(list))
    for memory in memories:
        for slot, value in slot_values(memory):
            values[slot][value].append(memory)

    def show(slot: str, value: str) -> str:
        return value.title() if slot in ("home", "employer", "school", "name") else value

    for slot, found in values.items():
        distinct = list(found)
        if slot == "diet":
            distinct = [v for v in distinct if v in _DIET_EXCLUSIVE]
        if len(distinct) > 1:
            involved = [m for v in distinct for m in found[v]]
            detail = " vs ".join(f"{show(slot, v)} ({', '.join(dict.fromkeys(m.assistant for m in found[v]))})" for v in distinct)
            result.findings.append(Finding("conflict", REVIEW, f"different answers for your {slot}", involved, f"{slot}: {detail}"))
    # stale
    for memory in memories:
        reason = stale_reason(memory, today)
        if reason:
            result.findings.append(Finding("stale", REVIEW, "probably out of date", [memory], reason))
    return result


def profile(result: Audit, keep_sensitive: bool = False) -> str:
    """One clean, portable memory file: facts and preferences, without duplicates, sensitive data,
    stale entries or unresolved conflicts."""
    flagged: set[str] = set()
    for finding in result.findings:
        if finding.kind == "sensitive" and keep_sensitive:
            continue
        if finding.kind == "duplicate":
            continue
        for memory in finding.memories:
            flagged.add(memory.key)
    kept: list[Memory] = []
    for memory in result.memories:
        if memory.key in flagged:
            continue
        if any(similarity(memory.text, k.text) >= 0.6 for k in kept):
            continue
        kept.append(memory)
    facts = [m.text for m in kept if not is_preference(m.text)]
    prefs = [m.text for m in kept if is_preference(m.text)]
    conflicts = result.of("conflict")
    lines = ["# About me", "", "Facts I want every assistant to know. Checked with memaudit; edit freely.", ""]
    lines += [f"- {fact}" for fact in facts] or ["- (nothing left after removing flagged memories)"]
    lines += ["", "# How I like answers", ""]
    lines += [f"- {pref}" for pref in prefs] or ["- (none found)"]
    if conflicts:
        lines += ["", "# Decide before you paste this", ""]
        lines += [f"- {c.detail[0].upper()}{c.detail[1:]}" for c in conflicts]
    return "\n".join(lines) + "\n"
