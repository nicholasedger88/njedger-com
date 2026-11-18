"""Import legacy portfolio photographs, EXIF metadata, and albums."""

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import datetime
from numbers import Number
from pathlib import Path

from PIL import ExifTags, Image

from njedger import db

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif"}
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
    has_exif: bool


@dataclass(frozen=True)
class PortfolioReport:
    file_count: int
    unique_photo_count: int
    duplicate_file_count: int
    album_count: int
    membership_count: int
    exif_count: int
    dated_photo_count: int
    inserted_photos: int
    updated_photos: int
    skipped_photos: int
    inserted_albums: int
    updated_albums: int
    skipped_albums: int


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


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


def named_ifd(values, names):
    return {
        names.get(tag, str(tag)): json_value(value)
        for tag, value in values.items()
    }


def optional_float(value):
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def optional_int(value):
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def capture_date(value):
    if not value:
        return None
    try:
        return datetime.strptime(str(value), "%Y:%m:%d %H:%M:%S").isoformat()
    except ValueError:
        return None


def read_ifd(exif, ifd_id):
    try:
        return exif.get_ifd(ifd_id) if ifd_id in exif else {}
    except (KeyError, TypeError, ValueError, SyntaxError):
        return {}


def extract_metadata(path):
    try:
        with Image.open(path) as image:
            width, height = image.size
            exif = image.getexif()
            orientation = optional_int(exif.get(274)) if exif else None
            if orientation in {5, 6, 7, 8}:
                width, height = height, width

            details = read_ifd(exif, EXIF_IFD) if exif else {}
            gps = read_ifd(exif, GPS_IFD) if exif else {}
            captured_at = capture_date(
                details.get(36867) or details.get(36868) or exif.get(306)
            )
            metadata = {
                "exif": named_ifd(exif, ExifTags.TAGS) if exif else {},
                "exif_ifd": named_ifd(details, ExifTags.TAGS),
                "gps_ifd": named_ifd(gps, ExifTags.GPSTAGS),
                "format": image.format,
                "mode": image.mode,
            }
            return PhotoMetadata(
                width=width,
                height=height,
                captured_at=captured_at,
                camera_make=str(exif.get(271)).strip() if exif.get(271) else None,
                camera_model=str(exif.get(272)).strip() if exif.get(272) else None,
                lens=(
                    str(details.get(42036) or exif.get(42036)).strip()
                    if details.get(42036) or exif.get(42036)
                    else None
                ),
                exposure_seconds=optional_float(details.get(33434)),
                aperture=optional_float(details.get(33437)),
                iso=optional_int(details.get(34855)),
                focal_length_mm=optional_float(details.get(37386)),
                orientation=orientation,
                metadata_json=json.dumps(
                    metadata, allow_nan=False, ensure_ascii=False, sort_keys=True
                ),
                has_exif=bool(exif),
            )
    except (OSError, SyntaxError, ValueError) as error:
        raise ValueError(f"Could not read photograph {path}: {error}") from error


def discover_albums(project_root):
    portfolio_root = Path(project_root) / "portfolio"
    metadata = json.loads((portfolio_root / "albums.json").read_text(encoding="utf-8"))
    configured = {album["slug"]: album for album in metadata}
    albums = []
    for folder in sorted((portfolio_root / "photos").iterdir()):
        if not folder.is_dir() or folder.name.startswith("."):
            continue
        images = sorted(
            (
                path
                for path in (folder / "images").glob("*")
                if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
            ),
            key=lambda path: path.name,
        )
        settings = configured.get(folder.name, {})
        title = settings.get("title", folder.name.replace("_", " ").replace("-", " "))
        albums.append(
            {
                "slug": folder.name,
                "title": title,
                "label": settings.get("label", title),
                "configured_year": settings.get("year"),
                "images": images,
            }
        )
    return albums


def relative_path(path, project_root):
    return Path(path).relative_to(project_root).as_posix()


