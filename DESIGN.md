# Design

World: **railway signal-box interlocking.** A real interlocking cannot show a proceed signal until the route is proven safe. Sentinel-Ops's contract enforcer does the same thing, so the world explains the product rather than decorating it.

## Rules
- **The eight gates are a track diagram.** One signal per gate. Lamps are mint when cleared, red when holding, amber when waiting for a person, and dark when the gate was not reached. The incident is a white train held before the first signal that has not cleared.
- **The contract check has an indigo interlock bar.** It sits across the track when an attack is held and is raised when the route is released.
- **The world stays inside the diagrams, the type and the palette.** Panels and controls stay standard, so the screen never becomes a signal-box costume.
- **One line weight (3), right angles only, fixed 12px labels.**
- **Nothing disappears.** A refused call stays on screen, struck through, next to the source of the injected text.
- **Severity is shown by size before colour.** Holding sections and lamps are drawn larger, so the screen still reads for colour-blind viewers.
- **Deny and Reset stand apart.** Deny sits at the far end of the row from Approve. Reset sits below the scenarios with clear space around it.
- **Motion only for state.** The one authored moment is the train running the route as each signal lights. There are no tilts, spins, glows or decorative entrances.

## Tokens (`frontend/tokens.css`)
| Role | Value |
|---|---|
| Onyx ground and panels | `#0b0b0f`, `#13131b`, `#1c1b28` |
| Electric Indigo (interlock, Approve, selection) | `#6f00ff`, text tint `#b18bff` |
| Tropical Mint (cleared, verified) | `#3df5b5` |
| Holding / waiting / unlit lamp | `#ff7a70` / `#ffb547` / `#23222f` |
| Bold white headings | `#ffffff`, Bahnschrift 700 |

**The gradient touch** runs indigo into mint. It appears only on the lit route of a fully verified fix, starting from the contract lock.

**Lettering:** Bahnschrift, Windows' build of DIN 1451, the German railway and road signage face. It covers headings, labels and numbers. Body text is Segoe UI Variable, and code and hashes are monospace.

**Fallback:** on machines without Bahnschrift, the stack falls back to DIN Alternate, then Segoe UI.

## Route overview (`frontend/route.js`)
- The lab is drawn as a track plan: alerts come in, pass the contract lock, then branch to `lab-postgres`, `lab-webapp` and `lab-nginx`.
- Each branch's track section lights from real data only:
  - red while the service's readings are bad;
  - amber while an approval is waiting;
  - mint briefly after a verified fix.
- The home signal turns red when an attack is held.
