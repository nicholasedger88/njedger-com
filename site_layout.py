"""Shared navigation markup used by the static section builders."""

from html import escape


def navigation(root_prefix, section, current_label=None):
    sections = (
        ('home', 'index.html'),
        ('photographs', 'portfolio/index.html'),
        ('stories', 'stories/index.html'),
    )
    links = []
    for label, path in sections:
        current = ''
        if label == section:
            current = ' aria-current="true"' if current_label else ' aria-current="page"'
        links.append(
            f'            <li><a href="{escape(root_prefix + path, quote=True)}"{current}>'
            f'{label}</a></li>'
        )
    menu = '\n'.join(links)
    breadcrumb = ''
    if current_label:
        section_path = dict(sections)[section]
        breadcrumb = f'''
        <nav class="breadcrumbs" aria-label="Breadcrumb">
          <ol>
            <li><a href="{escape(root_prefix + section_path, quote=True)}">{section}</a></li>
            <li><span class="breadcrumb-separator" aria-hidden="true">/</span><span aria-current="page">{escape(current_label)}</span></li>
          </ol>
        </nav>'''
    return f'''      <div class="navigation">
        <nav class="site-navigation" aria-label="Main navigation">
          <ul>
{menu}
          </ul>
        </nav>{breadcrumb}
      </div>'''
