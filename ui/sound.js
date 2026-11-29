// Small UI sounds made in code with the Web Audio API (no sound files needed).
// Browsers only allow audio after the first click or key press, so the
// audio context is created lazily on the first sound request.

const MOVE_FREQ = 880;
const SELECT_FREQS = [523.25, 659.25, 783.99];
const BACK_FREQ = 392;

let ctx = null;
let isMuted = false;

function getContext() {
  if (ctx) return ctx;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  try {
    ctx = new AudioCtx();
  } catch (err) {
    console.warn("UI sound disabled:", err);
    ctx = null;
  }
  return ctx;
}

function tone(freq, { delay = 0, length = 0.12, volume = 0.05, type = "sine" } = {}) {
  const audio = getContext();
  if (!audio || isMuted) return;
  if (audio.state === "suspended") audio.resume().catch(() => {});
  const start = audio.currentTime + delay;
  const osc = audio.createOscillator();
  const gain = audio.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, start);
  gain.gain.setValueAtTime(0, start);
  gain.gain.linearRampToValueAtTime(volume, start + 0.01);
  gain.gain.exponentialRampToValueAtTime(0.0001, start + length);
  osc.connect(gain).connect(audio.destination);
  osc.start(start);
  osc.stop(start + length + 0.02);
}

export const sound = {
  move() {
    tone(MOVE_FREQ, { length: 0.07, volume: 0.03, type: "triangle" });
  },
  select() {
    SELECT_FREQS.forEach((f, i) => tone(f, { delay: i * 0.06, length: 0.35, volume: 0.04 }));
  },
  back() {
    tone(BACK_FREQ, { length: 0.15, volume: 0.04, type: "triangle" });
  },
  setMuted(value) {
    isMuted = Boolean(value);
  },
  get muted() {
    return isMuted;
  },
};
