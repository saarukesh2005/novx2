// Turns keyboard and game controller presses into simple actions:
// "left", "right", "up", "down", "confirm", "back", "menu".

const KEY_MAP = Object.freeze({
  ArrowLeft: "left",
  ArrowRight: "right",
  ArrowUp: "up",
  ArrowDown: "down",
  Enter: "confirm",
  " ": "confirm",
  Escape: "back",
  Backspace: "back",
  m: "menu",
  s: "settings",
});

// Standard gamepad layout (Xbox / PlayStation / most USB pads).
const PAD_BUTTONS = Object.freeze({
  0: "confirm", // bottom face button
  1: "back", // right face button
  3: "menu", // top face button (Triangle / Y)
  8: "settings", // select / share / view
  9: "menu", // start / options
  12: "up",
  13: "down",
  14: "left",
  15: "right",
});

const STICK_DEADZONE = 0.5;
const REPEAT_DELAY_MS = 380;
const REPEAT_RATE_MS = 110;

/**
 * @param {(action: string) => void} onAction
 * @param {(id: string, isConnected: boolean) => void} onPadChange
 * @returns {{ setConfirmButton: (where: "bottom" | "right") => void }}
 */
export function createInput(onAction, onPadChange) {
  const held = new Map(); // action -> { since, last }
  let swapFaceButtons = false; // "right" = Nintendo style: right button confirms, bottom goes back

  function handleKey(event) {
    const action = KEY_MAP[event.key];
    if (!action) return;
    event.preventDefault();
    onAction(action);
  }

  function stickActions(pad) {
    const [x = 0, y = 0] = pad.axes;
    const out = [];
    if (x < -STICK_DEADZONE) out.push("left");
    if (x > STICK_DEADZONE) out.push("right");
    if (y < -STICK_DEADZONE) out.push("up");
    if (y > STICK_DEADZONE) out.push("down");
    return out;
  }

  function pressedActions(pad) {
    const out = new Set(stickActions(pad));
    pad.buttons.forEach((btn, i) => {
      if (!btn.pressed) return;
      const index = swapFaceButtons && (i === 0 || i === 1) ? 1 - i : i;
      if (PAD_BUTTONS[index]) out.add(PAD_BUTTONS[index]);
    });
    return out;
  }

  function poll(now) {
    const pads = navigator.getGamepads ? Array.from(navigator.getGamepads()).filter(Boolean) : [];
    const active = new Set();
    pads.forEach((pad) => pressedActions(pad).forEach((a) => active.add(a)));

    active.forEach((action) => {
      const state = held.get(action);
      if (!state) {
        held.set(action, { since: now, last: now });
        onAction(action);
        return;
      }
      const isRepeatable = ["left", "right", "up", "down"].includes(action);
      if (isRepeatable && now - state.since > REPEAT_DELAY_MS && now - state.last > REPEAT_RATE_MS) {
        held.set(action, { since: state.since, last: now });
        onAction(action);
      }
    });
    Array.from(held.keys()).forEach((a) => {
      if (!active.has(a)) held.delete(a);
    });
    requestAnimationFrame(poll);
  }

  window.addEventListener("keydown", handleKey);
  window.addEventListener("gamepadconnected", (e) => onPadChange(e.gamepad.id, true));
  window.addEventListener("gamepaddisconnected", (e) => onPadChange(e.gamepad.id, false));
  requestAnimationFrame(poll);

  return {
    setConfirmButton(where) {
      swapFaceButtons = where === "right";
    },
  };
}
