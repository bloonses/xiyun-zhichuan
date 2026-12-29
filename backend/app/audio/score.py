"""音频评测：pYIN 提音高 → 移调补偿 + DTW → 逐字音高与起音偏差。
分数 = 100×(1 − p×(0.5+0.5s))：p=超阈值字数占比，s=超出部分平均严重度(0~1)，
偏差达 200 音分 / 0.5 拍时 s=1；未检出的字按 s=1 计。起音按整体速度和起唱延迟校正。"""
import json
from pathlib import Path
import librosa
import numpy as np
from scipy.stats import theilslopes

SR, HOP = 16000, 160
CENTS_TH, BEAT_TH = 30.0, 0.125


def features(path):
    y, _ = librosa.load(path, sr=SR, mono=True)
    f0, voiced, _ = librosa.pyin(y, fmin=65, fmax=1050, sr=SR, frame_length=1024, hop_length=HOP)
    rms = librosa.feature.rms(y=y, frame_length=320, hop_length=HOP)[0]
    n = min(len(f0), len(rms))
    loud = rms[:n] > 0.3 * np.percentile(rms[:n], 90)
    idx = np.flatnonzero(voiced[:n] & loud)  # 保留原始时间戳
    edges = np.flatnonzero(loud & ~np.r_[False, loud[:-1]]) * HOP / SR  # 能量起点
    return idx * HOP / SR, librosa.hz_to_midi(f0[idx]), edges


def snap(t, edges, window):
    if len(edges):
        e = edges[np.argmin(np.abs(edges - t))]
        if abs(e - t) <= window:
            return float(e)
    return float(t)


def score(piece_dir, user_wav, lines=None):
    """lines=(起句号, 止句号)，None 为整段。"""
    piece = Path(piece_dir)
    ann = json.loads((piece / "annotation.json").read_text(encoding="utf-8"))
    beat = 60 / ann["bpm"]
    chars = [{"text": c["text"], "line_no": l["line_no"],
              "start": c["notes"][0]["start"], "end": c["notes"][-1]["end"]}
             for l in ann["lines"] if lines is None or lines[0] <= l["line_no"] <= lines[1]
             for c in l["chars"]]
    if not chars:
        raise ValueError("所选句子不存在")
    rt, rm, redges = features(piece / "reference.wav")
    keep = (rt >= chars[0]["start"] - 0.1) & (rt <= chars[-1]["end"] + 0.1)
    rt, rm = rt[keep], rm[keep]
    ut, um, uedges = features(user_wav)
    if len(um) < 20:
        raise ValueError("没有检测到足够的人声，请靠近麦克风重录")

    shift = np.median(um) - np.median(rm)  # 整体移调（半音）
    for _ in range(2):
        cost = np.minimum(np.abs((um - shift)[:, None] - rm[None, :]), 3.0)
        _, path = librosa.sequence.dtw(C=cost)
        ui, ri = path[::-1].T
        shift = np.median(um[ui] - rm[ri])

    for c in chars:
        body = (rt[ri] >= c["start"] + 0.03) & (rt[ri] <= c["end"] - 0.08)
        n_ref, n_user = len(np.unique(ri[body])), len(np.unique(ui[body]))
        c["missing"] = bool(n_ref == 0 or n_user < 0.35 * n_ref)
        if c["missing"]:
            continue
        c["cents"] = float(100 * np.median(um[ui[body]] - shift - rm[ri[body]]))
        whole = (rt[ri] >= c["start"] - 0.02) & (rt[ri] <= c["end"])
        c["ref_on"] = snap(c["start"], redges, 0.2 * beat)
        c["user_on"] = snap(ut[ui[whole][0]], uedges, 0.4 * beat)

    found = [c for c in chars if not c["missing"]]
    if not found:
        raise ValueError("没有匹配到任何字，请确认唱的是所选段落")
    x = np.array([c["ref_on"] for c in found])
    y = np.array([c["user_on"] for c in found])
    slope = float(np.clip(theilslopes(y, x)[0], 0.8, 1.25)) if len(found) >= 4 else 1.0
    offset = np.median(y - slope * x)
    for c, a, b in zip(found, x, y):
        c["beats"] = float((b - slope * a - offset) / beat)

    def grade(key, th, full):
        sev = [1.0 if c["missing"] else min((abs(c[key]) - th) / (full - th), 1.0)
               for c in chars if c["missing"] or abs(c[key]) > th]
        s = np.mean(sev) if sev else 0.0
        return round(float(100 * (1 - len(sev) / len(chars) * (0.5 + 0.5 * s))), 1)

    issues = []
    for c in chars:
        base = {"text": c["text"], "line_no": c["line_no"]}
        if c["missing"]:
            issues.append({**base, "type": "未检出", "value": None})
            continue
        if abs(c["cents"]) > CENTS_TH:
            issues.append({**base, "type": "偏高" if c["cents"] > 0 else "偏低",
                           "value": round(abs(c["cents"]))})
        if abs(c["beats"]) > BEAT_TH:
            issues.append({**base, "type": "拖拍" if c["beats"] > 0 else "抢拍",
                           "value": round(abs(c["beats"]), 2)})
    curve = {int(j): [round(float(rt[j]), 2), round(float(rm[j]), 2), round(float(um[i] - shift), 2)]
             for i, j in zip(ui, ri)}
    return {"pitch_score": grade("cents", CENTS_TH, 200), "rhythm_score": grade("beats", BEAT_TH, 0.5),
            "transpose_semitones": round(float(shift), 2), "issues": issues,
            "chars": [{k: c.get(k) for k in ("text", "line_no", "cents", "beats", "missing", "start", "end")} for c in chars],
            "curve": list(curve.values())[::3]}
