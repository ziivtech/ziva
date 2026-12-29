# 0018 ZIVA's voice, sounds and wake-up

Status: accepted, 2026-12-29. Brings voice output into Milestone 1, which had left voice out. Voice input is not part of it.

## Context

The CEO asked for sounds and a voice, and for the system to wake when they arrive and welcome them with updates. Browsers play no sound until the user has touched the page. The CEO chose to wake on the first touch, with the device's built-in voice, over a camera, a wake word or a paid voice service. They also asked that no cost appear on the home screen, and that ZIVA say its name as a word instead of spelling it.

## Decision

- **Presence.** The home screen stands by when it opens, after 10 minutes without activity, and after a minute or more in another tab. While standing by, the core dims and holds still. The first click, tap or key press wakes it, in that same event, where browsers allow sound.
- **The wake-up.** An original chime, made in the browser with the Web Audio API (no audio files), and a spoken briefing. The briefing covers who is working on what, what waits for a decision and the latest document, all from `GET /api/overview`. If the records have not arrived yet, ZIVA says it is reading them and gives the briefing when they do.
- **While awake,** ZIVA announces real changes with a soft tone: an agent starting a task, a document finished, a new plan waiting.
- **The voice** is the browser's speech synthesis, which uses the device's own voices. It prefers natural English voices. It is free and works offline, and nothing is sent anywhere. Names are spoken in ordinary case ("Ziva", "Ananse"), because voices spell out words written in capitals.
- **Captions.** Everything ZIVA says is also written on screen. **Mute** is remembered on the device, and **Brief me** repeats the briefing. Touching these buttons wakes ZIVA quietly.
- **No cost on the home screen.** The Spend panel, the per-agent monthly cost and spend in the briefing are gone. Costs stay on the Activity page and in each project's objectives, and budgets are still enforced in code.
- **Lighter drawing.** Panels no longer blur what is behind them, and standing by dims with opacity instead of a filter. Both had made the animated screen slow to draw.

## Consequences

- Sound needs one touch per visit. That is a browser rule, and the screen says "touch anywhere to wake".
- Voice quality depends on the device. Windows 11's natural voices sound best.
- Email and calendar updates in the briefing would need a connection to Google. That is a separate decision.
