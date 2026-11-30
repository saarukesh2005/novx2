import { api, loadState } from "./api.js";
import { createHome, initials } from "./home.js";
import { createInput } from "./input.js";
import { createPanel } from "./panel.js";
import { gameRows, modRows, settingsRows } from "./rows.js";
import { feel } from "./haptics.js";
import { sound } from "./sound.js";
import { createWizard } from "./wizard.js";

const BOOT_MS = 1900;
const DEMO_LAUNCH_MS = 2600;
const STATUS_POLL_MS = 2000;
const TOAST_MS = 3800;

const $ = (id) => document.getElementById(id);
const els = {
  boot: $("boot"), home: $("home"), rail: $("rail"), hero: $("hero"), empty: $("empty"),
  heroMeta: $("heroMeta"), heroTitle: $("heroTitle"), heroStats: $("heroStats"),
  playBtn: $("playBtn"), moreBtn: $("moreBtn"), muteBtn: $("muteBtn"), clock: $("clock"),
  padStatus: $("padStatus"), padLabel: $("padLabel"), tabGames: $("tabGames"), tabSettings: $("tabSettings"),
  launch: $("launch"), launchCard: $("launchCard"), launchText: $("launchText"), launchSub: $("launchSub"),
  demoBadge: $("demoBadge"), toast: $("toast"),
  bgA: document.querySelector(".bg-a"), bgB: document.querySelector(".bg-b"),
};

let data = null; // state from the helper (or demo)
let input = null; // keyboard + controller reader
let ui = { index: 0, isBooted: false, isLaunching: false };
let pollTimer = 0;
let toastTimer = 0;

const setUi = (patch) => {
  ui = { ...ui, ...patch };
};
const games = () => data?.games ?? [];
const currentGame = () => games()[ui.index];

function toast(message) {
  els.toast.textContent = message;
  els.toast.classList.add("is-on");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => els.toast.classList.remove("is-on"), TOAST_MS);
}

const home = createHome(els, { onPick: (i) => (i === ui.index ? launch() : select(i)) });
const panel = createPanel($("panel"));
const wizard = createWizard($("wizard"), { getState: () => data, refresh, toast, sound });

async function refresh() {
  const keepId = currentGame()?.id;
  data = await loadState();
  const found = games().findIndex((g) => g.id === keepId);
  setUi({ index: found >= 0 ? found : Math.min(ui.index, Math.max(0, games().length - 1)) });
  home.render(games());
  home.select(games(), ui.index);
  els.demoBadge.hidden = !data.demo;
  input?.setConfirmButton(data.settings?.confirmButton ?? "bottom");
}

function select(index, { silent = false } = {}) {
  const next = Math.max(0, Math.min(games().length - 1, index));
  if (next === ui.index && !silent) return;
  setUi({ index: next });
  home.select(games(), next);
  if (!silent) {
    sound.move();
    feel("move", data?.settings);
  }
}

// ---------- launching ----------
function showLaunch(game, text) {
  els.launchCard.textContent = initials(game.title);
  els.launchText.textContent = text;
  els.launchSub.textContent = "";
  els.home.classList.add("is-launching");
  els.launch.classList.add("is-on");
}

function hideLaunch() {
  els.launch.classList.remove("is-on");
  els.home.classList.remove("is-launching");
  setUi({ isLaunching: false });
}

async function launch() {
  const game = currentGame();
  if (!game || ui.isLaunching || !ui.isBooted) return;
  setUi({ isLaunching: true });
  sound.select();
  feel("launch", data?.settings);
  els.playBtn.classList.add("is-pressed");
  window.setTimeout(() => els.playBtn.classList.remove("is-pressed"), 150);
  showLaunch(game, `Starting ${game.title}…`);

  if (data.demo) {
    window.setTimeout(hideLaunch, DEMO_LAUNCH_MS);
    return;
  }
  try {
    await api.launch(game.id);
    els.launchText.textContent = `Playing ${game.title}`;
    pollStatus();
  } catch (err) {
    hideLaunch();
    toast(err.message);
  }
}

