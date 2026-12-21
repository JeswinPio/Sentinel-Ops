---
version: 1
slug: "frontend-index-html"
primary_target: "frontend/index.html"
related_targets: []
---

# Surface brief: Sentinel-Ops control centre (/ui)

Scope: whole control centre (incidents, scenarios, lab health, evidence). Mode: Operate.
Audience: review panel watching a live demo, and an on-call SRE. Job: see what needs a person, run scenarios, approve or deny, read the evidence.
Constraints: offline (no CDN), all alert text escaped, redraw only on change, no blocking dialogs, every keyboard shortcut kept, blockchain 2-of-3 approval kept. Light and dark themes (follow the system, with a toggle). Works on phone and tablet.
User answers (2026-12-19): open to new colours; adaptable to all viewing situations; comfort = easier to read, clear at a glance, easier to navigate, works on phone/tablet; railway track free to replace. Chose "Evidence locker".

## Direction contract

THESIS: Every incident is a numbered exhibit with a sealed chain of custody; the screen refuses the dark NOC wall of glowing tiles and the generic white SaaS card grid.

OWN-WORLD: Paper-grey ground (dark: graphite), ink rail, evidence-marker yellow number tags in Archivo Narrow, custody dots (green signed, yellow waiting, red held, hollow not reached), ink seal chips for hashes, red seal band only on held attacks. Archivo headings, Segoe UI body, tabular figures.

STORY: The reviewer sees which exhibit needs a person, opens it, reads its custody chain gate by gate, watches two operators sign on the blockchain, and sees recovery measured and the log sealed.

FIRST VIEWPORT: Left ink rail (brand tag, Incidents, Scenarios, Lab, Evidence, health seals, theme). Queue column of exhibits with yellow tags and status words, "needs you" first. Detail: tag + title + status, verdict line, custody chain beside the approval / attack / recovery card, sealed log below.

FORM: Grounded candidate 5 of 7 (chain-of-custody evidence), seed:91d51cb813e8772c.

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
