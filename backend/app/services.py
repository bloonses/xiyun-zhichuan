"""业务层。下一步智能体的工具直接调用这里的函数。"""
import hashlib, io, json, os, re, shutil, sqlite3, subprocess, uuid
from contextlib import closing
from pathlib import Path
import soundfile as sf
from app.audio.score import BEAT_TH, CENTS_TH, score

DATA = Path(os.getenv("DATA_DIR", Path(__file__).resolve().parents[2] / "data"))
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
MAX_BYTES = 20 * 2**20


def user_id(device_id):
    if not re.fullmatch(r"[A-Za-z0-9-]{16,64}", device_id or ""):
        raise PermissionError("缺少或无效的设备 ID")
    return hashlib.sha256(device_id.encode()).hexdigest()[:32]


def db():
    (DATA / "user").mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DATA / "user" / "app.db")
    con.execute("PRAGMA secure_delete=ON")
    con.execute("CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, uid TEXT, payload TEXT)")
    return con


def piece_dir(piece_id):
    d = DATA / "pieces" / piece_id
    if not SAFE_ID.fullmatch(piece_id) or not (d / "annotation.json").is_file():
        raise FileNotFoundError("没有这个选段")
    return d


def annotation(piece_id):
    return json.loads((piece_dir(piece_id) / "annotation.json").read_text(encoding="utf-8"))


def list_pieces():
    out = []
    for path in sorted((DATA / "pieces").glob("*/annotation.json")):
        pid = path.parent.name
        a = annotation(pid)
        out.append({"piece_id": pid, "title": a.get("title", pid), "synthetic": a.get("synthetic", False),
                    "banshi": a["banshi"], "bpm": a["bpm"], "line_nos": [l["line_no"] for l in a["lines"]]})
    return out


def _line(piece_id, line_no):
    a = annotation(piece_id)
    line = next((l for l in a["lines"] if l["line_no"] == line_no), None)
    if not line:
        raise FileNotFoundError("没有这一句")
    t0 = max(0.0, line["chars"][0]["notes"][0]["start"] - 0.1)
    return a, line, t0, line["chars"][-1]["notes"][-1]["end"] + 0.1


def get_reference(piece_id, line_no):
    a, line, t0, _ = _line(piece_id, line_no)
    return {"piece_id": piece_id, "line_no": line_no, "part": line["part"], "banshi": a["banshi"],
            "bpm": a["bpm"], "audio_url": f"/api/pieces/{piece_id}/lines/{line_no}/audio",
            "chars": [{"text": c["text"], "start": round(c["notes"][0]["start"] - t0, 3),
                       "end": round(c["notes"][-1]["end"] - t0, 3),
                       "notes": [n["midi"] for n in c["notes"]]} for c in line["chars"]]}


def line_audio(piece_id, line_no):
    _, _, t0, t1 = _line(piece_id, line_no)
    y, sr = sf.read(piece_dir(piece_id) / "reference.wav")
    buf = io.BytesIO()
    sf.write(buf, y[int(t0 * sr):int(t1 * sr)], sr, format="WAV")
    return buf.getvalue()


def save_recording(uid, raw):
    if len(raw) > MAX_BYTES:
        raise ValueError("录音文件超过 20MB")
    audio_id, folder = uuid.uuid4().hex, DATA / "user" / uid
    folder.mkdir(parents=True, exist_ok=True)
    src, out = folder / f"{audio_id}.src", folder / f"{audio_id}.wav"
    src.write_bytes(raw)
    try:  # 只允许读本地文件，防止恶意播放列表让 ffmpeg 访问网络
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "file", "-i", str(src),
                        "-t", "180", "-ac", "1", "-ar", "16000", "-y", str(out)],
                       check=True, timeout=60, capture_output=True)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        out.unlink(missing_ok=True)
        raise ValueError("无法识别这个音频文件")
    finally:
        src.unlink(missing_ok=True)
    return audio_id


def recording_path(uid, audio_id):
    path = DATA / "user" / uid / f"{audio_id}.wav"
    if not SAFE_ID.fullmatch(audio_id) or not path.is_file():
        raise FileNotFoundError("找不到这段录音")
    return path


def score_recording(uid, audio_id, piece_id, line_range=None):
    return score(piece_dir(piece_id), recording_path(uid, audio_id), lines=line_range)


def update_progress(uid, piece_id, result):
    keep = {k: result[k] for k in ("pitch_score", "rhythm_score", "chars")}
    with closing(db()) as con, con:
        con.execute("INSERT INTO results(uid, payload) VALUES(?,?)",
                    (uid, json.dumps({"piece_id": piece_id, **keep}, ensure_ascii=False)))


def generate_exercise(uid):
    """按每个字最近一次的结果找薄弱句：念白 → 单句 → 两句 → 整段。"""
    with closing(db()) as con:
        rows = con.execute("SELECT payload FROM results WHERE uid=? ORDER BY id", (uid,)).fetchall()
    latest = {}
    for (payload,) in rows:
        r, pos = json.loads(payload), {}
        for c in r["chars"]:
            pos[c["line_no"]] = pos.get(c["line_no"], 0) + 1
            latest[(r["piece_id"], c["line_no"], pos[c["line_no"]])] = c
    pieces = {p["piece_id"]: p["line_nos"] for p in list_pieces()}
    if not pieces:
        raise FileNotFoundError("还没有任何选段")
    weak = {}
    for (pid, line, _), c in latest.items():
        bad = c["missing"] or abs(c["cents"]) > CENTS_TH or abs(c["beats"]) > BEAT_TH
        if bad and line in pieces.get(pid, []):
            weak.setdefault((pid, line), []).append(c["text"])
    if weak:
        (pid, line), focus = max(weak.items(), key=lambda kv: len(kv[1]))
    else:
        pid, focus = ("demo" if "demo" in pieces else next(iter(pieces))), []
        line = pieces[pid][0]
    nums = pieces[pid]
    i = nums.index(line)
    pair = nums[i - i % 2:i - i % 2 + 2]  # 上下句成对
    steps = [("念白", line, line), ("单句", line, line), ("两句", pair[0], pair[-1]), ("整段", nums[0], nums[-1])]
    return {"piece_id": pid, "focus": focus,
            "steps": [{"level": n, "line_from": a, "line_to": b, "scored": n != "念白"} for n, a, b in steps]}


def delete_my_data(uid):
    shutil.rmtree(DATA / "user" / uid, ignore_errors=True)
    with closing(db()) as con, con:
        con.execute("DELETE FROM results WHERE uid=?", (uid,))
