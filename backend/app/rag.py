"""knowledge/*.md 按“## 编号 标题”切条。配了 embedding 用 FAISS，否则或出错时用 BM25。"""
import logging, math, os, re
from collections import Counter
from pathlib import Path
from app import llm

KB = Path(os.getenv("KNOWLEDGE_DIR", Path(__file__).resolve().parents[2] / "knowledge"))
GENERIC = re.compile(r"保定老调|老调|保定|什么|哪些|怎么|请问|介绍|一下|知道|[的是有吗呢了么和与在，。？！、《》「」\s]")


def entries():
    out = []
    for path in sorted(KB.glob("*.md")):
        for block in re.split(r"^## ", path.read_text(encoding="utf-8"), flags=re.M)[1:]:
            head, _, body = block.partition("\n")
            key, _, title = head.partition(" ")
            out.append({"id": key, "title": title, "text": body.strip()})
    return out


def grams(text):
    return [p[i:i + 2] for p in GENERIC.split(text) for i in range(len(p) - 1)]


def bm25(query, docs):
    if not GENERIC.sub("", query):  # 只问老调本身
        return docs[:1]
    tfs = [Counter(grams(f"{d['title']} {d['text']}")) for d in docs]
    avg = sum(sum(t.values()) for t in tfs) / len(tfs) or 1
    scored = []
    for d, tf in zip(docs, tfs):
        score = 0.0
        for g in set(grams(query)):
            if tf[g]:
                df = sum(1 for t in tfs if t[g])
                idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
                score += idf * tf[g] * 2.5 / (tf[g] + 1.5 * (0.25 + 0.75 * sum(tf.values()) / avg))
        if score:
            scored.append((score, d))
    return [d for _, d in sorted(scored, key=lambda x: -x[0])[:3]]


def search(query):
    docs = entries()
    model = os.getenv("EMBEDDING_MODEL")
    if docs and model and os.getenv("LLM_API_KEY"):
        try:
            import faiss
            import numpy as np
            vecs = np.array(llm.embed(model, [d["text"] for d in docs] + [query]), dtype="float32")
            faiss.normalize_L2(vecs)
            index = faiss.IndexFlatIP(vecs.shape[1])
            index.add(vecs[:-1])
            scores, ids = index.search(vecs[-1:], min(3, len(docs)))
            floor = float(os.getenv("EMBEDDING_MIN_SCORE", "0.5"))
            return [docs[i] for s, i in zip(scores[0], ids[0]) if s >= floor]
        except Exception:
            logging.warning("向量检索失败，改用 BM25", exc_info=True)
    return bm25(query, docs) if docs else []
