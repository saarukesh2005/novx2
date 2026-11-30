// Controller vibration for the NOVX2 menu (a light tick on move, a firm bump on Play).
// Uses the Gamepad "dual-rumble" effect: strong = big (low) motor, weak = small (high) motor.

/** How hard each NOVX2 vibration level feels in the menu (1 = full). */
const LEVEL_SCALE = Object.freeze({ off: 0, soft: 0.55, normal: 0.8, strong: 1, max: 1 });

/** Each step: wait `delay` ms, then rumble for `duration` ms. */
const PATTERNS = Object.freeze({
  move: [{ delay: 0, duration: 24, strong: 0.0, weak: 0.4 }],
  select: [{ delay: 0, duration: 55, strong: 0.5, weak: 0.45 }],
  back: [{ delay: 0, duration: 35, strong: 0.25, weak: 0.3 }],
  launch: [
    { delay: 0, duration: 80, strong: 0.85, weak: 0.5 },
    { delay: 130, duration: 170, strong: 1.0, weak: 0.65 },
  ],
  preview: [{ delay: 0, duration: 220, strong: 1.0, weak: 0.75 }],
});

const MOVE_GAP_MS = 45; // don't buzz on every repeat when a direction is held

let lastMove = 0;

function connectedPads() {
  if (!navigator.getGamepads) return [];
  return Array.from(navigator.getGamepads()).filter(Boolean);
}

function rumble(pad, step, scale) {
  const strong = Math.min(1, step.strong * scale);
  const weak = Math.min(1, step.weak * scale);
  const actuator = pad.vibrationActuator;
  if (actuator?.playEffect) {
    actuator
      .playEffect("dual-rumble", { startDelay: step.delay, duration: step.duration, strongMagnitude: strong, weakMagnitude: weak })
      .catch(() => {});
    return;
  }
  // Older API (some browsers): a single motor pulse.
  const legacy = pad.hapticActuators?.[0];
  if (legacy?.pulse) window.setTimeout(() => legacy.pulse(Math.max(strong, weak), step.duration), step.delay);
}

/**
 * @param {keyof typeof PATTERNS} kind
 * @param {{ vibration?: string, menuVibration?: boolean } | undefined} settings
 * @param {string} [levelOverride] use this level instead of the saved one (for previews)
 */
export function feel(kind, settings, levelOverride) {
  const level = levelOverride ?? settings?.vibration ?? "normal";
  const isPreview = kind === "preview";
  if (!isPreview && settings?.menuVibration === false) return;
  const scale = LEVEL_SCALE[level] ?? LEVEL_SCALE.normal;
  if (scale === 0) return;
  if (kind === "move") {
    const now = performance.now();
    if (now - lastMove < MOVE_GAP_MS) return;
    lastMove = now;
  }
  const pattern = PATTERNS[kind] ?? PATTERNS.select;
  // "Max" also makes the menu bumps a little longer so it feels heavier.
  const stretch = level === "max" ? 1.3 : 1;
  connectedPads().forEach((pad) =>
    pattern.forEach((step) => rumble(pad, { ...step, duration: Math.round(step.duration * stretch) }, scale)),
  );
}
