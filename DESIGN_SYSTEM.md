# Design system: a numbered index

The live Flask site uses `src/njedger/static/design-system.css`. Every page has
a plain white background, black type, and the same numbered navigation tabs.

## Colour

| Role | Colour | Use |
| --- | --- | --- |
| White | `#ffffff` | Page and unselected tabs |
| Ink | `#171717` | Text, rules, drawing |
| Lapis | `#2944c7` | Home and stories tabs |
| Persimmon | `#e84a37` | Creative tab |
| Yolk | `#f2cf43` | Diary tab and small drawing marks |
| Secondary ink | `#56524b` | Dates and supporting text |

Use colour as an accent. The selected tab carries the section colour;
photography and utility pages stay black and white.

## Type and composition

Use the same sans serif family for the wordmark, navigation, headings, and
reading text. Photograph EXIF details use the Consolas/Courier monospace stack.
Keep the type scale compact and give long text generous line height.

The masthead is a single, sticky row of five numbered tabs under the wordmark.
The selected tab has a folded corner. Its position and structure are identical
on every page; the photography label shortens to “photos” on narrow screens.
At wider widths, each tab carries a small original line sketch: a winding path,
a daybreak, a wandering mark, an open set of pages, or a picture frame. They
stay out of the narrow layout, where the labels need the space.
Hovering or focusing a tab lifts it to reveal its section colour and folded
corner. On long pages, a thin line under the masthead tracks reading progress.
A pressed tab settles briefly.
The active tab identifies each section, so section indexes have no repeated
visible heading or introductory blurb. Individual writing pieces and albums
keep their own titles and descriptions.
Give the content a clear pause below the masthead. Use generous vertical space
between ruled index entries, album groups, photographs, and reading paragraphs;
keep the mobile rhythm a little tighter so the content remains easy to scan.
The home page shares the white canvas and content width of the other pages;
its biography and small ink drawing sit in the content area. The drawing looks
toward the pointer and answers every click with a fading “hello!”; keyboard users
can activate the same button. These effects honour reduced-motion settings.
Indexes use thin ruled rows. The rows get a short colour mark and a small title
shift on hover or keyboard focus. Gallery photographs lift without rotating.

## Implementation

Foundation tokens sit at the start of `design-system.css`; section colour is
assigned with `data-section` on the page body. Components should use tokens
instead of repeating a colour value. The authenticated reference page at
`/admin/design/` renders the live tokens and representative components.
`/admin/design/?palette=complementary` retains the earlier warm-neutral palette
for comparison on that page only.

Check narrow and wide layouts, visible keyboard focus, and reduced-motion
behaviour whenever components change. No CSS framework or build step is needed.

## Visual references

Jay Cover's [portfolio](https://jaycover.com/) and published
[artist profile](https://www.jackywinter.com/artists/jay-cover) informed the
restraint of this iteration: white space, economical line, legible forms, and
a small amount of humour. The public
[Instagram grid](https://www.instagram.com/jay__cover/?hl=en) shows a bolder
use of colour and characters. The site-specific sketches and notebook character
are original drawings tied to the subjects of this website.
