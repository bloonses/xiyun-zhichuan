"""OpenAI 兼容适配：chat(tools) / responses / json 三种工具调用。内部统一用 chat 消息格式。"""
import json, os
import httpx


def available():
    return bool(os.getenv("LLM_API_KEY") and os.getenv("LLM_MODEL"))


def post(path, body):
    base = (os.getenv("LLM_BASE_URL") or "https://api.scnet.cn/api/llm/v1").rstrip("/")
    r = httpx.post(base + path, json=body, timeout=40,
                   headers={"Authorization": f"Bearer {os.getenv('LLM_API_KEY')}"})
    r.raise_for_status()
    return r.json()


def embed(model, texts):
    return [d["embedding"] for d in post("/embeddings", {"model": model, "input": texts})["data"]]


def as_message(text, calls):
    return {"role": "assistant", "content": text, "tool_calls": [
        {"id": c["id"], "type": "function",
         "function": {"name": c["name"], "arguments": json.dumps(c["args"], ensure_ascii=False)}} for c in calls]}


def call(messages, tools, mode=None):
    """返回 (工具调用列表, 文字)。"""
    mode = mode or os.getenv("LLM_TOOL_MODE") or "chat"
    base = {"model": os.getenv("LLM_MODEL")}
    if mode == "chat":
        msg = post("/chat/completions", {**base, "messages": messages, "temperature": 0.2,
                   "tools": [{"type": "function", "function": t} for t in tools]})["choices"][0]["message"]
        return [{"id": c["id"], "name": c["function"]["name"], "args": json.loads(c["function"]["arguments"] or "{}")}
                for c in msg.get("tool_calls") or []], msg.get("content") or ""
    if mode == "responses":
        items, pending = [], {}
        for m in messages:
            if m.get("tool_calls"):
                pending.update({c["id"]: c["function"] for c in m["tool_calls"]})
            elif m["role"] == "tool":
                key = m["tool_call_id"]
                items += [{"type": "function_call", "call_id": key, **pending[key]},
                          {"type": "function_call_output", "call_id": key, "output": m["content"]}]
            else:
                items.append(m)
        out = post("/responses", {**base, "input": items, "store": False,
                   "tools": [{"type": "function", **t} for t in tools]})["output"]
        calls = [{"id": o["call_id"], "name": o["name"], "args": json.loads(o["arguments"] or "{}")}
                 for o in out if o["type"] == "function_call"]
        return calls, "".join(p.get("text", "") for o in out if o["type"] == "message" for p in o["content"])
    guide = ("\n可用工具：" + json.dumps(tools, ensure_ascii=False) +
             '\n只输出 JSON：调用工具用 {"tool":"名称","arguments":{}}，回答用 {"answer":"..."}。')
    conv = []
    for m in messages:
        if m["role"] == "system":
            conv.append({"role": "system", "content": m["content"] + guide})
        elif m.get("tool_calls"):
            f = m["tool_calls"][0]["function"]
            conv.append({"role": "assistant", "content": json.dumps(
                {"tool": f["name"], "arguments": json.loads(f["arguments"])}, ensure_ascii=False)})
        elif m["role"] == "tool":
            conv.append({"role": "user", "content": "工具返回：" + m["content"]})
        else:
            conv.append(m)
    msg = post("/chat/completions", {**base, "messages": conv, "temperature": 0.2,
               "response_format": {"type": "json_object"}})["choices"][0]["message"]
    data = json.loads(msg["content"])
    if data.get("tool"):
        return [{"id": f"call_{len(messages)}", "name": data["tool"], "args": data.get("arguments") or {}}], ""
    return [], str(data.get("answer", ""))
