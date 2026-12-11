# Design direction

One page that every screen follows (D-069). All data shown is synthetic.

## Two settings

- **Analyst monitor** (1366 × 768 to 1920 × 1080): dense tables, 14 px body text, everything for one task on one screen without scrolling sideways.
- **Release board on a shop-floor display** (1920 × 1080, full screen, read from a few metres): 28 px rows, 40 px headings, no controls except leaving full screen, refreshes itself.

## Palette

Light and calm, so status color is the only loud thing on the page.

| Use | Color | Notes |
|-----|-------|-------|
| Page background | `#F6F7F9` | |
| Surface (cards, tables) | `#FFFFFF` with `#D9DDE3` borders | |
| Text | `#1B1F24`; secondary `#4A525C` | both AA on white and on the page |
| Accent (links, focus, primary buttons) | `#1F5FAD` | white text on it is AA |
| Focus ring | 3 px `#1F5FAD` outline, 2 px offset | always visible on keyboard focus |

Status colors are a tinted background with dark text of the same hue, all AA:

| Status | Symbol | Background | Text |
|--------|--------|------------|------|
| blocked, fail, short, rejected | ✕ | `#FBE3E1` | `#8C1D12` |
| needs review, requested | ? | `#FCEBCF` | `#7A4100` |
| at risk | ! | `#FFF4BF` | `#6B5200` |
| ready with deviations | ≈ | `#E0ECFA` | `#1A4F8F` |
| ready, pass, on time, covered, approved | ✓ | `#DDF2E3` | `#1D5E31` |
| not applicable | – | `#ECEEF1` | `#3D444D` |

Status is never color alone: every badge shows its symbol and its words.

## Type

The system font stack (`system-ui, "Segoe UI", Roboto, sans-serif`); numbers and dates in tabular figures. Sizes: 14 px body, 13 px table secondary text, 20 px page titles, 28 px and 40 px on the board. Sentence case everywhere; glossary terms from `CLAUDE.md` in screen text.

## Density and layout

- A top bar with the product name, the screens, the "as of" date, a job-number box and the signed-in user.
- Pages have a title, one line saying what the page answers, then the content.
- Tables: 36 px rows, left-aligned text, right-aligned quantities, a sticky header. Rows are focusable; arrow keys move between rows and Enter opens the row.
- 8 px spacing grid.

## Components

- **Status badge:** pill, symbol plus words.
- **Table:** described above; empty state says what would appear and why there is none.
- **Loading:** a line of text ("Loading shortages…"), announced to screen readers; no spinners that hide layout.
- **Error:** a red-bordered box with the server's message in plain words and a Retry button.
- **Buttons:** primary (accent fill), secondary (outline), danger (red outline). A reason field sits next to approve and reject.
- **Dialog:** for confirming a rule approval. Focus moves into it, stays there, Escape closes it, and focus returns to the button that opened it.
- **Synthetic data label:** the footer of every screen says "All data is synthetic."
