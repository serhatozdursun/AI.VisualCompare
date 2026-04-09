import base64
import io
import mimetypes
import os

from PIL import Image

IMAGE_MIME_TYPES = {
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "png": "image/png",
    "gif": "image/gif",
    "webp": "image/webp",
}


def guess_mime_type(
    filename: str | None = None,
    content_type: str | None = None,
    image_bytes: bytes | None = None,
) -> str:
    if content_type and content_type.startswith("image/"):
        return content_type

    if filename:
        _, ext = os.path.splitext(filename.lower())
        if ext.startswith("."):
            ext = ext[1:]
        if ext in IMAGE_MIME_TYPES:
            return IMAGE_MIME_TYPES[ext]

    if image_bytes:
        try:
            with Image.open(io.BytesIO(image_bytes)) as img:
                fmt = img.format.lower() if img.format else None
                if fmt in IMAGE_MIME_TYPES:
                    return IMAGE_MIME_TYPES[fmt]
        except Exception:
            pass

    # Fallback to filename-based MIME type if available
    if filename:
        guessed_type, _ = mimetypes.guess_type(filename)
        if guessed_type:
            return guessed_type

    return "application/octet-stream"


def build_image_data_uri(
    image_bytes: bytes, filename: str | None = None, content_type: str | None = None
) -> str:
    mime = guess_mime_type(filename, content_type, image_bytes)
    payload = base64.b64encode(image_bytes).decode("utf-8")
    return f"data:{mime};base64,{payload}"
