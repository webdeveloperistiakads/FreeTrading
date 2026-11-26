"""Check an uploaded picture and make the three web sizes.

Phase: 3

The type is decided by looking at the file's content (not its name or the type the browser claimed).
Re-encoding from the pixels drops every piece of metadata (camera, GPS, comments).
"""

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

from app.modules.catalog.exceptions import InvalidImage

ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}
SIZES = (320, 800, 1600)
MAX_PIXELS = 40_000_000  # refuses "decompression bombs"

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


@dataclass
class ProcessedImage:
    width: int
    height: int
    files: dict[int, bytes]  # target width -> webp bytes


def process_image(data: bytes) -> ProcessedImage:
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.format not in ALLOWED_FORMATS:
                raise InvalidImage
            probe.load()
            image = ImageOps.exif_transpose(probe)  # respect the phone's rotation, then forget it
            image = image.convert("RGBA" if image.mode in ("RGBA", "LA", "P") else "RGB")
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError) as exc:
        raise InvalidImage from exc

    width, height = image.size
    files: dict[int, bytes] = {}
    for target in SIZES:
        w = min(target, width)  # never blow a small picture up
        h = max(1, round(height * w / width))
        resized = image.resize((w, h), Image.Resampling.LANCZOS) if w != width else image.copy()
        out = io.BytesIO()
        resized.save(out, format="WEBP", quality=82, method=4)  # no exif= argument: no metadata
        files[target] = out.getvalue()
    return ProcessedImage(width=width, height=height, files=files)
