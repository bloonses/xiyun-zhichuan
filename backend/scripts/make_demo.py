"""生成演示用合成音范唱与标注（占位字，非真实唱段）。"""
import json
from pathlib import Path
import numpy as np
import soundfile as sf

SR, BPM = 16000, 100
BEAT = 60 / BPM
MELODY = [[[62], [65], [67, 65], [62], [62]], [[64], [67], [69, 67], [65], [62, 60]]]


def annotation():
    t, n, lines = 0.2, 0, []
    for no, (part, line) in enumerate(zip(("上句", "下句"), MELODY), 1):
        chars = []
        for pitches in line:
            n, notes = n + 1, []
            for m in pitches:
                notes.append({"midi": m, "start": round(t, 3), "end": round(t + BEAT, 3)})
                t += BEAT
            chars.append({"text": f"字{n}", "notes": notes})
        lines.append({"line_no": no, "part": part, "chars": chars})
        t += BEAT
    return {"piece_id": "demo", "title": "演示用合成音（非真实唱段）", "synthetic": True,
            "banshi": "演示", "bpm": BPM, "lines": lines}


def synth(chars, path, detune=None, early=None, transpose=0.0, lead=0.0, skip=()):
    """detune={第几字: 音分}，early={第几字: 提前拍数}。"""
    detune, early = detune or {}, early or {}
    y = np.zeros(int((chars[-1]["notes"][-1]["end"] + lead + 0.5) * SR))
    for i, c in enumerate(chars, 1):
        if i in skip:
            continue
        notes = c["notes"]
        start = notes[0]["start"] - early.get(i, 0) * BEAT
        end = notes[-1]["end"] - early.get(i + 1, 0) * BEAT - 0.06  # 字间空隙
        t = np.arange(int(start * SR), int(end * SR))
        midi = np.full(len(t), float(notes[0]["midi"]))
        for note in notes[1:]:
            midi[t >= int(note["start"] * SR)] = note["midi"]
        midi += transpose + detune.get(i, 0) / 100
        phase = 2 * np.pi * np.cumsum(440 * 2 ** ((midi - 69) / 12)) / SR
        k = np.arange(len(t))
        env = np.minimum(1, np.minimum(k, k[::-1]) / (0.02 * SR))
        y[t + int(lead * SR)] = 0.3 * env * (np.sin(phase) + 0.4 * np.sin(2 * phase) + 0.2 * np.sin(3 * phase))
    sf.write(path, y, SR)


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    ann = annotation()
    (out / "annotation.json").write_text(json.dumps(ann, ensure_ascii=False, indent=1), encoding="utf-8")
    synth([c for l in ann["lines"] for c in l["chars"]], out / "reference.wav")


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[2] / "data" / "pieces" / "demo")
    # 带三处已知错误的演示录音：字3、字7 低 40 音分，字5 抢 1/4 拍
    takes = Path(__file__).resolve().parents[2] / "data" / "demo_takes"
    takes.mkdir(parents=True, exist_ok=True)
    synth([c for l in annotation()["lines"] for c in l["chars"]], takes / "errors.wav",
          detune={3: -40, 7: -40}, early={5: 0.25})