function pollStatus() {
  window.clearTimeout(pollTimer);
  pollTimer = window.setTimeout(async () => {
    try {
      const status = await api.status();
      if (status.running) {
        const m = Math.floor(status.seconds / 60);
        const s = String(status.seconds % 60).padStart(2, "0");
        els.launchSub.textContent = `${m}:${s} · close the game to come back here`;
        pollStatus();
        return;
      }
      hideLaunch();
      if (status.lastError) toast(status.lastError);
      await refresh();
    } catch {
      hideLaunch();
    }
  }, STATUS_POLL_MS);
}

// ---------- panels ----------
function openGameOptions() {
  const game = currentGame();
  if (!game) return;
  sound.select();
  feel("select", data?.settings);
  els.home.classList.add("is-dimmed");
  panel.open({
    title: game.title,
    subtitle: "Options for this game",
    rows: gameRows(game, data),
    onChange: async (key, value) => {
      const latest = games().find((g) => g.id === game.id) ?? game;
      const options = { ...latest.options, [key]: value };
      data = { ...data, games: games().map((g) => (g.id === game.id ? { ...g, options } : g)) };
      if (data.demo) return;
      try {
        await api.saveGameOptions(game.id, { [key]: value });
      } catch (err) {
        toast(err.message);
      }
    },
    onAction: async (key) => {
      if (key === "modsCheats") await openModsPanel(game);
    },
    onClose: () => els.home.classList.remove("is-dimmed"),
  });
}

// ---------- mods & cheats ----------
async function openModsPanel(game) {
  const latest = games().find((g) => g.id === game.id) ?? game;
  let selected = new Set(latest.options.mods ?? []);
  let result = { groups: [], note: "Looking for mods and cheats…" };
  feel("select", data?.settings);
  const subtitle = [latest.title, latest.serial, latest.crc && `version ${latest.crc}`].filter(Boolean).join(" · ");

  const apply = async () => {
    const mods = [...selected];
    data = { ...data, games: games().map((g) => (g.id === game.id ? { ...g, options: { ...g.options, mods } } : g)) };
    if (!data.demo) {
      try {
        await api.saveGameOptions(game.id, { mods });
      } catch (err) {
        toast(err.message);
        return;
      }
    }
    sound.select();
    feel("launch", data?.settings);
    toast(mods.length ? `✓ ${mods.length} mod${mods.length === 1 ? "" : "s"} & cheat${mods.length === 1 ? "" : "s"} will be on when you play ${latest.title}` : "✓ All mods & cheats are off");
    panel.close();
  };

  panel.open({
    title: "Mods & Cheats",
    subtitle,
    rows: modRows(result, selected),
    onChange: (key, value) => {
      if (!key.startsWith("mod:")) return;
      const name = key.slice(4);
      selected = new Set(value ? [...selected, name] : [...selected].filter((n) => n !== name));
      panel.update(modRows(result, selected));
    },
    onAction: async (key) => {
      if (key === "apply") await apply();
    },
    onClose: () => els.home.classList.remove("is-dimmed"),
  });

  if (data.demo) {
    result = { groups: [], note: "Start NOVX2 normally to see mods & cheats for your games." };
  } else {
    try {
      result = await api.gameMods(game.id);
    } catch (err) {
      result = { groups: [], note: err.message };
    }
  }
  if (panel.isOpen) panel.update(modRows(result, selected));
}

function openSettings() {
  sound.select();
  feel("select", data?.settings);
  els.home.classList.add("is-dimmed");
  els.tabSettings.classList.add("is-active");
  els.tabGames.classList.remove("is-active");
  panel.open({
    title: "Settings",
    subtitle: data.demo ? "Demo mode: changes are not saved" : `NOVX2 ${data.version ?? ""}`,
    rows: settingsRows(data),
    onChange: (key, value) => {
      // Let people feel the new strength straight away.
      if (key === "vibration") feel("preview", data.settings, value);
      if (key === "confirmButton") input?.setConfirmButton(value);
      return saveSetting({ [key]: value });
    },
    onAction: settingsAction,
    onClose: () => {
      els.home.classList.remove("is-dimmed");
      els.tabSettings.classList.remove("is-active");
      els.tabGames.classList.add("is-active");
    },
  });
}

