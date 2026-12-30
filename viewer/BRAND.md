# complydoc brand guidelines

How complydoc looks and sounds, in the viewer and anywhere else it shows up.
The tokens live in [`src/index.css`](src/index.css), on shadcn/ui's names, so
every component picks them up without being told.

## Principles

1. **Calm.** The report is read by someone deciding what to do about their
   documents. Nothing blinks, nothing shouts, and colour means something.
2. **Short labels over paragraphs.** A heading and a number say more than a
   sentence explaining them. If a section needs a paragraph to be understood,
   the section is wrong.
3. **Clearly separated.** One idea per section, a separator between sections,
   one heading each.
4. **Evidence first.** Show what was found and where. Opinions, such as a
   recommended loader, come with the reason next to them.

## Name and mark

- The name is always lowercase: **complydoc**, even at the start of a sentence.
- The mark is a page with a cat's ears and a folded corner: the document and its
  reader in one shape. Straight edges and 45 degrees only.
- Use [`Logo`](src/components/Logo.tsx) in the app.
- In the UI the mark is one colour, ink, with no plate behind it. As an icon it is white on black.
  Don't recolour it, stretch it or outline it.

## Colour

Colour carries state. A colour that doesn't mean anything is grey.

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `background` | `#fbfbf8` | `#101013` | The page |
| `card` | `#fbfbf8` | `#101013` | Cards, tables, panels |
| `foreground` | `#1a2036` | `#fafaf4` | Body text ("ink") |
| `muted-foreground` | `#5d5a60` | `#a1a1aa` | Labels, secondary text |
| `faint` | `#77717c` | `#8f8f98` | Footnotes, weights, the least important text |
| `border` | `#e4e3de` | `#27272b` | Card edges, table rules, separators |
| `primary` | `#1a2036` | `#fafaf4` | Main action fill, focus ring |
| `mark` | `#5cb6fb` | `#85d4ff` | The cat |
| `viz-blue` | `#5cb6fb` | `#7dbcf2` | Readiness, loading and documents |
| `viz-slate` | `#8496b3` | `#8b9cb8` | Splitting and analysing |
| `viz-iris` | `#8b8ff0` | `#a9acf8` | What needs a look: scans, medium severity |
| `viz-sky` | `#a9d4f7` | `#c4e2fb` | OCR and transforms |
| `viz-indigo` | `#2f4a75` | `#4f78b8` | Reading, and the high end of a scale |
| `viz-stone` | `#b9b8b1` | `#7d7c78` | Cost, vision and storage |
| `sidebar` | `#f5f4ef` | `#141417` | The sidebar, a step darker than the page |
| `sidebar-accent` | `#e6e5df` | `#27272b` | The current page |
| `panel-header` | `#fbfbf8` | `#101013` | The head of a card or table |
| `success` | `#2f5f96` | `#a9d4f7` | Passed, ready, kept, recommended |
| `warning` | `#3f4192` | `#b9bcfb` | Needs work, close, medium severity |
| `destructive` | `#1a2036` | `#fafaf4` | Not ready, missed, high severity: solid ink |
| `muted` | `#f5f4ef` | `#1a1a1e` | Neutral badges, quiet fills |

Rules:

- Use the token, never the hex value: `text-muted-foreground`, not `text-[#666]`.
- State colours go on a soft fill, as in a badge, not on large areas.
- No yellow, no green and no red. The viewer has four things to colour with: ink, blue
  and its shades, stone grey, and iris. A rainbow of statuses is what we moved away from.
- Status is strength, not hue: pale sky for passed, soft iris for needs a look, solid
  ink for flagged. Every status comes with its word or glyph, never colour alone.
- Iris means "look here", so a screen has little of it. The current page in the sidebar
  is a neutral fill.
- What is selected is outlined in ink.
- In a diff, added text sits on sky and lost text on stone.
- Trace warnings (a document with no text, tiny chunks) stay neutral: the
  Warning glyph in muted grey on a muted panel.
- Dark mode is a neutral near-black, as on complydoc.io: menus and quiet fills sit
  a step above it. It is its own palette, not an inversion. Don't
  write `dark:` overrides; the tokens already switch.

## Typography

- **Manrope** for everything, **JetBrains Mono** for code, file keys and quoted
  document text. Both are bundled with the viewer, never fetched. The same two
  fonts are used on complydoc.io and the Veil site.
- Weights: 400 for text, 500 for labels and controls, 600 for headings. Nothing
  heavier.
- Figures use tabular numbers (set on `body`), so columns of digits line up.
- Sizes, from the Tailwind scale:

