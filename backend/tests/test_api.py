import subprocess, sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from app import services
from app.main import app
from scripts import import_piece
from scripts.make_demo import annotation, build, synth

ME, OTHER = {"X-Device-Id": "a" * 32}, {"X-Device-Id": "b" * 32}
CHARS = [c for l in annotation()["lines"] for c in l["chars"]]


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(services, "DATA", tmp_path)
    build(tmp_path / "pieces" / "demo")
    return TestClient(app)


def sing(client, tmp_path, ext="wav", **kw):
    synth(CHARS, tmp_path / "u.wav", **kw)
    if ext != "wav":
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(tmp_path / "u.wav"), str(tmp_path / f"u.{ext}")], check=True)
    files = {"file": (f"u.{ext}", (tmp_path / f"u.{ext}").read_bytes())}
    return client.post("/api/recordings", headers=ME, files=files).json()["audio_id"]


def judge(client, audio_id, headers=ME):
    return client.post("/api/score", headers=headers, json={"audio_id": audio_id, "piece_id": "demo"})


@pytest.mark.parametrize("ext", ["webm", "m4a"])
def test_browser_formats(client, tmp_path, ext):
    assert judge(client, sing(client, tmp_path, ext)).json()["issues"] == []


def test_weak_line_drives_exercise(client, tmp_path):
    r = judge(client, sing(client, tmp_path, detune={7: -40})).json()
    assert [(i["text"], i["type"]) for i in r["issues"]] == [("字7", "偏低")]
    ex = client.get("/api/exercises", headers=ME).json()
    assert ex["focus"] == ["字7"] and ex["steps"][1]["line_from"] == 2
    assert client.get("/api/pieces/demo/lines/2").json()["part"] == "下句"
    assert client.get("/api/pieces/demo/lines/2/audio").content[:4] == b"RIFF"


def test_privacy_and_delete(client, tmp_path):
    audio_id = sing(client, tmp_path)
    url = f"/api/recordings/{audio_id}/audio"
    judge(client, audio_id)
    assert client.get(url).status_code == 401
    assert client.get(url, headers=OTHER).status_code == 404
    assert judge(client, audio_id, OTHER).status_code == 404
    client.delete("/api/my-data", headers=ME)
    assert client.get(url, headers=ME).status_code == 404
    assert not list((tmp_path / "user").rglob("*.wav"))
    with services.db() as con:
        assert con.execute("SELECT COUNT(*) FROM results").fetchone()[0] == 0


def test_bad_upload(client):
    r = client.post("/api/recordings", headers=ME, files={"file": ("x.wav", b"not audio")})
    assert r.status_code == 422


def test_import_script(client, tmp_path, monkeypatch):
    monkeypatch.setattr(import_piece, "DATA", tmp_path / "pieces")
    demo = tmp_path / "pieces" / "demo"
    import_piece.main("real1", str(demo / "reference.wav"), str(demo / "annotation.json"))
    assert "real1" in [p["piece_id"] for p in client.get("/api/pieces").json()]
    with pytest.raises(SystemExit):
        import_piece.main("../x", str(demo / "reference.wav"), str(demo / "annotation.json"))
