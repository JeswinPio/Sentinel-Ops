---
name: Sentinel-Ops
description: Every incident a numbered exhibit with a sealed chain of custody.
colors:
  marker: "#ffc400"
  marker-ink: "#17191e"
  seal-ink: "#ffd23a"
  ground: "#f4f2ec"
  ground-dark: "#121418"
  surface: "#ffffff"
  surface-dark: "#1a1d23"
  surface-2: "#faf8f3"
  sunk: "#ebe8df"
  ink: "#17191e"
  ink-dark: "#eef0f4"
  ink-2: "#3f434d"
  muted: "#636773"
  rule: "#e1ddd2"
  rule-2: "#cfc9bb"
  rail: "#17191e"
  rail-ink: "#d3d6dd"
  rail-hi: "#2c2f38"
  signed: "#1d7a57"
  signed-soft: "#dff2e8"
  signed-ink: "#145a40"
  waiting: "#b77400"
  waiting-soft: "#fff0c7"
  waiting-ink: "#6b4600"
  held: "#c62f25"
  held-soft: "#fde4e1"
  held-ink: "#9a1e16"
  info: "#2f5bd3"
  info-soft: "#e5ecfc"
  seal: "#17191e"
typography:
  figure:
    fontFamily: "Archivo, Segoe UI Variable Display, Segoe UI, system-ui, sans-serif"
    fontSize: "clamp(2.2rem, 4vw, 3.4rem)"
    fontWeight: 700
    lineHeight: 1.1
  display:
    fontFamily: "Archivo, Segoe UI Variable Display, Segoe UI, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 700
    lineHeight: 1.2
  headline:
    fontFamily: "Archivo, Segoe UI Variable Display, Segoe UI, system-ui, sans-serif"
    fontSize: "1.375rem"
    fontWeight: 700
    lineHeight: 1.2
  title:
    fontFamily: "Archivo, Segoe UI Variable Display, Segoe UI, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    lineHeight: 1.2
  tag:
    fontFamily: "Archivo Narrow, Arial Narrow, Archivo, sans-serif"
    fontSize: "15px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.02em"
  tag-lg:
    fontFamily: "Archivo Narrow, Arial Narrow, Archivo, sans-serif"
    fontSize: "24px"
    fontWeight: 700
    lineHeight: 1
    letterSpacing: "0.02em"
  verdict:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.55
  body:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.55
  body-sm:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.55
  label:
    fontFamily: "Segoe UI Variable Text, Segoe UI, system-ui, -apple-system, Roboto, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.6
  code:
    fontFamily: "ui-monospace, Cascadia Mono, Consolas, monospace"
    fontSize: "12px"
    fontWeight: 400
    lineHeight: 1.6
rounded:
  seal: "3px"
  tag: "4px"
  sm: "6px"
  md: "8px"
  pill: "999px"
spacing:
  2xs: "4px"
  xs: "8px"
  sm: "12px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  2xl: "48px"
components:
  tag:
    backgroundColor: "{colors.marker}"
    textColor: "{colors.marker-ink}"
    typography: "{typography.tag}"
    rounded: "{rounded.tag}"
    padding: "0 8px"
    height: "30px"
    width: "52px"
  tag-lg:
    backgroundColor: "{colors.marker}"
    textColor: "{colors.marker-ink}"
    typography: "{typography.tag-lg}"
    rounded: "{rounded.tag}"
    padding: "0 12px"
    height: "48px"
    width: "64px"
  tag-dim:
    backgroundColor: "{colors.sunk}"
    textColor: "{colors.ink-2}"
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.ground}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  button-quiet:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  button-quiet-hover:
    backgroundColor: "{colors.sunk}"
  button-deny:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.held-ink}"
    rounded: "{rounded.sm}"
    padding: "0 18px"
    height: "44px"
  button-deny-hover:
    backgroundColor: "{colors.held-soft}"
  filter:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.pill}"
    padding: "0 12px"
    height: "32px"
  filter-on:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.ground}"
  filter-hot:
    backgroundColor: "{colors.waiting-soft}"
    textColor: "{colors.waiting-ink}"
  status-signed:
    backgroundColor: "{colors.signed-soft}"
    textColor: "{colors.signed-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "2px 9px"
  status-waiting:
    backgroundColor: "{colors.waiting-soft}"
    textColor: "{colors.waiting-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "2px 9px"
  status-held:
    backgroundColor: "{colors.held-soft}"
    textColor: "{colors.held-ink}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "2px 9px"
  status-closed:
    backgroundColor: "{colors.sunk}"
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    rounded: "{rounded.tag}"
    padding: "2px 9px"
  seal-chip:
    backgroundColor: "{colors.seal}"
    textColor: "{colors.seal-ink}"
    typography: "{typography.code}"
    rounded: "{rounded.seal}"
    padding: "1px 7px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "16px 24px 24px"
  seal-band:
    backgroundColor: "{colors.held}"
    textColor: "#ffffff"
    padding: "6px 24px"
  nav-item-on:
    backgroundColor: "{colors.rail-hi}"
    textColor: "#ffffff"
    rounded: "{rounded.sm}"
    padding: "0 12px"
    height: "44px"