| Role | Class |
| --- | --- |
| Headline figure | `text-3xl` to `text-4xl`, semibold, tight tracking |
| Section heading | `text-lg`, semibold |
| Sub-heading, card title | `text-base`, semibold or medium |
| Body, table cells | `text-sm` |
| Labels, notes | `text-xs`, muted |

- Sentence case everywhere: "Quick wins", not "Quick Wins".
- No em dashes. Use a full stop or a comma.

## Layout

The app follows the shape of LangSmith, the tool most of complydoc's readers
already use: a slim sidebar that collapses to icons, with the mark, the open
report and the pages; a thin bar across the top saying where you are, with the
light and dark switch at its right; and the
page beneath, dense and full width. Findings link to where they are: an
identifier on the Security page opens its document on its page, boxed on the
picture and marked in the text.

## Shape and space

One scale for the viewer, complydoc.io and the Veil site.

- Space on Tailwind's 4px grid: `gap-1` icon to label, `gap-4` inside a group,
  `gap-8` between groups, `gap-12` from a section heading to its content. Site
  sections are `py-24 md:py-32`, with a `px-6 xl:px-12` gutter.
- Radius from `--radius: 0.25rem`, nearly square everywhere, to sit with the pixel
  drawings. Bars in charts have square ends.
- An inner radius is one step smaller than the one around it.
- Borders are 1px in the `border` colour. No coloured borders, except the focus
  ring and a form error. Dashed only for a drop zone.
- No shadows on the page. Only layers that float get one: menus, dialogs,
  toasts and the cookie banner.
- Card padding is `p-4` in the app and `p-6 md:p-8` on the sites.
- Separate sections with `SectionStack`, which draws a `Separator` between them.

## Icons

- Phosphor (`@phosphor-icons/react`), regular weight, for everything generic:
  arrows, copy, settings, close.
- complydoc's own glyphs for product ideas (router, trace, extraction, gateway,
  personal data, hidden text, model, cost). They are drawn on Phosphor's grid
  (256 units, 16 stroke, round caps), so the two sets sit together.
- One glyph per idea, the same everywhere. Always `currentColor`, never on a
  coloured tile. 16px in tables, 20px in navigation and status, 24px in cards.

## Components

Every piece of UI comes from shadcn/ui ([`src/components/ui`](src/components/ui)),
added with its CLI. The complydoc components in [`src/components`](src/components)
only put shadcn parts together:

| Need | Use | Built from |
| --- | --- | --- |
| A page section | `Section`, stacked in `SectionStack` | heading, `Separator` |
| A headline number | `Stat` in a `StatGrid` | `Card` |
| A table of rows | `DataTable` | shadcn's data table: `Table` on TanStack Table |
| A state label | `ToneBadge` (good, neutral, warn, bad) | `Badge` |
| Readiness at a glance | `ReadinessChart` | `Chart` (Recharts donut) |
| Counts or prices by name | `BarList`, one row height for every chart | `Chart` (Recharts horizontal bars) |
| A list of things | `ItemGroup` and `Item` | shadcn |
| A recommendation or caveat | `Alert` | shadcn |
| Nothing to show yet | `Empty`, with a sleeping `Cat` when a whole page is empty | shadcn |
| Side by side | `ResizablePanelGroup` | shadcn |
| Choosing among a few | `ToggleGroup`, or `Select` for more | shadcn |
| Light or dark | `ModeToggle`, one button at the top right | `Button`, `Tooltip` |
| Navigation | `Sidebar` and `Breadcrumb` | shadcn |

Three things are drawn here, because no shadcn registry has them (checked:
@shadcn, @reui, @kibo-ui, @magicui, @shadcnblocks, @diceui, @tailark):

- the diff marks in a reading ([`DiffText`](src/features/documents/detail/DiffText.tsx)),
  `<mark>` on the theme's tokens: lost words `destructive-soft`, added ones `success-soft`;
- the identifier boxes laid over a page picture ([`PagePicture`](src/features/documents/detail/PagePicture.tsx)),
  each a shadcn `Tooltip` trigger;
- the weave ([`Masked`](src/components/Masked.tsx), `.weave` in `index.css`), slanted ink
  lines on a pale strip: a value was here and is covered. Use it for masked values and for
  nothing else, so it always means the same. Page pictures and cleaned PDFs draw the same
  lines ([`utils/weave.py`](../src/complydoc/utils/weave.py)).

## Voice

- Plain, specific and short. "Use pypdf", then the reason.
- Say what was checked and what was not. Never imply a clean result where
  nothing was looked at.
- Name things the way complydoc's report names them: "Person name", "IBAN",
  "Readiness".
