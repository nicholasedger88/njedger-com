#!/usr/bin/env python3
"""Include shared templates and the contents of each images/ folder in static pages."""

from functools import cache
from datetime import datetime
from html import escape
import json
from pathlib import Path
from string import Template
import sys
from urllib.parse import quote

try:
    from PIL import Image
except ImportError:
    Image = None


ROOT = Path(__file__).resolve().parent
IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.avif'}
sys.path.insert(0, str(ROOT.parent))
from site_layout import navigation as render_navigation


@cache
def template(name):
    return Template((ROOT / 'templates' / name).read_text(encoding='utf-8'))


def document(title, root_prefix, content, current_album=None, analytics=''):
    return template('page.html').substitute(
        title=escape(title),
        root_prefix=escape(root_prefix, quote=True),
        navigation=render_navigation(root_prefix, 'photographs', current_album),
        content=content,
        analytics=analytics,
    )


def format_number(value):
    number = float(value)
    return f'{number:g}'


def format_shutter_speed(value):
    seconds = float(value)
    if seconds <= 0:
        return ''
    if seconds < 1:
        denominator = round(1 / seconds)
        if denominator and abs(seconds - (1 / denominator)) < 0.000001:
            return f'1/{denominator} s'
    return f'{seconds:g} s'


def format_camera(make, model):
    make = str(make or '').strip()
    model = str(model or '').strip()
    display_make = make.title() if make.isupper() else make
    if display_make and model.casefold().startswith(display_make.casefold()):
        return model
    return ' '.join(part for part in (display_make, model) if part)


def format_capture_date(value):
    try:
        captured = datetime.strptime(str(value), '%Y:%m:%d %H:%M:%S')
    except (TypeError, ValueError):
        return '', ''
    display = f'{captured.day} {captured.strftime("%b %Y")} · {captured.strftime("%H:%M")}'
    return captured.isoformat(), display


def exif_markup(exif):
    if not exif:
        return ''

    details = exif.get_ifd(0x8769) if 0x8769 in exif else {}
    camera = format_camera(exif.get(271), exif.get(272))
    exposure = format_shutter_speed(details.get(33434)) if details.get(33434) else ''
    aperture = f'f/{format_number(details[33437])}' if details.get(33437) else ''
    iso = f'ISO {details[34855]}' if details.get(34855) else ''
    focal_length = f'{format_number(details[37386])} mm' if details.get(37386) else ''
    datetime_value, capture_date = format_capture_date(details.get(36867) or exif.get(306))

    first_line = []
    if camera:
        first_line.append(f'<span class="photo-exif-camera">{escape(camera)}</span>')
    first_line.extend(
        f'<span>{escape(value)}</span>'
        for value in (exposure, aperture, iso, focal_length)
        if value
    )
    if not first_line and not capture_date:
        return ''

    lines = ['            <span class="photo-exif">']
    if first_line:
        lines.append('              ' + ''.join(first_line))
    if capture_date:
        lines.append(
            f'              <time datetime="{escape(datetime_value, quote=True)}">'
            f'{escape(capture_date)}</time>'
        )
    lines.append('            </span>')
    return '\n' + '\n'.join(lines)


def image_markup(image, title, position):
    source = quote(f'images/{image.name}')
    label = f'{title} — photograph {position}'
    dimensions = ''
    metadata = ''
    if Image is not None:
        with Image.open(image) as photo:
            width, height = photo.size
            exif = photo.getexif()
            if exif.get(274) in {5, 6, 7, 8}:
                width, height = height, width
            metadata = exif_markup(exif)
        dimensions = f' width="{width}" height="{height}"'
    loading = 'eager' if position <= 2 else 'lazy'
    return template('image.html').substitute(
        source=source,
        full_size_label=escape(label + ', full size', quote=True),
        label=escape(label, quote=True),
        dimensions=dimensions,
        loading=loading,
        exif=metadata,
    ).rstrip()


