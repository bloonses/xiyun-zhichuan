import sys
from pathlib import Path
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.audio.score import score
from scripts.make_demo import annotation, build, synth

CHARS = [c for l in annotation()["lines"] for c in l["chars"]]


@pytest.fixture(scope="module")
def piece(tmp_path_factory):
    out = tmp_path_factory.mktemp("piece")
    build(out)
    return out


def run(piece, tmp_path, chars=CHARS, lines=None, **kw):
    synth(chars, tmp_path / "u.wav", **kw)
    r = score(piece, tmp_path / "u.wav", lines=lines)
    return r, {(i["text"], i["type"]) for i in r["issues"]}


def test_exactly_three_errors(piece, tmp_path):
    r, found = run(piece, tmp_path, detune={3: -40, 7: -40}, early={5: 0.25})
    assert found == {("字3", "偏低"), ("字7", "偏低"), ("字5", "抢拍")}
    values = {i["text"]: i["value"] for i in r["issues"]}
    assert abs(values["字3"] - 40) <= 6 and abs(values["字7"] - 40) <= 6
    assert abs(values["字5"] - 0.25) <= 0.05


def test_transposed_and_late_start_is_clean(piece, tmp_path):
    r, found = run(piece, tmp_path, transpose=3, lead=0.7)
    assert found == set() and r["pitch_score"] == r["rhythm_score"] == 100


def test_skipped_char(piece, tmp_path):
    _, found = run(piece, tmp_path, skip={7})
    assert found == {("字7", "未检出")}


def test_second_line_only(piece, tmp_path):
    _, found = run(piece, tmp_path, chars=CHARS[5:], lines=(2, 2))
    assert found == set()
