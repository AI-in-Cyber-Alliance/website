# AI Cyber Alliance — design system

What the shipped pages use. `index.html` holds the source of truth in its `:root` block;
`code-of-conduct.html` and `labs/index.html` copy the tokens they need and must stay in step.

## Color

| Token | Value | Role |
|---|---|---|
| `--charcoal` | `#2B292A` | Default background (dark sections, nav, footer) |
| `--offwhite` | `#EFEFEF` | Text on dark; background of `.section.light` |
| `--blue` (Cloud Blue) | `#839CF8` | **Primary.** Buttons, links, active nav. On off-white use `#3E50B5` (`--link` in light sections) |
| `--pink` (Pulse Pink) | `#EAA4A4` | **Secondary.** Eyebrows, card headings, tags, the dashed "open slot" cards. On off-white use `--pink-deep` `#AD3E3E` |
| `--magenta` | `#ED58F5` | Highlight, sparingly: hover, selection, focus ring on dark |

Text steps: `--ink` (full), `--ink-2` (supporting, ~.72 alpha), `--ink-3` (muted, ≥ .60 on dark,
≥ .68 on light — lower fails contrast). Surfaces: `--card` `#343233` on dark, `#FFFFFF` on light;
hairlines `--line` / `--line-2`.

Focus ring: magenta on charcoal, `#3E50B5` on off-white (magenta is 2.5:1 there).

## Type

| Token | Face | Use |
|---|---|---|
| `--font-display` | Atkinson Hyperlegible Next 600 | h1–h3, card names, big numbers |
| `--font-body` | Atkinson Hyperlegible Next 400/500 | All prose, buttons, links |
| `--font-mono` | Atkinson Hyperlegible Mono | Metadata only: eyebrows, status pills, dates, durations, footer nav, group labels |

Sizes: h1 58 / 38px (phone), h2 37 / 29px, lead 17.5px, body 15–16px, small 13–13.5px,
floor 12px. Eyebrows and group labels are mono, uppercase, letter-spaced.

## Layout and rhythm

- Content width 1180px, 32px gutters (20px under 480px).
- Large sections alternate charcoal / off-white (`.section` / `.section.light`); the closing
  "Get involved" block is a darker `#232122` island.
- Section padding: `.pad` 80px (56 on phones), `.pad-sm` 64, `.pad-lg` 88. 32px between
  groups inside a section.
- Reading order: Hero → Meet-ups → Format → About → Members → Hosts → (Talks, hidden) →
  Get involved. Nav links follow it.

## Components

- **Buttons:** `.btn-primary` Cloud Blue fill, charcoal text, hover one step lighter
  (`#9AAFFA`). `.btn-ghost` outline, magenta border on hover. The page's one main action
  carries a Pulse Pink edge (`.btn-glow` / `.nav-cta`). No glows or drop shadows on buttons.
- **City cards:** three states, set by class and status pill. Live (`.city.live`, blue edge,
  date block, Register) → resting (status, name, venue only) → open slot (`.city.open`,
  dashed pink). When nothing is live, a single statement replaces the dates note and resting
  cards tighten into one row.
- **Cards** (format, members, hosts, get-involved): `--card` fill, 1px hairline, 12–16px
  radius, Pulse Pink border on hover. Callouts use a full pink-tinted border, never a side
  stripe.
- **Text that isn't interactive doesn't look like a button:** tags are small rectangles,
  city lists are prose.
- **Phone nav:** under 860px the links fold behind a 44px menu button; logo and
  "Find a meet-up" stay on one row. Hit areas for small links are padded to 44px.

## Rules

- Respect `prefers-reduced-motion` (smooth scroll is off when reduced).
- External links open in a new tab with `rel="noopener"`; internal links don't.
- Exported material that keeps its own styling (e.g. `labs/agents-hunting-agents.html`)
  gets a fixed "← AI Cyber Alliance · Labs" link and is labelled as an export where it's linked.
