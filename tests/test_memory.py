# test_memory.py - Kale remembering and forgetting.
import memory
import tools


def test_remembers_and_finds_a_fact():
    assert tools.remember("Lloyd has rugby on Tuesdays and Thursdays").startswith("Remembered")
    assert "rugby" in tools.recall("when is rugby")


def test_no_duplicate_facts():
    memory.add_fact("Lloyd's micro econ exam is in January")
    assert memory.add_fact("lloyd's micro econ exam is in january") == "Already knew that."
    assert len(memory.load_facts()) == 1


def test_forget_removes_only_matching_facts():
    memory.add_fact("Lloyd has rugby on Tuesdays")
    memory.add_fact("Lloyd's favourite team is Liverpool")
    assert "Forgotten 1" in tools.forget("rugby")
    facts = [f["fact"] for f in memory.load_facts()]
    assert facts == ["Lloyd's favourite team is Liverpool"]


def test_searches_past_conversations():
    memory.log_exchange("what's the excel test on", "Pivot tables and VLOOKUP, apparently.")
    assert "VLOOKUP" in tools.recall("excel test")


def test_nothing_found():
    assert tools.recall("spaceships") == "Nothing saved about that."


def test_half_written_history_line_is_skipped(fresh_kale_home):
    memory.log_exchange("hi", "Alright.")
    with open(fresh_kale_home / "history.jsonl", "a") as f:
        f.write('{"time": "2026-12-14T22:00:00", "you": "cut o')  # laptop died mid-save
    assert len(memory.recent_exchanges(10)) == 1


def test_brain_context_has_facts_and_recent_chat():
    memory.add_fact("Lloyd studies ITMB at Manchester")
    memory.log_exchange("open firefox", "Firefox, coming up.")
    context = memory.context_for_brain()
    assert "ITMB" in context and "open firefox" in context


def test_empty_memory_gives_empty_context():
    assert memory.context_for_brain() == ""