---

# Design System: Sentinel-Ops

## Overview
**Creative North Star: "The Evidence Locker"**

Every incident is a numbered exhibit with a sealed chain of custody. The exhibit is named by a yellow evidence-marker tag (`631C`, `F967`), its eight gates are read top to bottom as a custody chain of dots, the hashes that prove it are small ink seal chips, and a held attack is the only thing that ever gets a red seal band across its card. The screen reads like a case file being worked: which exhibit needs a person, what holds it, who signed, and the sealed log.

The world lives in four objects (marker tag, custody dot, seal chip, seal band) and in the paper-and-graphite palette. Everything else is a calm, standard working surface: plain cards with hairline rules, ink buttons, pill filters. The screen refuses both the dark NOC wall of glowing tiles and the generic white SaaS card grid; it never dresses up as a crime-scene costume (no tape, no stamps, no typewriter type).

Light is the evidence room by day (paper ground), dark is the same room at night (graphite ground). Both follow the system through `light-dark()` and the rail's theme button can pin either. The left ink rail stays dark in both.

**Key Characteristics:**
- Yellow marker tags in Archivo Narrow are the world's one loud object.
- Status is a word plus a dot, never colour alone: signed green, waiting amber, held red, hollow not reached.
- Hashes are shown as truncated ink seal chips with the full value in the title.
- Paper and graphite grounds, an ink rail, hairline rules, near-flat surfaces.
- Tabular figures for every time, count and measured result.
- Motion only reports a change of state.

## Colors
A paper (or graphite) evidence room with one loud marker yellow and three custody states; every colour has a light and a dark value bound by `light-dark()` in `frontend/tokens.css`.

