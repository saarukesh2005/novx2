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

  function stepBios(state) {
    const emu = state.emulator;
    const bios = state.bios;
    return {
      title: "Let’s get you playing",
      text: "First, NOVX2 needs your emulator and the BIOS from your own PS2.",
      checks: [
        emu.found
          ? [true, `Emulator found: ${emu.kind === "armsx2" ? "ARMSX2" : "PCSX2"}`]
          : [false, "No emulator found yet. Install ARMSX2 (Mac) or PCSX2 (Windows), then choose it."],
        bios.length
          ? [true, `BIOS found: ${bios[0]}${bios.length > 1 ? ` (+${bios.length - 1})` : ""}`]
          : [false, "No BIOS yet. Choose the folder with the BIOS dumped from your own console."],
      ],
      actions: [
        button(emu.found ? "Change emulator" : "Choose emulator", () => pickAndSave("emulator", "emulatorPath")),
        button(bios.length ? "Change BIOS folder" : "Choose BIOS folder", () => pickAndSave("bios", "biosDir")),
        button("Next", () => go(1), true),
      ],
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
