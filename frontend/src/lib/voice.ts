/**
 * ZIVA's voice: the device's own speech synthesis, through the browser. Free, offline, and
 * nothing leaves the computer. Browsers only allow speech after the user has touched the page.
 */

// Natural-sounding voices first (Windows 11 and Edge name theirs "Natural" or "Online").
const PREFERRED = [/natural/i, /online/i, /google uk english/i, /google us english/i];

export function voiceAvailable(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && "SpeechSynthesisUtterance" in window;
}

function chooseVoice(): SpeechSynthesisVoice | null {
  const english = window.speechSynthesis.getVoices().filter((voice) => voice.lang.toLowerCase().startsWith("en"));
  for (const pattern of PREFERRED) {
    const found = english.find((voice) => pattern.test(voice.name) && voice.lang.toLowerCase() === "en-gb")
      ?? english.find((voice) => pattern.test(voice.name));
    if (found) return found;
  }
  return english.find((voice) => voice.lang.toLowerCase() === "en-gb") ?? english[0] ?? null;
}

type SpeakHandlers = { onStart?: () => void; onEnd?: () => void };

/**
 * Says each sentence in turn, replacing anything still being said. Sentences are queued one
 * by one because some browsers cut a long utterance off part way.
 */
export function speak(sentences: string[], { onStart, onEnd }: SpeakHandlers = {}): void {
  if (!voiceAvailable() || sentences.length === 0) return;
  const synth = window.speechSynthesis;
  synth.cancel();
  const voice = chooseVoice();
  sentences.forEach((sentence, index) => {
    const utterance = new SpeechSynthesisUtterance(sentence);
    if (voice) utterance.voice = voice;
    utterance.rate = 1;
    utterance.pitch = 0.95;
    if (index === 0) utterance.onstart = () => onStart?.();
    if (index === sentences.length - 1) {
      utterance.onend = () => onEnd?.();
      utterance.onerror = () => onEnd?.();
    }
    synth.speak(utterance);
  });
}

export function stopSpeaking(): void {
  if (voiceAvailable()) window.speechSynthesis.cancel();
}
