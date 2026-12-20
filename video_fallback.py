"""Validate and normalize still-image frames used by the slideshow fallback."""
import io


def normalize_video_frame(raw_bytes):
    if not isinstance(raw_bytes, (bytes, bytearray)) or len(raw_bytes) < 1024:
        return b""
    try:
        from PIL import Image, ImageOps
        with Image.open(io.BytesIO(raw_bytes)) as probe:
            if probe.format not in {"JPEG", "PNG", "WEBP"}:
                return b""
            width, height = probe.size
            if width < 64 or height < 64 or width * height > 40_000_000:
                return b""
            probe.verify()
        with Image.open(io.BytesIO(raw_bytes)) as image:
            frame = ImageOps.fit(image.convert("RGB"), (1024, 1024), method=Image.Resampling.LANCZOS)
            output = io.BytesIO()
            frame.save(output, format="JPEG", quality=88, optimize=True)
            result = output.getvalue()
            return result if len(result) >= 1024 else b""
    except Exception:
        return b""
