import io
import secrets

from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from .db import DATA, PHOTOS

register_heif_opener()
Image.MAX_IMAGE_PIXELS = 80_000_000
MAX_BYTES = 30 * 1024 * 1024


class BadPhoto(ValueError):
    pass


def save(raw: bytes) -> str:
    """Stores a reduced copy and a thumbnail. Re-encoding drops EXIF data such as the GPS position."""
    if len(raw) > MAX_BYTES:
        raise BadPhoto("Das Foto ist grösser als 30 MB.")
    try:
        img = Image.open(io.BytesIO(raw))
        img = ImageOps.exif_transpose(img).convert("RGB")
    except Exception as e:
        raise BadPhoto("Diese Datei ist kein lesbares Foto.") from e
    name = secrets.token_hex(10) + ".jpg"
    folder = DATA / PHOTOS
    big = img.copy()
    big.thumbnail((1600, 1600))
    big.save(folder / name, "JPEG", quality=84, optimize=True)
    small = ImageOps.fit(img, (480, 480))
    small.save(folder / f"t_{name}", "JPEG", quality=80, optimize=True)
    return name


def remove(name: str):
    for f in (name, f"t_{name}"):
        (DATA / PHOTOS / f).unlink(missing_ok=True)


def path(name: str):
    return DATA / PHOTOS / name
