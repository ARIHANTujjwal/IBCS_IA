from datetime import datetime
from io import BytesIO
from pathlib import Path
import subprocess
import tempfile

from PIL import Image, ImageOps


def take_photo():
    with tempfile.TemporaryDirectory() as folder:
        file = Path(folder) / "photo.jpg"
        command = ["fswebcam", "-q", "-r", "1920x1080", "--no-banner", str(file)]
        try:
            subprocess.run(command, check=True, timeout=12, capture_output=True)
            return datetime.now().strftime("scan-%Y%m%d-%H%M%S.jpg"), file.read_bytes()
        except (OSError, subprocess.SubprocessError):
            raise ValueError("Camera unavailable. Check the Pi camera or import a picture.")


def read_page(name, data):
    name = Path(name.replace("\\", "/")).name
    if not name.isprintable() or len(name) > 150:
        raise ValueError("Use a shorter, printable file name.")
    formats = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG"}
    expected = formats.get(Path(name).suffix.lower())
    if not expected:
        raise ValueError("Choose JPEG or PNG images only.")
    if len(data) > 8 * 1024 * 1024:
        raise ValueError("Each photo must be 8 MB or smaller.")
    try:
        with Image.open(BytesIO(data)) as source:
            if source.format != expected or source.width * source.height > 24000000:
                raise ValueError("Check the file type and keep images under 24 megapixels.")
            source.load()
            page = ImageOps.exif_transpose(source).convert("L")
    except (OSError, Image.DecompressionBombError, SyntaxError):
        raise ValueError("Cannot read " + name + ". Choose a different image.")

    page.thumbnail((3200, 3200))
    buffer = BytesIO()
    page.save(buffer, format="PNG")
    command = ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"]
    try:
        result = subprocess.run(command, input=buffer.getvalue(), capture_output=True,
                                check=True, timeout=25)
        raw = result.stdout.decode("utf-8").strip()
        state = "ready" if raw else "empty"
    except (OSError, subprocess.SubprocessError):
        raw = ""
        state = "error"
    return {"id": None, "name": name, "content": data, "raw": raw,
            "corrected": raw, "state": state}
