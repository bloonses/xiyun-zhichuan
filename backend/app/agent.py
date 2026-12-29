"""智能体循环与五个工具。用户身份、评测对象和结果由服务端控制，模型改不了。"""
import json, logging, re
from app import llm, rag, services as s

SYSTEM = """你是保定老调学唱陪练助手，只做练习辅助，不替代传承人教学。
知识问题必须先调用 search_knowledge，只依据返回条目作答并标 [条目编号]；条目里没有就回答「资料中没有」，不得编造剧目、唱词或史实。
分数和偏差只能引用 score_recording 的返回值。用简短中文。"""
STR, INT = {"type": "string"}, {"type": "integer"}


def tool(name, desc, **props):
    return {"name": name, "description": desc,
            "parameters": {"type": "object", "properties": props, "required": list(props)}}


TOOLS = [tool("search_knowledge", "检索知识库", query=STR),
         tool("get_reference", "取范唱某一句的标注", piece_id=STR, line_no=INT),
         tool("score_recording", "评测用户录音", audio_id=STR, piece_id=STR, line_from=INT, line_to=INT),
         tool("generate_exercise", "按薄弱字句出阶梯练习"),
         tool("update_progress", "把本次评测写入学习档案")]
TIPS = {"偏低": "偏低约{v}音分，先听范唱找准音，气息托住再出声。",
        "偏高": "偏高约{v}音分，出声放松些，对着范唱慢唱几遍。",
        "抢拍": "早进约{v}拍，打着拍子念几遍，到拍点再张口。",
        "拖拍": "晚进约{v}拍，提前换气，拍点上直接出字。",
        "未检出": "没有检测到，先单独练这个字再合句。"}


def new_state(request=None):
    return {"request": request, "used": [], "seen": "", "hits": {}, "result": None, "saved": False, "piece_id": None}


def save(user, state):
    if not state["result"]:
        return {"error": "还没有评测结果"}
    if not state["saved"]:
        s.update_progress(user, state["piece_id"], state["result"])
        state["saved"] = True
    return {"saved": True}


def execute(user, name, args, state):
    state["used"].append(name)
    if name == "search_knowledge":
        hits = rag.search(args["query"])
        state["hits"].update({h["id"]: h for h in hits})
        return hits or {"result": "资料中没有"}
    if name == "get_reference":
        return s.get_reference(args["piece_id"], int(args["line_no"]))
    if name == "score_recording":
        audio_id, piece_id, lines = state["request"] or (
            args["audio_id"], args["piece_id"], (int(args["line_from"]), int(args["line_to"])))
        r = s.score_recording(user, audio_id, piece_id, lines)
        state.update(result=r, piece_id=piece_id, saved=False)
        return {k: r[k] for k in ("pitch_score", "rhythm_score", "issues")}
    if name == "generate_exercise":
        return s.generate_exercise(user)
    if name == "update_progress":
        return save(user, state)
    return {"error": "未知工具"}


def run(user, prompt, state):
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    for _ in range(6):
        calls, text = llm.call(messages, TOOLS)
        if not calls:
            return text
        messages.append(llm.as_message(text, calls))
        for c in calls:
            try:
                out = execute(user, c["name"], c["args"], state)
            except Exception as e:
                out = {"error": str(e)}
            content = json.dumps(out, ensure_ascii=False)
            state["seen"] += content
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": content})
    raise RuntimeError("工具调用轮数过多")


def grounded(text, seen):
    """小数和大于 10 的整数必须在工具结果里出现过。"""
    return all(("." not in n and int(n) <= 10) or n in seen for n in re.findall(r"\d+(?:\.\d+)?", text))


def chat(user, question):
    if llm.available():
        try:
            state = new_state()
            text = run(user, question, state)
            hits = list(state["hits"].values())
            if state["used"] and set(state["used"]) == {"search_knowledge"} and not hits:
                return {"answer": "资料中没有。", "citations": [], "mode": "model"}
            if state["used"] and text and grounded(text, state["seen"]):
                cited = [h for h in hits if f"[{h['id']}]" in text]
                return {"answer": text, "citations": cited or ([] if "资料中没有" in text else hits), "mode": "model"}
        except Exception:
            logging.warning("模型调用失败，使用兜底", exc_info=True)
    hits = rag.search(question)
    answer = "资料中的相关内容：\n" + "\n".join(f"{h['text']} [{h['id']}]" for h in hits) if hits else "资料中没有。"
    return {"answer": answer, "citations": hits, "mode": "offline"}


def coach(user, audio_id, piece_id, lines=None):
    if lines is None:
        nums = [l["line_no"] for l in s.annotation(piece_id)["lines"]]
        lines = (nums[0], nums[-1])
    state, advice = new_state((audio_id, piece_id, lines)), None
    if llm.available():
        try:
            advice = run(user, f"评测录音并写入档案，再给每个问题一句改法。audio_id={audio_id} "
                               f"piece_id={piece_id} line_from={lines[0]} line_to={lines[1]}", state)
        except Exception:
            logging.warning("模型调用失败，使用兜底", exc_info=True)
    if state["result"] is None:  # 模型没评测：服务端自己算，丢弃它的文字
        execute(user, "score_recording", {}, state)
        advice = None
    save(user, state)
    mode = "model"
    if not advice or not grounded(advice, state["seen"]):
        lines_out = [f"「{i['text']}」" + TIPS[i["type"]].format(v=i["value"]) for i in state["result"]["issues"]]
        advice, mode = "\n".join(lines_out) or "各字都在阈值内，可以进入下一级练习。", "offline"
    return {"result": state["result"], "advice": advice, "mode": mode}
