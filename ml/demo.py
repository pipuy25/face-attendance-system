"""Local demonstration only. One process, no database, no persistent enrollment."""

import base64
import binascii
from contextlib import asynccontextmanager
from io import BytesIO
from threading import Lock
from time import perf_counter

import numpy as np
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .evaluate import benchmark
from .face import ROOT, Engine, FaceError, match
from .samples import demo_photos


@asynccontextmanager
async def lifespan(app):
    app.state.engine = Engine()
    app.state.lock = Lock()
    yield


app = FastAPI(title="Face Lab", lifespan=lifespan, docs_url=None, redoc_url=None)
app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
)


@app.middleware("http")
async def local_only(request: Request, call_next):
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and origin != str(request.base_url).rstrip("/"):
            return JSONResponse({"detail": "origin"}, 403)
        size = request.headers.get("content-length", "")
        if (
            not size.isdigit()
            or int(size) > 9_000_000
            or "transfer-encoding" in request.headers
        ):
            return JSONResponse({"detail": "size"}, 413)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/face-lab.css")
def stylesheet():
    return FileResponse(ROOT / "face-lab.css", media_type="text/css")


@app.get("/face-lab.js")
def client_script():
    return FileResponse(ROOT / "face-lab.js", media_type="text/javascript")


@app.get("/portrait/{row}/{column}")
def portrait(row: int, column: int):
    if not (0 <= row < 4 and 0 <= column < 4):
        raise HTTPException(404, "no_photo")
    with app.state.lock:
        data = demo_photos()[row][column]
    return Response(
        data,
        media_type="image/jpeg",
        headers={"Cross-Origin-Resource-Policy": "same-origin"},
    )


@app.get("/sample")
def sample():
    with app.state.lock:
        return benchmark(app.state.engine, 1)


def decode(s):
    try:
        data = base64.b64decode(s, validate=True)
        with Image.open(BytesIO(data), formats=("JPEG", "PNG", "WEBP")) as im:
            if im.width * im.height > 12_000_000:
                raise FaceError("size")
            return np.ascontiguousarray(
                np.asarray(ImageOps.exif_transpose(im).convert("RGB"))[:, :, ::-1]
            )
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        binascii.Error,
    ) as exc:
        raise FaceError("bad_image") from exc


class Session(BaseModel):
    consent: bool
    images: list[str] = Field(min_length=4, max_length=6)


@app.post("/verify")
def verify(session: Session):
    if not session.consent:
        raise HTTPException(403, "consent")
    try:
        with app.state.lock:
            imgs = [decode(x) for x in session.images]
            e = app.state.engine
            if any(np.array_equal(i, imgs[-1]) for i in imgs[:-1]):
                raise FaceError("same_probe")
            gallery = {"NV01": e.enroll(imgs[:-1])}
            start = perf_counter()
            result = match(e.extract(imgs[-1]), gallery)
            return {"score": result.score, "ms": (perf_counter() - start) * 1000}
    except FaceError as exc:
        raise HTTPException(422, str(exc)) from exc


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False)
