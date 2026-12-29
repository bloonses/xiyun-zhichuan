"""用你的 key 测三种工具调用方式：python scripts/check_llm.py"""
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")
sys.path.insert(0, str(ROOT / "backend"))
from app import llm

TOOL = [{"name": "get_code", "description": "取暗号", "parameters": {"type": "object", "properties": {}}}]
if not llm.available():
    sys.exit("请先在 .env 填 LLM_API_KEY 和 LLM_MODEL")
for mode in ("chat", "responses", "json"):
    msgs = [{"role": "system", "content": "按需调用工具。"},
            {"role": "user", "content": "调用 get_code，然后把暗号告诉我。"}]
    try:
        calls, text = llm.call(msgs, TOOL, mode)
        assert calls, "模型没有调用工具"
        msgs += [llm.as_message(text, calls), {"role": "tool", "tool_call_id": calls[0]["id"], "content": "暗号是河西"}]
        assert "河西" in llm.call(msgs, TOOL, mode)[1], "没有用上工具结果"
        print("可用：LLM_TOOL_MODE=" + mode)
    except Exception as e:
        print(f"不可用：{mode}（{e}）")