async function saveSetting(changes) {
  data = { ...data, settings: { ...data.settings, ...changes } };
  if (data.demo) return;
  try {
    const res = await api.saveSettings(changes);
    if (res.emulatorSettings === "open-emulator-once") {
      toast("Open the emulator once by itself, then NOVX2 can turn on achievements, cloud saves and online play.");
    }
    await refresh();
    panel.update(settingsRows(data));
  } catch (err) {
    toast(err.message);
  }
}

const PICK_KEYS = { pickEmulator: ["emulator", "emulatorPath"], pickBios: ["bios", "biosDir"], pickGames: ["games", "gamesDir"], pickCloud: ["cloud", "cloudDir"] };

async function settingsAction(key) {
  if (data.demo) {
    toast("Start NOVX2 with server/run.py to use this.");
    return;
  }
  try {
    if (PICK_KEYS[key]) {
      const [kind, setting] = PICK_KEYS[key];
      const { path } = await api.pick(kind);
      if (path) await saveSetting({ [setting]: path });
    } else if (key === "rescan") {
      const { count } = await api.scan();
      await refresh();
      panel.update(settingsRows(data));
      toast(`${count} game${count === 1 ? "" : "s"} found`);
    } else if (key === "setup") {
      panel.close();
      wizard.open(refresh);
    }
  } catch (err) {
    toast(err.message);
  }
}

// ---------- input ----------
function handleAction(action) {
  if (!ui.isBooted) return;
  if (wizard.handle(action)) return;
  if (panel.isOpen) {
    if (["up", "down", "left", "right"].includes(action)) {
      sound.move();
      feel("move", data?.settings);
    }
    if (action === "back" || action === "menu" || action === "settings") {
      sound.back();
      feel("back", data?.settings);
    }
    panel.handle(action === "settings" ? "back" : action);
    return;
  }
  if (ui.isLaunching) return;
  const moves = { left: -1, right: 1 };
  if (action in moves) select(ui.index + moves[action]);
  else if (action === "confirm") launch();
  else if (action === "menu" || action === "down") openGameOptions();
  else if (action === "settings" || action === "up") openSettings();
  else if (action === "back") {
    sound.back();
    feel("back", data?.settings);
  }
}

// Every controller is used with the PlayStation layout: bottom = ✕, right = ○, left = □, top = △.
function handlePad(id, isConnected) {
  els.padStatus.classList.toggle("is-on", isConnected);
  const anyPad = isConnected || (navigator.getGamepads && Array.from(navigator.getGamepads()).some(Boolean));
  document.body.classList.toggle("has-pad", Boolean(anyPad));
  const lower = id.toLowerCase();
  let name = "Controller";
  if (/dualsense|dualshock|054c/.test(lower)) name = "PlayStation controller";
  else if (/pro controller|057e/.test(lower)) name = "Switch Pro · PS layout";
  else if (/xbox|045e/.test(lower)) name = "Xbox · PS layout";
  else name = "Controller · PS layout";
  els.padLabel.textContent = isConnected ? name : "No controller";
}

function tickClock() {
  els.clock.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

async function init() {
  els.playBtn.addEventListener("click", launch);
  els.moreBtn.addEventListener("click", openGameOptions);
  els.tabSettings.addEventListener("click", openSettings);
  els.tabGames.addEventListener("click", () => panel.close());
  els.muteBtn.addEventListener("click", () => {
    sound.setMuted(!sound.muted);
    els.muteBtn.textContent = sound.muted ? "🔇" : "🔊";
    els.muteBtn.setAttribute("aria-label", sound.muted ? "Unmute sounds" : "Mute sounds");
  });
  window.addEventListener("resize", () => home.scrollTo(ui.index));
  input = createInput(handleAction, handlePad);
  tickClock();
  window.setInterval(tickClock, 10_000);

  await refresh();
  window.setTimeout(() => {
    els.boot.classList.add("is-done");
    els.home.classList.add("is-ready");
    setUi({ isBooted: true });
    if (!data.demo && !data.settings.setupDone) wizard.open(refresh);
    if (!data.demo && data.status?.running) {
      setUi({ isLaunching: true });
      showLaunch({ title: data.status.title }, `Playing ${data.status.title}`);
      pollStatus();
    }
  }, BOOT_MS);
}

init();
