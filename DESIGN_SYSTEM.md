# Design system

The live Flask site uses `src/njedger/static/design-system.css` as its shared
design source. The `experiment/primary-colour-abstract-design` branch explores
a graphic poster direction: yellow framing, cobalt blue, vivid red, black type,
and a small vocabulary of circles, bars, and squares. The reading surface stays
warm white so long pieces remain comfortable to read.

## Structure

The stylesheet has four layers:

1. Foundations define colour, type, spacing, layout, borders, and motion.
2. Base elements define the default HTML appearance.
3. Layouts define page containers and responsive structure.
4. Components define navigation, writing, albums, photographs, and previews.

The authenticated reference page is available at `/admin/design/`. It renders
the live tokens and representative components.

Use `/admin/design/?palette=complementary` to compare the older warm-neutral,
deep-blue, and burnt-orange palette. The preview is isolated to that page.

## Change a palette

Edit the semantic colour tokens at the start of `design-system.css`:

```css
:root {
  --color-canvas: #fffdf5;
  --color-surface: #ffe44f;
  --color-text: #141414;
  --color-muted: #414141;
}
```

Components must use tokens such as `--color-text`. Do not repeat a colour value
inside a component unless it has a unique visual purpose.

## Add or change a component

- Reuse existing foundation tokens.
- Keep the component independent of a specific page where practical.
- Add a representative example to `/admin/design/`.
- Check narrow and wide layouts.
- Preserve visible keyboard focus and reduced-motion behaviour.

Add a new token only when an existing token does not describe the intended
purpose. Do not add a framework or CSS build step for token substitution.
