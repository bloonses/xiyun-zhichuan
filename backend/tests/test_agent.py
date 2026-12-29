import json, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import agent, llm, rag, services
from scripts.make_demo import annotation, build, synth


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(services, "DATA", tmp_path)
    for key in ("LLM_API_KEY", "LLM_MODEL", "EMBEDDING_MODEL", "LLM_TOOL_MODE"):
        monkeypatch.delenv(key, raising=False)


def model(monkeypatch, *steps):
    it = iter(steps)

    def fake(messages, tools, mode=None):
        step = next(it)
        return ([], step) if isinstance(step, str) else ([{"id": "c", "name": step[0], "args": step[1]}], "")

    monkeypatch.setattr(llm, "available", lambda: True)
    monkeypatch.setattr(llm, "call", fake)


def test_offline_kb():
    a = agent.chat("u", "经典剧目有哪些？")
    assert "潘杨讼" in a["answer"] and a["citations"][0]["id"] == "K4"
    for q in ("老调的行当有哪些？", "板式有哪些？"):
        assert agent.chat("u", q)["answer"] == "资料中没有。"


def test_model_answers_are_checked(monkeypatch):
    model(monkeypatch, ("search_knowledge", {"query": "经典剧目"}), "有《潘杨讼》[K4]")
    assert [c["id"] for c in agent.chat("u", "经典剧目")["citations"]] == ["K4"]
    model(monkeypatch, "行当有十种")  # 不查资料就答
    assert agent.chat("u", "行当")["answer"] == "资料中没有。"
    model(monkeypatch, ("search_knowledge", {"query": "国家级非遗"}), "2011年列入")  # 编造数字
    assert agent.chat("u", "国家级非遗")["mode"] == "offline"


def test_coach(tmp_path, monkeypatch):
    build(tmp_path / "pieces" / "demo")
    synth([c for l in annotation()["lines"] for c in l["chars"]], tmp_path / "u.wav", detune={7: -40})
    user = "a" * 32
    audio = services.save_recording(user, (tmp_path / "u.wav").read_bytes())

    def rows():
        with services.db() as con:
            return con.execute("SELECT COUNT(*) FROM results").fetchone()[0]

    model(monkeypatch, ("score_recording", {"audio_id": "瞎编"}), ("update_progress", {}), "「字7」偏低，托住气息。")
    r = agent.coach(user, audio, "demo")
    assert r["mode"] == "model" and r["result"]["issues"][0]["text"] == "字7" and rows() == 1
    model(monkeypatch, "偏低约99音分")  # 没评测就编数
    r = agent.coach(user, audio, "demo")
    assert r["mode"] == "offline" and "字7" in r["advice"] and rows() == 2
    monkeypatch.setattr(llm, "call", lambda *a: 1 / 0)  # 断网
    assert agent.coach(user, audio, "demo")["mode"] == "offline"


@pytest.mark.parametrize("mode,reply", [
    ("chat", {"choices": [{"message": {"tool_calls": [{"id": "1", "function": {"name": "t", "arguments": "{}"}}]}}]}),
    ("responses", {"output": [{"type": "function_call", "call_id": "1", "name": "t", "arguments": "{}"}]}),
    ("json", {"choices": [{"message": {"content": '{"tool":"t","arguments":{}}'}}]})])
def test_adapters(monkeypatch, mode, reply):
    sent = []
    monkeypatch.setattr(llm, "post", lambda path, body: sent.append(body) or reply)
    msgs = [{"role": "system", "content": "s"}, {"role": "user", "content": "q"}]
    calls, _ = llm.call(msgs, [], mode)
    assert calls[0]["name"] == "t"
    llm.call(msgs + [llm.as_message("", calls), {"role": "tool", "tool_call_id": calls[0]["id"], "content": "RESULT"}], [], mode)
    assert "RESULT" in json.dumps(sent[-1])


def test_faiss_path(monkeypatch):
    monkeypatch.setenv("EMBEDDING_MODEL", "m")
    monkeypatch.setenv("LLM_API_KEY", "k")
    monkeypatch.setattr(llm, "embed", lambda m, t: [[float(i == j) for j in range(4)] for i in range(4)] + [[0, 0, 1, 0]])
    assert [d["id"] for d in rag.search("x")] == ["K3"]
