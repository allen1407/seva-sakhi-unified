"""HTTP surface for Kagad Vachak. Photos and text are read in memory and never stored or logged."""
from fastapi import APIRouter, File, Form, UploadFile

from . import reqlog, vachak
from .grievance.errors import fail

router = APIRouter(prefix="/api/vachak")

MAX_IMAGE = 4_000_000   # the host rejects bigger requests; the page shrinks photos first
MAX_TEXT = 3000
_MAGIC = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG", "image/png"), (b"GIF8", "image/gif"))


def _mime(data: bytes) -> str | None:
    for magic, mime in _MAGIC:
        if data.startswith(magic):
            return mime
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


@router.post("/explain")
async def explain(text: str = Form(""), image: UploadFile | None = File(None)):
    text = " ".join(text.split())
    data = None
    if image is not None:
        data = await image.read(MAX_IMAGE + 1)
        if len(data) > MAX_IMAGE:
            raise fail("image_too_large", 413)
        mime = _mime(data)
        if mime is None:
            raise fail("not_image")
    elif not text:
        raise fail("empty")
    elif len(text) > MAX_TEXT:
        raise fail("text_too_long")
    try:
        out = vachak.explain(text="" if data else text, image=data, mime=mime if data else "image/jpeg")
    except vachak.VachakError as exc:
        reqlog.log_event("/api/vachak/explain", failed=True, image=bool(data))
        raise fail("unreadable" if str(exc) == "unreadable" else "read_failed", 422 if str(exc) == "unreadable" else 502)
    finally:
        del data
    reqlog.log_event("/api/vachak/explain", kind=out["kind"], mode=out["mode"], scam=out["scam"], image=image is not None)  # no text
    return out
