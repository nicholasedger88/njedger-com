"""Validate and compress photographs uploaded through the CMS."""

import hashlib
import json
import math
import os
import tempfile
import warnings
from dataclasses import dataclass
from datetime import datetime
from numbers import Number
from pathlib import Path

from PIL import ExifTags, Image, ImageOps, UnidentifiedImageError

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}
EXIF_IFD = 0x8769
GPS_IFD = 0x8825


@dataclass(frozen=True)
class PhotoMetadata:
    width: int
    height: int
    captured_at: str | None
    camera_make: str | None
    camera_model: str | None
    lens: str | None
    exposure_seconds: float | None
    aperture: float | None
    iso: int | None
    focal_length_mm: float | None
    orientation: int | None
    metadata_json: str


@dataclass(frozen=True)
class ProcessedUpload:
    display_path: Path
    thumbnail_path: Path
    source_checksum: str
    display_checksum: str
    width: int
    height: int
    original_width: int
    original_height: int
    metadata: object
    created_display: bool
    created_thumbnail: bool


def json_value(value):
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, bytes):
        return {"encoding": "hex", "value": value.hex()}
    if isinstance(value, Number):
        numeric = float(value)
        return numeric if math.isfinite(numeric) else str(value)
    if isinstance(value, dict):
        return {str(key): json_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_value(item) for item in value]
    return str(value)


def optional_float(value):
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def optional_int(value):
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def extract_metadata(path):
    """Read display metadata before upload derivatives discard EXIF."""
    try:
        with Image.open(path) as image:
            exif = image.getexif()
            details = exif.get_ifd(EXIF_IFD) if exif and EXIF_IFD in exif else {}
            gps = exif.get_ifd(GPS_IFD) if exif and GPS_IFD in exif else {}
            orientation = optional_int(exif.get(274)) if exif else None
            width, height = image.size
            if orientation in {5, 6, 7, 8}:
                width, height = height, width
            captured = details.get(36867) or details.get(36868) or exif.get(306)
            try:
                captured_at = datetime.strptime(
                    str(captured), "%Y:%m:%d %H:%M:%S"
                ).isoformat() if captured else None
            except ValueError:
                captured_at = None
            named = lambda values, names: {
                names.get(tag, str(tag)): json_value(value)
                for tag, value in values.items()
            }
            metadata = {
                "exif": named(exif, ExifTags.TAGS) if exif else {},
                "exif_ifd": named(details, ExifTags.TAGS),
                "gps_ifd": named(gps, ExifTags.GPSTAGS),
                "format": image.format,
                "mode": image.mode,
            }
            return PhotoMetadata(
                width=width,
                height=height,
                captured_at=captured_at,
                camera_make=str(exif.get(271)).strip() if exif and exif.get(271) else None,
                camera_model=str(exif.get(272)).strip() if exif and exif.get(272) else None,
                lens=str(details.get(42036) or exif.get(42036)).strip()
                if details.get(42036) or exif.get(42036) else None,
                exposure_seconds=optional_float(details.get(33434)),
                aperture=optional_float(details.get(33437)),
                iso=optional_int(details.get(34855)),
                focal_length_mm=optional_float(details.get(37386)),
                orientation=orientation,
                metadata_json=json.dumps(metadata, allow_nan=False, ensure_ascii=False, sort_keys=True),
            )
    except (OSError, SyntaxError, ValueError) as error:
        raise ValueError(f"Could not read photograph {path}: {error}") from error


def file_checksum(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def has_transparency(image):
    return image.mode in {"RGBA", "LA"} or "transparency" in image.info


def save_derivative(image, path, transparent, jpeg_quality):
    if transparent:
        converted = image.convert("RGBA")
        converted.save(path, format="PNG", optimize=True, compress_level=9)
    else:
        converted = image.convert("RGB")
        converted.save(
            path,
            format="JPEG",
            quality=jpeg_quality,
            optimize=True,
            progressive=True,
        )


def process_upload(file_storage, upload_folder, display_max, thumbnail_max, jpeg_quality):
    """Create stripped display and thumbnail files, retaining no original."""
    upload_folder = Path(upload_folder)
    upload_folder.mkdir(parents=True, exist_ok=True)
    temporary_paths = []
    created_paths = []

    try:
        with tempfile.NamedTemporaryFile(
            dir=upload_folder, prefix=".upload-", delete=False
        ) as original:
            temporary_paths.append(Path(original.name))
            source_digest = hashlib.sha256()
            for block in iter(lambda: file_storage.stream.read(1024 * 1024), b""):
                source_digest.update(block)
                original.write(block)
        if temporary_paths[0].stat().st_size == 0:
            raise ValueError("The uploaded file is empty.")

        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            metadata = extract_metadata(temporary_paths[0])
            with Image.open(temporary_paths[0]) as source:
                if source.format not in SUPPORTED_FORMATS:
                    raise ValueError("Upload a JPEG, PNG, or WebP image.")
                source.load()
                image = ImageOps.exif_transpose(source)
                transparent = has_transparency(image)
                display = image.copy()
                display.thumbnail((display_max, display_max), Image.Resampling.LANCZOS)
                thumbnail = display.copy()
                thumbnail.thumbnail(
                    (thumbnail_max, thumbnail_max), Image.Resampling.LANCZOS
                )

        suffix = ".png" if transparent else ".jpg"
        for derivative, label in ((display, "display"), (thumbnail, "thumbnail")):
            with tempfile.NamedTemporaryFile(
                dir=upload_folder,
                prefix=f".{label}-",
                suffix=suffix,
                delete=False,
            ) as temporary:
                temporary_path = Path(temporary.name)
            temporary_paths.append(temporary_path)
            save_derivative(derivative, temporary_path, transparent, jpeg_quality)

        display_digest = file_checksum(temporary_paths[1])
        display_path = upload_folder / f"{display_digest}{suffix}"
        thumbnail_path = upload_folder / f"{display_digest}-thumb{suffix}"
        def publish(source, destination):
            try:
                os.link(source, destination)
            except FileExistsError:
                return False
            created_paths.append(destination)
            return True

        created_display = publish(temporary_paths[1], display_path)
        created_thumbnail = publish(temporary_paths[2], thumbnail_path)

        return ProcessedUpload(
            display_path=display_path,
            thumbnail_path=thumbnail_path,
            source_checksum=source_digest.hexdigest(),
            display_checksum=display_digest,
            width=display.width,
            height=display.height,
            original_width=metadata.width,
            original_height=metadata.height,
            metadata=metadata,
            created_display=created_display,
            created_thumbnail=created_thumbnail,
        )
    except (Image.DecompressionBombWarning, Image.DecompressionBombError) as error:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise ValueError("The image dimensions are too large to process safely.") from error
    except (UnidentifiedImageError, OSError) as error:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise ValueError("The upload is not a readable image.") from error
    except Exception:
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise
    finally:
        for path in temporary_paths:
            path.unlink(missing_ok=True)


def remove_created_files(processed):
    if processed.created_display:
        processed.display_path.unlink(missing_ok=True)
    if processed.created_thumbnail:
        processed.thumbnail_path.unlink(missing_ok=True)
