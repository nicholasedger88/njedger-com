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

Use the same sans serif family throughout the site, including the wordmark,
navigation, headings, and reading text. Keep body text at least 16px and give
long text generous line height.

The masthead is a single, sticky row of five numbered tabs under the wordmark.
The selected tab has a folded corner. Its position and structure are identical
on every page; the photography label shortens to “photos” on narrow screens.
The active tab identifies each section, so section indexes have no repeated
visible heading. Individual writing pieces and albums keep their own titles.
The home page shares the white canvas and content width of the other pages;
its biography and small ink drawing sit in the content area. Indexes use thin
ruled rows.

## Implementation

Foundation tokens sit at the start of `design-system.css`; section colour is
assigned with `data-section` on the page body. Components should use tokens
instead of repeating a colour value. The authenticated reference page at
`/admin/design/` renders the live tokens and representative components.
`/admin/design/?palette=complementary` retains the earlier warm-neutral palette
for comparison on that page only.

Check narrow and wide layouts, visible keyboard focus, and reduced-motion
behaviour whenever components change. No CSS framework or build step is needed.
