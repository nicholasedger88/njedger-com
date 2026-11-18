"""Validate and compress photographs uploaded through the CMS."""

import hashlib
import os
import tempfile
import warnings
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .importers.portfolio import extract_metadata

SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}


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


def file_checksum(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def has_transparency(image):
    return image.mode in {"RGBA", "LA"} or (
        image.mode == "P" and "transparency" in image.info
    )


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
        created_display = not display_path.exists()
        created_thumbnail = not thumbnail_path.exists()
        if created_display:
            os.replace(temporary_paths[1], display_path)
            created_paths.append(display_path)
        if created_thumbnail:
            os.replace(temporary_paths[2], thumbnail_path)
            created_paths.append(thumbnail_path)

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
