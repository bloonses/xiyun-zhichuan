"""导入已授权范唱：python scripts/import_piece.py <piece_id> <音频> <annotation.json>"""
import json
import re
import sys
from pathlib import Path
import librosa
import soundfile as sf

DATA = Path(__file__).resolve().parents[2] / "data" / "pieces"


def main(pid, audio, ann_path):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", pid):
        sys.exit("piece_id 只能含字母、数字、_ 和 -")
    ann = json.loads(Path(ann_path).read_text(encoding="utf-8"))
    y, _ = librosa.load(audio, sr=16000, mono=True)
    if not (ann.get("bpm", 0) > 0 and ann.get("banshi")):
        sys.exit("标注缺少 bpm 或 banshi（板式）")
    prev = 0.0
    for line in ann["lines"]:
        if line["part"] not in ("上句", "下句"):
            sys.exit(f"第{line['line_no']}句 part 应为 上句/下句")
        for c in line["chars"]:
            for n in c["notes"]:
                if not (prev - 0.001 <= n["start"] < n["end"] <= len(y) / 16000 and "midi" in n):
                    sys.exit(f"「{c['text']}」的音符时间或音高有误")
                prev = n["end"]
    out = DATA / pid
    out.mkdir(parents=True, exist_ok=True)
    sf.write(out / "reference.wav", y, 16000)
    ann["piece_id"] = pid
    (out / "annotation.json").write_text(json.dumps(ann, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已导入", out)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
