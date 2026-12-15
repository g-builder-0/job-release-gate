# Design direction

One page that every screen follows (D-069). All data shown is synthetic.

## Two settings

- **Analyst monitor** (1366 × 768 to 1920 × 1080): dense tables, 14 px body text, everything for one task on one screen without scrolling sideways.
- **Release board on a shop-floor display** (1920 × 1080, full screen, read from a few metres): 28 px rows, 40 px headings, no controls except leaving full screen, refreshes itself.

## Palette

Light and calm, so status color is the only loud thing on the page.

| Use | Color | Notes |
|-----|-------|-------|
| Page background | `#F4F6F9` | |
| Sidebar, sign-in background | `#14263F` | text `#CBD7E8`, white when chosen on `#24406A`; focus ring `#9CC4F5` (D-090) |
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

The system font stack (`system-ui, "Segoe UI", Roboto, sans-serif`); numbers and dates in tabular figures. Sizes: 14 px body, 13 px table secondary text, 24 px page titles, 28 px counts, 28 px and 40 px on the board. Sentence case everywhere; glossary terms from `CLAUDE.md` in screen text.

## Density and layout

- A dark sidebar on the left with the product name and the screens, and one line above each screen with a job-number box, the "as of" date, and the signed-in user and roles (D-090). A count beside a screen's name says how much is waiting there, in amber on the user's own screens; nothing waiting shows no count (D-102).
- Pages have a title, one line saying what the page answers, then the content.
- Rounded corners (8 px) and a faint shadow on cards and tables; nothing else is decorated.
- Tables: 36 px rows, left-aligned text, right-aligned quantities, a sticky header. Rows are focusable; arrow keys move between rows and Enter opens the row.
- 8 px spacing grid.

## Components

- **Status badge:** pill, symbol plus words.
- **Counts by verdict:** a number with the verdict's symbol and words. On the release board they filter the list; on the backlog they open the filtered board (D-091). In full screen they only inform.
- **Verdict card:** leads a job's screen: the verdict and its reasons on the left, key dates and ratings on the right, with an edge in the verdict's color.
- **Next step:** a pale blue band under the verdict with one sentence and, for a role that can act, one button (D-099).
- **Part label:** a badge that says what is wrong with a part, with the numbers. Its row has a tinted background and an edge in the same color (D-098).
- **Warning:** a tinted red block that says why something cannot be done, in place of the button that would fail (D-101).
- **Delivery sentence:** a full sentence that states the finding, such as how late a delivery can be, in place of controls for finding it. Choosing it shows the delay on the calendar (D-103).
- **Connection line:** one line, green with a check mark ("Receiving updates") or red with a cross ("Not set up"), then the time of the last message and the counts (D-120).
- **Reference IDs:** an ID that only identifies a record, such as a sender's message ID, is in small gray fixed-width type, so it is not read as content (D-121).
- **Calendar:** one row of text per delivery or job, with a picture under it. A blue diamond is a delivery, a dark yellow mark is the day a job becomes late, a green or red bar is production, and a black line is the promised date. The text says all that the picture shows.
- **Table:** described above; empty state says what would appear and why there is none.
- **Loading:** a line of text ("Loading shortages…"), announced to screen readers; no spinners that hide layout. Reloading the same data keeps the old rows until the new ones arrive (D-092).
- **Error:** a red-bordered box with the server's message in plain words and a Retry button.
- **Buttons:** primary (accent fill), secondary (outline), danger (red outline). A reason field sits next to approve and reject.
- **Dialog:** for confirming a rule approval. Focus moves into it, stays there, Escape closes it, and focus returns to the button that opened it.
- **Synthetic data label:** the footer of every screen says "All data is synthetic."
