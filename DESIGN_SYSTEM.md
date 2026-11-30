# Design system: a notebook with one loud cover

The live Flask site uses `src/njedger/static/design-system.css`. This branch
develops the primary-colour experiment into a more personal visual language:
one expressive cover, quiet reading pages, and a small ink drawing that belongs
to the site instead of a collection of abstract shapes.

## Colour

| Role | Colour | Use |
| --- | --- | --- |
| Chalk | `#f8f3e9` | Page background and light text on strong fields |
| Ink | `#171717` | Body text, rules, drawing |
| Lapis | `#2944c7` | Home cover and stories |
| Persimmon | `#e84a37` | Creative writing |
| Yolk | `#f2cf43` | Diary and the occasional small mark |
| Secondary ink | `#56524b` | Dates and supporting text |

Keep most of each page chalk and ink. Give a section one saturated colour at a
time. The home cover is lapis; diary uses yolk; creative uses persimmon; stories
use lapis; photography stays neutral so the photographs supply the colour.
Avoid cycling colours through cards or repeating all three accents in one view.

## Type and composition

Use plain sans-serif for navigation, labels, and interface text. Use Georgia for
the home name, writing titles, and longer personal text. The contrast should
feel editorial without requiring a downloaded font. Keep body text at least
16px and preserve generous line height for reading.

The full-screen home cover carries `njedger.com` with the existing biography
directly beneath it. Its navigation sits on the same lapis field at the top
edge, within easy reach on narrow screens. Other public pages put their
highlighted section title at the top; the entry title stays in the reading
area. Navigation uses regular-case links
with an underline for the active section. A single section-colour rule follows
the navigation. Indexes use thin ruled rows, not cards. A slightly uneven ink
drawing of a notebook writing on its own page supplies the home character.
Keep it sparse; it should not become a decoration on every page.

## Implementation

Foundation tokens sit at the start of `design-system.css`; section colour is
assigned with `data-section` on the page body. Components should use tokens
instead of repeating a colour value. The authenticated reference page at
`/admin/design/` renders the live tokens and representative components.
`/admin/design/?palette=complementary` retains the earlier warm-neutral palette
for comparison on that page only.

Check narrow and wide layouts, visible keyboard focus, and reduced-motion
behaviour whenever components change. No CSS framework or build step is needed.
