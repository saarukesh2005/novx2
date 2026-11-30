// Talks to the NOVX2 helper (server/run.py). If the helper isn't running,
// the screen falls back to demo mode with sample games.
import { SAMPLE_GAMES } from "./games.js";

const DEMO_OPTIONS = {
  vibration: [
    { key: "off", label: "Off" }, { key: "soft", label: "Soft" }, { key: "normal", label: "Normal" },
    { key: "strong", label: "Strong" }, { key: "max", label: "Max" },
  ],
  presets: [
    { key: "original", label: "Original" },
    { key: "sharp", label: "Sharp" },
    { key: "best", label: "Best" },
    { key: "battery", label: "Battery saver" },
  ],
  mods: [
    { key: "widescreen", label: "Widescreen", help: "Fills your whole TV (16:9).", default: false },
    { key: "noInterlace", label: "Sharper picture", help: "Removes the shaky interlace effect.", default: false },
    { key: "smoothEdges", label: "Smooth edges", help: "Softens jaggy lines (FXAA).", default: false },
    { key: "crt", label: "Retro TV look", help: "Old CRT TV style picture.", default: false },
    { key: "colourBoost", label: "Colour boost", help: "Brighter, richer colours.", default: false },
    { key: "hdrLook", label: "HDR-style colours", help: "Punchier highlights, deeper shadows, richer colour.", default: false },
    { key: "texturePacks", label: "HD texture packs", help: "Uses texture packs you add.", default: false },
    { key: "cheats", label: "Cheats", help: "Uses cheat files you add.", default: false },
    { key: "fastBoot", label: "Fast boot", help: "Skips the start-up screen.", default: true },
    { key: "fastForward", label: "Fast-forward speed", help: "How fast fast-forward runs.", default: 2, choices: [1.5, 2, 3, 4] },
  ],
};

function demoState() {
  const defaults = Object.fromEntries(DEMO_OPTIONS.mods.map((m) => [m.key, m.default]));
  return {
    demo: true,
    platform: "demo",
    settings: { setupDone: true, defaultPreset: "sharp", achievements: false, cloudSaves: false, onlinePlay: false, coversEnabled: true, fullscreen: true },
    emulator: { found: false, kind: "none", path: "" },
    bios: [],
    options: DEMO_OPTIONS,
    games: SAMPLE_GAMES.map((g) => ({
      ...g,
      serial: null,
      cover: null,
      options: { preset: null, ...defaults },
      playSeconds: g.hours * 3600,
      lastPlayed: null,
    })),
    status: { running: false },
  };
}

async function request(path, body) {
  const init = body === undefined
    ? { method: "GET" }
    : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  let res;
  try {
    res = await fetch(path, init);
  } catch (err) {
    throw new Error("NOVX2 helper is not running.");
  }
  let data = null;
  try {
    data = await res.json();
  } catch {
    data = null;
  }
  if (!res.ok || !data || data.ok === false) {
    throw new Error(data?.error || `Request failed (${res.status})`);
  }
  return data;
}

export async function loadState() {
  try {
    const data = await request("/api/state");
    return { ...data, demo: false };
  } catch {
    return demoState();
  }
}

export const api = {
  saveSettings: (changes) => request("/api/settings", changes),
  saveGameOptions: (id, options) => request(`/api/games/${encodeURIComponent(id)}/options`, options),
  launch: (id) => request(`/api/games/${encodeURIComponent(id)}/launch`, {}),
  status: () => request("/api/status"),
  scan: () => request("/api/scan", {}),
  pick: (kind) => request("/api/pick", { kind }),
  installEmulator: () => request("/api/install-emulator", {}),
  installStatus: () => request("/api/install-status"),
  gameMods: (id) => request(`/api/games/${encodeURIComponent(id)}/mods`),
};
