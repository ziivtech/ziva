/**
 * ZIVA's sounds, made in the browser with the Web Audio API: original tones, no audio files.
 * The audio context is created on the user's first touch, as browsers require.
 */

let context: AudioContext | null = null;

function audio(): AudioContext | null {
  if (typeof window === "undefined" || !("AudioContext" in window)) return null;
  context ??= new AudioContext();
  if (context.state === "suspended") void context.resume();
  return context;
}

type Tone = { frequency: number; start: number; length: number; volume: number; type: OscillatorType; slideTo?: number };

function play(tones: Tone[]): void {
  const ctx = audio();
  if (!ctx) return;
  const now = ctx.currentTime;
  for (const tone of tones) {
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = tone.type;
    oscillator.frequency.setValueAtTime(tone.frequency, now + tone.start);
    if (tone.slideTo) oscillator.frequency.exponentialRampToValueAtTime(tone.slideTo, now + tone.start + tone.length);
    // A quick rise and a long fall, so tones chime rather than beep.
    gain.gain.setValueAtTime(0.0001, now + tone.start);
    gain.gain.exponentialRampToValueAtTime(tone.volume, now + tone.start + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, now + tone.start + tone.length);
    oscillator.connect(gain).connect(ctx.destination);
    oscillator.start(now + tone.start);
    oscillator.stop(now + tone.start + tone.length + 0.05);
  }
}

/** Waking: a low swell under three rising notes. */
export function playWake(): void {
  play([
    { frequency: 70, slideTo: 140, start: 0, length: 0.9, volume: 0.12, type: "sine" },
    { frequency: 440, start: 0.1, length: 0.5, volume: 0.06, type: "triangle" },
    { frequency: 659.25, start: 0.22, length: 0.55, volume: 0.06, type: "triangle" },
    { frequency: 880, start: 0.34, length: 0.9, volume: 0.07, type: "sine" },
    { frequency: 1318.5, start: 0.34, length: 0.6, volume: 0.02, type: "sine" },
  ]);
}

/** Something new happened: one soft, high note. */
export function playPing(): void {
  play([
    { frequency: 987.77, start: 0, length: 0.35, volume: 0.05, type: "sine" },
    { frequency: 1479.98, start: 0.06, length: 0.3, volume: 0.02, type: "sine" },
  ]);
}
