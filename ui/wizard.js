// First-run setup: emulator + BIOS -> games folder -> controller.
import { api } from "./api.js";

const STEPS = ["bios", "games", "controller"];

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

export function createWizard(root, { getState, refresh, toast, sound }) {
  let step = 0;
  let focus = 0;
  let buttons = [];
  let isOpen = false;
  let onDone = () => {};
  let padSeen = false;

  const body = root.querySelector(".wizard-body");
  const dots = root.querySelector(".wizard-dots");

  async function pickAndSave(kind, key) {
    try {
      const { path } = await api.pick(kind);
      if (!path) return;
      await api.saveSettings({ [key]: path });
      await refresh();
      render();
    } catch (err) {
      toast(err.message);
    }
  }

  function button(label, onPress, primary = false) {
    const b = el("button", primary ? "w-btn is-primary" : "w-btn", label);
    b.type = "button";
    b.addEventListener("click", onPress);
    return b;
  }

  // ---------- one-click emulator install ----------
  let install = { state: "idle", percent: 0, message: "" };
  let installTimer = 0;
  const BUSY = ["checking", "downloading", "installing"];
  const INSTALL_POLL_MS = 900;

  async function pollInstall() {
    try {
      install = await api.installStatus();
    } catch (err) {
      install = { state: "error", message: err.message };
    }
    if (BUSY.includes(install.state)) {
      installTimer = window.setTimeout(pollInstall, INSTALL_POLL_MS);
    } else {
      await refresh();
      if (install.state === "done") sound.select();
    }
    if (isOpen) render();
  }

  async function startInstall() {
    try {
      install = await api.installEmulator();
      render();
      window.clearTimeout(installTimer);
      installTimer = window.setTimeout(pollInstall, INSTALL_POLL_MS);
    } catch (err) {
      toast(err.message);
    }
  }

  function emulatorName(state) {
    return state.platform === "windows" ? "PCSX2" : "ARMSX2";
  }

  function installLine() {
    if (BUSY.includes(install.state)) {
      const pct = install.state === "downloading" ? ` ${install.percent}%` : "";
      return [false, `${install.message}${pct}`];
    }
    if (install.state === "error") return [false, install.message];
    return null;
  }

  function stepBios(state) {
    const emu = state.emulator;
    const bios = state.bios;
    const name = emulatorName(state);
    const busy = BUSY.includes(install.state);
    const emuLine = emu.found
      ? [true, `Emulator found: ${emu.kind === "armsx2" ? "ARMSX2" : "PCSX2"}`]
      : installLine() ?? [false, `No emulator yet. Press “Install ${name} for me” and NOVX2 does the rest.`];
    const actions = emu.found
      ? [button("Change emulator", () => pickAndSave("emulator", "emulatorPath"))]
      : [
          button("I already have it", () => pickAndSave("emulator", "emulatorPath")),
          button(busy ? "Installing…" : `Install ${name} for me`, () => !busy && startInstall(), true),
        ];
    actions.push(button(bios.length ? "Change BIOS folder" : "Choose BIOS folder", () => pickAndSave("bios", "biosDir")));
    actions.push(button("Next", () => go(1), emu.found));
    return {
      title: "Let’s get you playing",
      text: "NOVX2 needs a PS2 emulator and the BIOS from your own console. If your emulator already has its BIOS set up, you can skip the BIOS.",
      checks: [
        emuLine,
        bios.length
          ? [true, `BIOS found: ${bios[0]}${bios.length > 1 ? ` (+${bios.length - 1})` : ""}`]
          : [false, "BIOS: choose the folder with the BIOS dumped from your own console."],
      ],
      actions,
    };
  }

  function stepGames(state) {
    const count = state.games.length;
    return {
      title: "Where are your games?",
      text: "Pick the folder with your game files (.iso, .chd, .cso, .bin). Covers are added automatically.",
      checks: [count ? [true, `${count} game${count === 1 ? "" : "s"} found`] : [false, "No games found yet."]],
      actions: [
        button("Back", () => go(-1)),
        button(count ? "Change games folder" : "Choose games folder", () => pickAndSave("games", "gamesDir")),
        button("Next", () => go(1), true),
      ],
    };
  }

  function stepController() {
    return {
      title: "Grab your controller",
      text: "Press any button on a PS4, PS5 or Xbox controller. You can also use the keyboard.",
      checks: [padSeen ? [true, "Controller connected!"] : [false, "Waiting for a controller… (optional)"]],
      actions: [button("Back", () => go(-1)), button("Finish", finish, true)],
    };
  }

  function render() {
    const state = getState();
    const view = [stepBios, stepGames, stepController][step](state);
    const card = el("div", "w-card");
    card.append(el("p", "w-step", `Step ${step + 1} of ${STEPS.length}`), el("h2", "w-title", view.title), el("p", "w-text", view.text));
    const list = el("ul", "w-checks");
    view.checks.forEach(([ok, text]) => list.append(el("li", ok ? "is-ok" : "is-todo", text)));
    const row = el("div", "w-actions");
    row.append(...view.actions);
    card.append(list, row);
    body.replaceChildren(card);

    buttons = view.actions;
    if (focus === Number.MAX_SAFE_INTEGER) {
      // Fresh step: highlight the main (white) button.
      const primary = buttons.findIndex((b) => b.classList.contains("is-primary"));
      focus = primary >= 0 ? primary : buttons.length - 1;
    }
    focus = Math.min(focus, buttons.length - 1);
    if (focus < 0) focus = buttons.length - 1;
    buttons.forEach((b, i) => b.classList.toggle("is-focus", i === focus));
    dots.replaceChildren(...STEPS.map((_, i) => el("span", i === step ? "dot is-on" : "dot")));
  }

  function go(delta) {
    step = Math.max(0, Math.min(STEPS.length - 1, step + delta));
    focus = Number.MAX_SAFE_INTEGER; // render() clamps this to the main (last) button
    render();
    sound.move();
  }

  async function finish() {
    try {
      await api.saveSettings({ setupDone: true });
    } catch (err) {
      toast(err.message);
    }
    sound.select();
    close();
    onDone();
  }

  function close() {
    isOpen = false;
    root.classList.remove("is-open");
    root.setAttribute("aria-hidden", "true");
  }

  window.addEventListener("gamepadconnected", () => {
    padSeen = true;
    if (isOpen) render();
  });

  return {
    open(done = () => {}) {
      onDone = done;
      step = 0;
      focus = Number.MAX_SAFE_INTEGER;
      isOpen = true;
      root.classList.add("is-open");
      root.setAttribute("aria-hidden", "false");
      render();
    },
    get isOpen() {
      return isOpen;
    },
    handle(action) {
      if (!isOpen) return false;
      if (action === "left" || action === "up") focus = Math.max(0, focus - 1);
      else if (action === "right" || action === "down") focus = Math.min(buttons.length - 1, focus + 1);
      else if (action === "confirm") buttons[focus]?.click();
      else if (action === "back" && step > 0) go(-1);
      if (action !== "confirm") {
        buttons.forEach((b, i) => b.classList.toggle("is-focus", i === focus));
        if (["left", "right", "up", "down"].includes(action)) sound.move();
      }
      if (!padSeen && navigator.getGamepads && Array.from(navigator.getGamepads()).some(Boolean)) {
        padSeen = true;
        render();
      }
      return true;
    },
  };
}