### Primary
- **Evidence-Marker Yellow** (#ffc400): exhibit number tags, the queue count badge, the active nav icon stroke, and the waiting custody dot fill. Same in both themes, always with Marker Ink (#17191e) text.
- **Seal Ink Gold** (#ffd23a): text on seal chips only.

### Custody states
- **Signed Green** (#1d7a57 light / #3ccf95 dark): passed gates, signed operators, resolved status, "ours" bars on the evidence charts. Soft fill #dff2e8, text #145a40.
- **Waiting Amber** (#b77400 light / #ffbf3c dark): a gate or exhibit waiting for a person; the "Needs approval" filter. Soft fill #fff0c7, text #6b4600.
- **Held Red** (#c62f25 light / #ff6a5e dark): held or blocked gates, attack status, the seal band, baseline bars, bad gauges. Soft fill #fde4e1, text #9a1e16.
- **Case Blue** (#2f5bd3 light / #8aa8ff dark): focus ring, caret, unseen-incident dot, running-scenario progress and the real-lab scenario border. Never a status.

### Neutral
- **Paper Ground** (#f4f2ec) / **Graphite Ground** (#121418): the page.
- **Sheet** (#ffffff / #1a1d23): cards, buttons, chips. **Queue Paper** (#faf8f3 / #1f2229): the queue column and inner boxes. **Sunk** (#ebe8df / #0e1013): dim tags, closed statuses, meter tracks.
- **Ink** (#17191e / #eef0f4), **Ink 2** (#3f434d / #c5c9d2), **Muted** (#636773 / #9ea3ae): text in three steps.
- **Rule** (#e1ddd2 / #2a2e37) and **Rule 2** (#cfc9bb / #3a3f4a): hairlines and control borders.
- **Ink Rail** (#17191e / #0b0c0f) with Rail Ink text (#d3d6dd) and Rail Highlight (#2c2f38).

### Named Rules
**The One Marker Rule.** Yellow belongs to exhibit tags, the needs-you count and the active nav mark. It is never a button, a heading colour or a background wash.

**The Word-and-Dot Rule.** Every state is a word plus a dot or fill; the colour confirms, it never carries the meaning alone. Waiting and held custody dots are also drawn larger (18px against 16px).

## Typography
**Display Font:** Archivo (500 to 700, self-hosted in `frontend/fonts/`), falling back to Segoe UI Variable Display. Firm and plain, used for headings and large figures.
**Tag Font:** Archivo Narrow 700, falling back to Arial Narrow. Used only inside marker tags, count badges and the seal band.
**Body Font:** Segoe UI Variable Text, then system-ui. **Code Font:** ui-monospace, Cascadia Mono, Consolas, for tool calls, hashes and keys.

### Hierarchy
- **Figure** (Archivo 700, clamp(2.2rem, 4vw, 3.4rem), 1.1): measured results on the Evidence page.
- **Display** (Archivo 700, 1.75rem, 1.2): page titles and the exhibit title.
- **Headline** (Archivo 700, 1.375rem): empty-state heading.
- **Title** (Archivo 700, 1rem): card headings, with a muted 0.875rem body-font aside.
- **Tag** (Archivo Narrow 700, 15px, +0.02em; 24px in the large tag): exhibit numbers.
- **Verdict** (body 1.125rem, Ink 2, max 70ch): the one-line reason under the exhibit title.
- **Body** (400, 1rem, 1.55) and **Body small** (0.875rem): prose, meta, notes.
- **Label** (600, 12px): status chips and table headers.
- **Code** (12px mono): seal chips and tool arguments.

### Named Rules
**The Tabular Rule.** Times, counts, table cells and figures use `font-variant-numeric: tabular-nums`.

## Layout
- **Shell:** a 212px ink rail and a stage. On the Incidents view the stage is a queue column (minmax(300px, 360px), Queue Paper, sticky head) beside the detail, each scrolling on its own at 100vh.
- **Detail:** tag, title and status in a wrapping head; the verdict line; then a two-column grid (1fr and 1.1fr, 24px gap) with the chain of custody beside the approval, attack or recovery card, and the sealed log below.
- **Pages** (Scenarios, Lab, Evidence): max 1240px, padding 32px top and clamp(24px, 4vw, 48px) sides; auto-fill grids of scenario cards (min 260px), gauges (min 240px), and three figures.
- **Spacing:** 4, 8, 12, 16, 24, 32, 48px (`--space-2xs` to `--space-2xl`).
- **Breakpoints:** at 1180px the detail stacks, action card first. At 980px the rail collapses to 76px icons and the queue and detail become two screens with a Back button. At 640px the rail becomes a 64px bottom bar with labelled icons; theme and system checks move to the top right; signatures and figures stack.

## Elevation & Depth
Flat with tonal layering: ground, queue paper, sheet and sunk do the layering, with 1px rules. The only shadow sits on things that float over the page.

**Shadow Vocabulary**
- `0 12px 36px rgb(0 0 0 / 22%)` (`--shadow-pop`): keyboard sheet, toast, event feed cards. Nothing else.
- Inset rings mark selection instead of lift: the selected queue row (`inset 0 0 0 2px` Ink), the active nav item (`inset 0 0 0 1px`).

### Named Rules
**The Floating-Only Shadow Rule.** A shadow means the element floats over the page; cards in the flow never carry one.

## Shapes
Gentle, small radii: 8px cards, gauges, figures and popovers; 6px buttons, nav items, inner boxes and signature slots; 4px marker tags and status chips; 3px seal chips; full pills for filters and counts; circles for custody dots. Borders are 1px hairlines; the approval card is the one card with a 2px Ink border, and unsigned signature slots are 1.5px dashed.

## Components
**Marker tag.** The exhibit number: yellow fill, Marker Ink, Archivo Narrow 700, 4px radius, 30px tall (48px large in the exhibit head and brand). Closed exhibits use the dim tag (Sunk fill, Ink 2 text); the empty state uses a ghost tag (Sunk, Muted).

**Buttons.** Primary is an ink slab (Ink fill, ground-coloured text, 44px, 6px radius, 600) that lightens to 86% Ink on hover and presses down 1px. Quiet is Sheet with a Rule 2 border, Sunk on hover. Deny is Sheet with Held Ink text and a 45% held border, sits at the far end of the action row (`margin-left: auto`), Held Soft on hover. Disabled is 50% opacity. Shortcut keys ride inside buttons as outlined `kbd`.

**Filters.** 32px pills, Sheet with Rule 2 border and a muted count; on is filled Ink; the "needs you" filter is Waiting Soft with a Waiting border while not selected.

**Status chip.** A 7px current-colour dot and a word, 12px 600, 4px radius, on the soft fill of its state; closed states (escalated, denied, expired, failed) use Sunk and Ink 2.

**Queue row.** Marker tag spanning two lines, title in 600 Ink, then a meta line of status chip, a mini custody strip of eight 7px dots, host and time. Hover and selection lift to Sheet; selection adds a 2px inset Ink ring; old rows fade to 62%; unseen rows carry a Case Blue dot.

**Chain of custody (signature).** Eight rows, each a 16px dot, gate name, a muted reason and a right-aligned time, separated by hairlines. Signed dots fill green; waiting dots fill marker yellow with an amber ring and grow to 18px; held dots fill red and grow to 18px; not-reached dots are hollow Rule 2 rings and the gate name goes muted.

**Approval card.** 2px Ink border, a risk table of tool calls in mono, the required operators and the ledger contract as a seal chip, then three signature slots: dashed until signed, then a solid green border on Signed Soft.

**Seal band.** On a held attack only: a full-bleed Held strip across the top of the card, white Archivo Narrow 700 13px uppercase at 0.08em, reading what happened ("Attack held · nothing ran"). Inside, the injected source sits in a Held Soft box with a red mono source tag, the refused call is struck through in red, and the rule that stopped it sits in a Signed Soft box.

**Seal chip.** Ink fill, Seal Ink Gold mono 12px, 3px radius, a hash truncated to 10 characters plus an ellipsis, full value in `title`.

**Rail.** Ink rail with large brand tag, 44px nav items (20px stroked icons at 1.8), the marker count, a red dot on Lab when a service is bad, system-check rows with green or red dots, and theme and keys buttons at the foot.

**Gauges and figures.** Sheet tiles with a muted name, a mono host, an Archivo value and a 6px meter on Sunk; a bad gauge turns Held Soft with a held meter. Evidence figures are colour-coded green (ours) or red (baseline) only by measured meaning.

## Do's and Don'ts
### Do:
- **Do** name every exhibit with a marker tag (#ffc400 on #17191e, Archivo Narrow 700) and nothing else in that yellow.
- **Do** pair every state colour with a word or a size change, as status chips and custody dots do.
- **Do** show hashes as seal chips with the full value in `title`.
- **Do** keep times, counts and results in tabular figures.
- **Do** take every colour from `frontend/tokens.css` so both themes follow.
- **Do** keep Deny at the far end of the action row from Approve.
- **Do** keep motion to state changes (a custody dot signing, a toast rising, a bar growing) between 180ms and 420ms on `cubic-bezier(0.16, 1, 0.3, 1)`, and drop it under reduced motion.

### Don't:
- **Don't** put a seal band on anything except a held attack or a tampered playbook.
- **Don't** add shadows to cards in the flow; `--shadow-pop` is only for floating layers.
- **Don't** add small uppercase labels above headings; the seal band is the one uppercase strip.
- **Don't** use yellow for buttons, washes or headings, or Case Blue for a status.
- **Don't** turn the world into a costume: no police tape, rubber stamps, typewriter type or glowing NOC tiles.
- **Don't** load fonts or scripts from a CDN; fonts are self-hosted and the console must work offline.
