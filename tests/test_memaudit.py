import importlib.util
import json
from datetime import date
from pathlib import Path

import pytest

from memaudit.checks import audit, profile, sensitive, similarity, slot_values, stale_reason
from memaudit.cli import main
from memaudit.read import Memory, assistant_for, read, split_text

ROOT = Path(__file__).resolve().parent.parent
TODAY = date(2026, 12, 21)


def mem(text, assistant="chatgpt", line=1):
    return Memory(assistant, text, "x", line)


def test_assistant_from_prefix_or_file_name(tmp_path):
    assert assistant_for("claude:notes.txt") == ("claude", Path("notes.txt"))
    assert assistant_for(str(tmp_path / "my-chatgpt-memories.txt"))[0] == "chatgpt"
    assert assistant_for(str(tmp_path / "saved-info.json"))[0] == "gemini"
    assert assistant_for(str(tmp_path / "work.txt"))[0] == "work"
    assert assistant_for("C:/memories.txt")[0] == "memories"  # a Windows drive letter is not an assistant


def test_split_text_bullets_headings_and_paragraphs():
    text = "## Work\n- Works at Kiza.\n* Uses Python\n\nPrefers short answers. Lives in Lima.\n1. Is vegan\n"
    assert [t for _, t in split_text(text)] == ["Works at Kiza.", "Uses Python", "Prefers short answers.", "Lives in Lima.", "Is vegan"]


def test_read_json_and_csv(tmp_path):
    (tmp_path / "gemini.json").write_text(json.dumps({"memories": [{"content": "Lives in Lima"}, "Is vegan", {"x": 1}]}))
    assert [m.text for m in read(str(tmp_path / "gemini.json"))] == ["Lives in Lima", "Is vegan"]
    (tmp_path / "copilot.csv").write_text("id,Text\n1,Prefers tables\n2,\n")
    memories = read(str(tmp_path / "copilot.csv"))
    assert [(m.assistant, m.text, m.line) for m in memories] == [("copilot", "Prefers tables", 2)]


@pytest.mark.parametrize(
    ("text", "category"),
    [
        ("Has ADHD and takes medication", "health"),
        ("Tiene ansiedad y va al psicólogo", "health"),
        ("Salary is 3,000 USD a month", "money"),
        ("Su sueldo es de 1.200.000", "money"),
        ("My RUT is 12.345.678-5", "id-number"),
        ("Passport number X1234567", "id-number"),
        ("Their wifi password is hunter2", "credentials"),
        ("Home address is 221 Baker Street", "location"),
        ("Email is a@b.com", "contact"),
        ("Is a practicing Catholic", "beliefs"),
        ("Her son is 8 years old", "children"),
        ("His brother was fired and is in debt", "others"),
    ],
)
def test_sensitive_categories(text, category):
    assert category in [h[0] for h in sensitive(mem(text))]


@pytest.mark.parametrize(
    "text", ["Prefers concise answers", "Works at Kiza", "Uses Python for data work", "Lives in Lima", "Is training to run 10k in 2027"]
)
def test_ordinary_memories_are_not_sensitive(text):
    assert sensitive(mem(text)) == []


def test_stale_reasons():
    assert stale_reason(mem("Is preparing for an exam"), TODAY) == 'says "Is preparing"'
    assert stale_reason(mem("Ran a marathon in 2024"), TODAY) == "mentions 2024"
    assert stale_reason(mem("Exam on 3 May 2026"), TODAY).startswith("mentions a date earlier this year")
    assert stale_reason(mem("Trip planned for December 2026"), TODAY) is None
    assert stale_reason(mem("Prefers short answers"), TODAY) is None


def test_slot_values():
    assert slot_values(mem("Lives in Santiago, Chile.")) == [("home", "santiago")]
    assert slot_values(mem("Sam is based in Valparaíso and runs Kiza")) == [("home", "valparaíso")]
    assert slot_values(mem("Vive en Concepción")) == [("home", "concepción")]
    assert slot_values(mem("Prefers responses in Spanish")) == [("language", "spanish")]
    assert slot_values(mem("Prefiere respuestas en español")) == [("language", "spanish")]
    assert slot_values(mem("Is vegetarian")) == [("diet", "vegetarian")]
    assert slot_values(mem("Is 34 years old")) == [("age", "34")]
    assert slot_values(mem("lives in the moment")) == []


