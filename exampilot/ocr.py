"""Local OCR: Pillow loads, OpenCV cleans up, Tesseract reads. Images never leave the PC."""
import os
import shutil
import sys
from pathlib import Path

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError

SUPPORTED = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
MAX_PIXELS = 40_000_000


class OCRError(Exception):
    """An OCR problem with a message that is safe to show the user."""


def find_tesseract(configured: str = "") -> str | None:
    """Configured path, then a bundled copy, then PATH, then standard install folders."""
    if configured:
        return configured if Path(configured).is_file() else None
    exe = "tesseract.exe" if sys.platform == "win32" else "tesseract"
    candidates = []
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle:
        candidates.append(Path(bundle) / "tesseract" / exe)
    on_path = shutil.which("tesseract")
    if on_path:
        candidates.append(Path(on_path))
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        root = os.environ.get(var)
        if root:
            candidates.append(Path(root) / "Tesseract-OCR" / exe)
            candidates.append(Path(root) / "Programs" / "Tesseract-OCR" / exe)
    return next((str(c) for c in candidates if c.is_file()), None)


def load_image(path: str | Path) -> Image.Image:
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED:
        raise OCRError(f"Unsupported file type: {path.suffix or '(none)'}")
    try:
        with Image.open(path) as image:
            if image.width * image.height > MAX_PIXELS:
                raise OCRError("Image is too large (over 40 megapixels).")
            image.load()
            return ImageOps.exif_transpose(image)
    except (OSError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise OCRError(f"Could not open image: {exc}") from exc


def preprocess(image: Image.Image) -> np.ndarray:
    """Grayscale, enlarge small captures, and normalise to dark text on light."""
    if image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info:
        rgba = image.convert("RGBA")
        image = Image.alpha_composite(Image.new("RGBA", rgba.size, "white"), rgba)
    gray = np.array(image.convert("L"))
    longest = max(gray.shape)
    if longest < 2000:
        scale = min(3.0, 2000 / longest)
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    if np.median(gray) < 128:  # dark-mode screenshot
        gray = cv2.bitwise_not(gray)
    return cv2.copyMakeBorder(gray, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def extract_text(image: Image.Image, tesseract_path: str = "", language: str = "eng") -> str:
    executable = find_tesseract(tesseract_path)
    if not executable:
        raise OCRError(
            "Tesseract OCR was not found. Install it, or set its path in Settings."
        )
    pytesseract.pytesseract.tesseract_cmd = executable
    try:
        text = pytesseract.image_to_string(
            preprocess(image), lang=language, config="--psm 6", timeout=60
        )
    except (pytesseract.TesseractError, RuntimeError, OSError) as exc:
        raise OCRError(f"OCR failed: {exc}") from exc
    lines = [line.rstrip() for line in text.splitlines()]
    cleaned = "\n".join(lines).strip()
    if not cleaned:
        raise OCRError("No text was found in this image.")
    return cleaned