def gallery(folder, title):
    images = sorted(
        (item for item in (folder / 'images').glob('*')
         if item.is_file() and item.suffix.lower() in IMAGE_EXTENSIONS),
        key=lambda item: item.name,
    )
    pictures = '\n'.join(image_markup(image, title, position) for position, image in enumerate(images, 1))
    return template('album.html').substitute(images=pictures).rstrip(), len(images)


def infer_album_year(folder):
    if Image is None:
        return None

    years = []
    for image in (folder / 'images').glob('*'):
        if not image.is_file() or image.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        try:
            with Image.open(image) as photo:
                exif = photo.getexif()
                details = exif.get_ifd(0x8769) if exif and 0x8769 in exif else {}
                captured = details.get(36867) or exif.get(306)
        except (OSError, SyntaxError):
            continue
        try:
            years.append(datetime.strptime(str(captured), '%Y:%m:%d %H:%M:%S').year)
        except (TypeError, ValueError):
            continue
    return str(max(years)) if years else None


def portfolio_index(albums):
    grouped = {}
    for album in albums:
        grouped.setdefault(album.get('year') or 'undated', []).append(album)

    def year_order(item):
        year = item[0]
        return (0, -int(year)) if year.isdigit() else (1, year.casefold())

    sections = []
    for year, year_albums in sorted(grouped.items(), key=year_order):
        section_id = f'albums-{year}'
        links = '\n'.join(
            f'              <li><a href="photos/{quote(album["slug"])}/index.html">'
            f'{escape(album.get("label", album["title"]))}</a></li>'
            for album in year_albums
        )
        sections.append(
            f'          <section class="album-year" aria-labelledby="{escape(section_id, quote=True)}">\n'
            f'            <h2 class="album-year-heading" id="{escape(section_id, quote=True)}">'
            f'{escape(year)}</h2>\n'
            f'            <ul class="albums">\n{links}\n            </ul>\n'
            f'          </section>'
        )
    return template('index.html').substitute(groups='\n'.join(sections)).rstrip()


def build():
    metadata_path = ROOT / 'albums.json'
    metadata = json.loads(metadata_path.read_text())
    known = {album['slug']: album for album in metadata}
    albums = []
    image_count = 0

    for folder in sorted((ROOT / 'photos').iterdir()):
        if not folder.is_dir() or folder.name.startswith('.'):
            continue
        settings = known.get(folder.name, {})
        title = settings.get('title', folder.name.replace('_', ' ').replace('-', ' '))
        album = {
            'slug': folder.name,
            'title': title,
            'label': settings.get('label', title),
            'year': str(settings.get('year') or infer_album_year(folder) or 'undated'),
        }
        albums.append(album)
        content, count = gallery(folder, title)
        image_count += count
        (folder / 'index.html').write_text(document(
            title, '../../../', content, current_album=album['label'],
        ), encoding='utf-8')

    analytics = '''
    <script async src="https://www.googletagmanager.com/gtag/js?id=G-Q0XE8XSX56"></script>
    <script>
      window.dataLayer = window.dataLayer || [];
      function gtag(){dataLayer.push(arguments);}
      gtag('js', new Date());
      gtag('config', 'G-Q0XE8XSX56');
    </script>'''
    (ROOT / 'index.html').write_text(document(
        'photographs', '../', portfolio_index(albums), analytics=analytics,
    ), encoding='utf-8')
    stored_albums = []
    for album in albums:
        stored = {key: album[key] for key in ('slug', 'title', 'label')}
        configured_year = known.get(album['slug'], {}).get('year')
        if configured_year is not None:
            stored['year'] = configured_year
        stored_albums.append(stored)
    metadata_path.write_text(json.dumps(stored_albums, indent=2, ensure_ascii=False) + '\n')
    print(f'Built portfolio index and {len(albums)} galleries with {image_count} photographs.')


if __name__ == '__main__':
    build()
