type VoiceConsoleProps = {
  awake: boolean;
  speaking: boolean;
  muted: boolean;
  caption: string | null;
  onToggleMute: () => void;
  onBrief: () => void;
};

const BARS = [0, 1, 2, 3, 4];

/**
 * ZIVA's voice controls and captions. Everything ZIVA says is also written here, so it can be
 * read with the sound off. The bars move only while ZIVA is speaking.
 */
export function VoiceConsole({ awake, speaking, muted, caption, onToggleMute, onBrief }: VoiceConsoleProps) {
  return (
    <section aria-label="ZIVA's voice" className="hud-panel hud-boot w-full rounded-xl p-3 lg:max-w-xl">
      <div className="flex flex-wrap items-center gap-3">
        <span aria-hidden className={`flex h-5 items-end gap-0.5 ${speaking ? "hud-speaking" : ""}`}>
          {BARS.map((bar) => (
            <span
              key={bar}
              className="hud-voice-bar w-1 rounded-sm bg-mint"
              style={{ height: speaking ? "100%" : "20%", animationDelay: `${bar * 110}ms` }}
            />
          ))}
        </span>
        <p role="status" className="hud-label mr-auto text-[10px] text-text/70">
          {!awake ? (
            <span className="hud-blink">Standing by · touch anywhere to wake</span>
          ) : speaking ? (
            "ZIVA speaking"
          ) : muted ? (
            "Awake · sound muted"
          ) : (
            "Awake"
          )}
        </p>
        <button
          type="button"
          data-voice-control
          onClick={onBrief}
          className="hud-label min-h-9 rounded-md border border-border/70 px-3 text-[10px] text-text/75 hover:border-mint hover:text-text"
        >
          Brief me
        </button>
        <button
          type="button"
          data-voice-control
          aria-pressed={muted}
          onClick={onToggleMute}
          className="hud-label min-h-9 rounded-md border border-border/70 px-3 text-[10px] text-text/75 hover:border-mint hover:text-text aria-pressed:border-mint aria-pressed:text-mint"
        >
          Mute
        </button>
      </div>
      {caption && (
        <p aria-live="polite" className="mt-2 border-l-2 border-mint/60 pl-3 text-sm text-text/85">
          <span className="hud-label mr-2 text-[10px] text-mint">ZIVA</span>
          {caption}
        </p>
      )}
    </section>
  );
}
