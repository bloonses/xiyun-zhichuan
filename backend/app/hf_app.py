"""单容器部署入口（Hugging Face Spaces）：API + 前端静态文件。"""
import os
from pathlib import Path
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from app.main import app

WEB = Path(os.getenv("WEB_ROOT", "/srv/web"))
if (WEB / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def spa(path: str):
    f = WEB / path
    if path and not path.startswith("api/") and f.is_file():
        return FileResponse(f)
    return FileResponse(WEB / "index.html")
