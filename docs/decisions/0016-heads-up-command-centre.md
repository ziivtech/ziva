# 0016 A full-screen heads-up command centre

Status: accepted, 2026-12-29. Changes the look chosen in ADR 0015; its content and data stay the same.

## Context

After seeing the calm command centre (ADR 0015), the CEO asked for the futuristic "Jarvis-like" interface they had in mind: full screen, without the sidebar, highly animated, and using the UI and logo from the company site (ziivtech.netlify.app). The Milestone 1 brief said dark and calm, no neon or clutter, no animated visuals, and only real activity. The CEO's request changes the first part of that rule. The last part still holds.

## Decision

- **Home fills the screen.** The pages other than home sit in a route group, `(app)/(shell)`, whose layout adds the sidebar. Home sits outside it, under a heads-up bar with the ZIIV logo, links to the other pages, a live Accra clock and sign-out. URLs do not change.
- **ZIIV's brand.** The site's mark is drawn by `components/brand/ziiv-mark.tsx` and is the app's icon. The site uses ZIVA's own palette, plus two brand greens, `#2FA172` and `#B4E2C8` (`vivid`, `mint`), used only for glow, highlights and the mark. Montserrat stays.
- **An original design.** It copies no film's interface. ZIVA's core sits in the centre: tick rings, arcs, a radar sweep, and the five agents it delegates to in orbit. Around it are panels with corner brackets for decisions, spend (a gauge), the event stream, finished documents and the agents. A status line along the bottom shows whether the link to ZIVA is up, when it last synced and how often it checks.
- **Two kinds of motion.**
  - Ambient motion is decoration and claims nothing: the slow rings and sweep, the drifting grid, a scan line, and panels arriving when the screen opens.
  - Motion that signals work runs only for real, current runs in the database: the rings speed up, a beam runs from the core to the working agent, and that agent ripples.
  - No numbers, events or progress are invented. The event stream is the real audit log.
  - All motion stops for anyone whose device asks for less motion.
- **On a phone** the core comes first, then the panels in one column.

## Consequences

- The "no animated visuals" rule now reads: decoration may move gently, but anything that suggests work must be real.
- The core is for sight only. Screen readers get the same facts from the sentence under the greeting and from the panels.
- Voice and sounds are the next step (ADR to follow).
