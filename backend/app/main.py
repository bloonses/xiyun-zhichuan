from fastapi import Depends, FastAPI, Header, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel
from app import services as s

app = FastAPI(title="戏韵智传")

for exc, code in ((PermissionError, 401), (FileNotFoundError, 404), (ValueError, 422)):
    app.add_exception_handler(exc, lambda _, e, code=code: JSONResponse({"detail": str(e)}, code))


def uid(x_device_id: str = Header("")):
    return s.user_id(x_device_id)


class ScoreIn(BaseModel):
    audio_id: str
    piece_id: str
    line_from: int | None = None
    line_to: int | None = None


@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/pieces")
def pieces():
    return s.list_pieces()


@app.get("/api/pieces/{piece_id}/lines/{line_no}")
def reference(piece_id: str, line_no: int):
    return s.get_reference(piece_id, line_no)


@app.get("/api/pieces/{piece_id}/lines/{line_no}/audio")
def reference_audio(piece_id: str, line_no: int):
    return Response(s.line_audio(piece_id, line_no), media_type="audio/wav")


@app.post("/api/recordings")
def upload(file: UploadFile, user: str = Depends(uid)):
    return {"audio_id": s.save_recording(user, file.file.read(s.MAX_BYTES + 1))}


@app.get("/api/recordings/{audio_id}/audio")
def my_audio(audio_id: str, user: str = Depends(uid)):
    return FileResponse(s.recording_path(user, audio_id), media_type="audio/wav")


@app.post("/api/score")
def score(body: ScoreIn, user: str = Depends(uid)):
    lines = None if body.line_from is None else (body.line_from, body.line_to or body.line_from)
    result = s.score_recording(user, body.audio_id, body.piece_id, lines)
    s.update_progress(user, body.piece_id, result)
    return result


@app.get("/api/exercises")
def exercises(user: str = Depends(uid)):
    return s.generate_exercise(user)


@app.delete("/api/my-data")
def delete_my_data(user: str = Depends(uid)):
    s.delete_my_data(user)
    return {"deleted": True}


from pydantic import Field
from app import agent


class ChatIn(BaseModel):
    question: str = Field(min_length=1, max_length=500)


@app.post("/api/chat")
def chat(body: ChatIn, user: str = Depends(uid)):
    return agent.chat(user, body.question)


@app.post("/api/coach")
def coach(body: ScoreIn, user: str = Depends(uid)):
    lines = None if body.line_from is None else (body.line_from, body.line_to or body.line_from)
    return agent.coach(user, body.audio_id, body.piece_id, lines)