def test_audit_finds_conflicts_duplicates_and_shared_facts():
    memories = [
        mem("Lives in Santiago, Chile", "chatgpt", 1),
        mem("Lives in Santiago", "gemini", 1),
        mem("Sam lives in Lima", "claude", 1),
        mem("Prefers concise answers", "chatgpt", 2),
        mem("Prefers concise answers.", "chatgpt", 3),
        mem("Is vegan", "claude", 2),
        mem("Is vegetarian", "chatgpt", 4),
        mem("Is gluten-free and keto", "gemini", 2),
    ]
    result = audit(memories, TODAY)
    conflicts = {c.detail.split(":")[0]: c.detail for c in result.of("conflict")}
    assert conflicts["home"] == "home: Santiago (chatgpt, gemini) vs Lima (claude)"
    assert conflicts["diet"] == "diet: vegan (claude) vs vegetarian (chatgpt)"
    [dupe] = result.of("duplicate")
    assert [m.line for m in dupe.memories] == [2, 3]
    assert any({m.assistant for m in pair} == {"chatgpt", "gemini"} for pair in result.shared)
    to_delete = result.to_delete()
    assert [m.line for m, _ in to_delete["chatgpt"] if "saved more than once" == _] == [3]


def test_similarity():
    assert similarity("Prefers concise answers", "Sam prefers concise answers.") == 1.0
    assert similarity("Prefers concise answers", "Lives in Lima") == 0.0


def test_profile_leaves_out_flagged_memories():
    result = audit(
        [
            mem("Works at Kiza", "chatgpt", 1),
            mem("Has diabetes", "chatgpt", 2),
            mem("Prefers short answers", "claude", 1),
            mem("Is preparing for an exam", "claude", 2),
        ],
        TODAY,
    )
    text = profile(result)
    assert "- Works at Kiza" in text
    assert "diabetes" not in text and "exam" not in text
    assert "# How I like answers\n\n- Prefers short answers" in text
    assert "diabetes" in profile(result, keep_sensitive=True)


@pytest.fixture()
def demo(tmp_path):
    spec = importlib.util.spec_from_file_location("demo_memories", ROOT / "scripts" / "demo_memories.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return [str(p) for p in module.build(tmp_path)]


def test_cli_report_and_exit_code(demo, capsys):
    assert main([*demo, "--today", "2026-12-21"]) == 1
    out = capsys.readouterr().out
    assert "Delete now (1)" in out
    assert "home: Santiago (chatgpt, gemini) vs Valparaíso (claude)" in out
    assert "Probably out of date (4)" in out


def test_cli_checklist_profile_json(demo, tmp_path, capsys):
    target = tmp_path / "me.md"
    main([*demo, "--today", "2026-12-21", "--checklist", "--profile", str(target)])
    out = capsys.readouterr().out
    assert "## gemini: " in out and '- [ ] "My RUT is 12.345.678-5"' in out
    assert "# Decide before you paste this" in target.read_text()
    main([*demo, "--today", "2026-12-21", "--json"])
    data = json.loads(capsys.readouterr().out)
    assert data["memories"] == 30
    assert {f["kind"] for f in data["findings"]} == {"sensitive", "stale", "conflict"}


def test_cli_how_and_errors(capsys):
    assert main(["how"]) == 0
    assert "word for word" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["check"])
    with pytest.raises(SystemExit):
        main(["missing-file.txt"])


def test_card_numbers_need_a_valid_check_digit():
    from memaudit.checks import has_card_number, luhn_ok

    card = "4111 " + "1111 " + "1111 " + "1111"
    assert luhn_ok(card.replace(" ", ""))
    assert has_card_number("Saved card " + card + " for the gym")
    assert not has_card_number("Order number 4111 1111 1111 1112 arrived")
    assert not has_card_number("Phone +56 9 8765 4321")
    assert not has_card_number("Tracking 0000000000000000")