def import_portfolio(connection, project_root=db.PROJECT_ROOT, overwrite=False):
    albums = discover_albums(project_root)
    all_paths = [path for album in albums for path in album["images"]]
    checksums = {path: checksum(path) for path in all_paths}
    grouped = {}
    for path in all_paths:
        grouped.setdefault(checksums[path], []).append(path)

    path_to_photo_id = {}
    photo_metadata = {}
    inserted_photos = 0
    updated_photos = 0
    skipped_photos = 0
    exif_count = 0
    dated_photo_count = 0

    for digest, paths in sorted(grouped.items()):
        paths = sorted(paths, key=lambda path: relative_path(path, project_root))
        primary = paths[0]
        primary_path = relative_path(primary, project_root)
        metadata = extract_metadata(primary)
        existing = connection.execute(
            "SELECT * FROM photos WHERE checksum = ?", (digest,)
        ).fetchone()
        values = (
            primary_path,
            primary.name,
            digest,
            metadata.width,
            metadata.height,
            metadata.captured_at,
            metadata.camera_make,
            metadata.camera_model,
            metadata.lens,
            metadata.exposure_seconds,
            metadata.aperture,
            metadata.iso,
            metadata.focal_length_mm,
            metadata.orientation,
            metadata.metadata_json,
            "legacy-portfolio",
            digest,
        )
        if existing is None:
            cursor = connection.execute(
                """
                INSERT INTO photos (
                    file_path, original_filename, checksum, width, height,
                    captured_at, camera_make, camera_model, lens,
                    exposure_seconds, aperture, iso, focal_length_mm, orientation,
                    metadata_json, source_system, source_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                values,
            )
            photo_id = cursor.lastrowid
            inserted_photos += 1
        elif overwrite:
            photo_id = existing["id"]
            connection.execute(
                """
                UPDATE photos SET
                    file_path = ?, original_filename = ?, checksum = ?, width = ?,
                    height = ?, captured_at = ?, camera_make = ?, camera_model = ?,
                    lens = ?, exposure_seconds = ?, aperture = ?, iso = ?,
                    focal_length_mm = ?, orientation = ?, metadata_json = ?,
                    source_system = ?, source_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (*values, photo_id),
            )
            connection.execute("DELETE FROM photo_files WHERE photo_id = ?", (photo_id,))
            updated_photos += 1
        else:
            photo_id = existing["id"]
            skipped_photos += 1

        if metadata.has_exif:
            exif_count += len(paths)
        if metadata.captured_at:
            dated_photo_count += len(paths)
        photo_metadata[photo_id] = metadata

        for path in paths:
            stored_path = relative_path(path, project_root)
            mapped = connection.execute(
                "SELECT photo_id FROM photo_files WHERE file_path = ?", (stored_path,)
            ).fetchone()
            if mapped is not None and mapped["photo_id"] != photo_id:
                raise ValueError(
                    f"Photograph content changed at {stored_path}; review it before import."
                )
            connection.execute(
                """
                INSERT INTO photo_files (file_path, photo_id, original_filename, is_primary)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (file_path) DO UPDATE SET
                    original_filename = excluded.original_filename,
                    is_primary = excluded.is_primary
                """,
                (stored_path, photo_id, path.name, int(stored_path == primary_path)),
            )
            path_to_photo_id[path] = photo_id

    inserted_albums = 0
    updated_albums = 0
    skipped_albums = 0
    membership_count = 0
    for album in albums:
        photo_ids = [path_to_photo_id[path] for path in album["images"]]
        years = [
            int(photo_metadata[photo_id].captured_at[:4])
            for photo_id in photo_ids
            if photo_metadata[photo_id].captured_at
        ]
        year = album["configured_year"] or (max(years) if years else None)
        cover_photo_id = photo_ids[0] if photo_ids else None
        existing = connection.execute(
            "SELECT id FROM albums WHERE slug = ?", (album["slug"],)
        ).fetchone()
        if existing is None:
            cursor = connection.execute(
                """
                INSERT INTO albums (
                    slug, title, label, year, status, cover_photo_id,
                    source_system, source_id
                ) VALUES (?, ?, ?, ?, 'published', ?, 'legacy-portfolio', ?)
                """,
                (
                    album["slug"], album["title"], album["label"], year,
                    cover_photo_id, album["slug"],
                ),
            )
            album_id = cursor.lastrowid
            inserted_albums += 1
        elif overwrite:
            album_id = existing["id"]
            connection.execute(
                """
                UPDATE albums SET
                    title = ?, label = ?, year = ?, status = 'published',
                    cover_photo_id = ?, source_system = 'legacy-portfolio',
                    source_id = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (
                    album["title"], album["label"], year, cover_photo_id,
                    album["slug"], album_id,
                ),
            )
            connection.execute("DELETE FROM album_photos WHERE album_id = ?", (album_id,))
            updated_albums += 1
        else:
            album_id = existing["id"]
            skipped_albums += 1

        if existing is None or overwrite:
            for position, photo_id in enumerate(photo_ids, 1):
                connection.execute(
                    """
                    INSERT INTO album_photos (album_id, photo_id, position)
                    VALUES (?, ?, ?)
                    """,
                    (album_id, photo_id, position),
                )
        membership_count += len(photo_ids)

    connection.commit()
    return PortfolioReport(
        file_count=len(all_paths),
        unique_photo_count=len(grouped),
        duplicate_file_count=len(all_paths) - len(grouped),
        album_count=len(albums),
        membership_count=membership_count,
        exif_count=exif_count,
        dated_photo_count=dated_photo_count,
        inserted_photos=inserted_photos,
        updated_photos=updated_photos,
        skipped_photos=skipped_photos,
        inserted_albums=inserted_albums,
        updated_albums=updated_albums,
        skipped_albums=skipped_albums,
    )
