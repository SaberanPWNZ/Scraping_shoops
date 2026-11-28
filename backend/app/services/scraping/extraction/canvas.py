import io
import json
import re

_PIXELS_RE = re.compile(r"const data = (\[\[.*?\]\])\s*;", re.DOTALL)
_UPSCALE = 3


def canvas_pixels(html: str) -> list | None:
    blocks = _PIXELS_RE.findall(html)
    if not blocks:
        return None
    pixels = json.loads(blocks[0])
    if not pixels or not pixels[0]:
        return None
    return pixels


def read_canvas_price(pixels: list) -> float | None:
    # Imported lazily: OCR pulls in onnxruntime, which only these shops need.
    import ddddocr
    import PIL.Image

    height, width = len(pixels), len(pixels[0])
    image = PIL.Image.new("RGB", (width, height))
    canvas = image.load()
    for y in range(height):
        for x in range(width):
            canvas[x, y] = tuple(pixels[y][x])
    image = image.resize((width * _UPSCALE, height * _UPSCALE), PIL.Image.LANCZOS)
    png = io.BytesIO()
    image.save(png, format="PNG")

    text = ddddocr.DdddOcr(show_ad=False).classification(png.getvalue())
    digits = re.sub(r"\D", "", text or "")
    if len(digits) >= 2:
        digits = digits[:-1]
    return float(digits) if digits else None
