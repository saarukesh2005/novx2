// Builds the rows shown in the game options and settings panels.

function presetChoices(data, withDefault) {
  const list = data.options.presets.map((p) => ({ value: p.key, label: p.label }));
  if (!withDefault) return list;
  const def = list.find((p) => p.value === data.settings.defaultPreset)?.label ?? "Sharp";
  return [{ value: null, label: `Default (${def})` }, ...list];
}

/** Rows for one game's options panel. */
export function gameRows(game, data) {
  const picked = game.options.mods?.length ?? 0;
  const rows = [
    {
      type: "action", key: "modsCheats", label: "🧩 Mods & cheats",
      help: "Pick widescreen, 60 FPS, money, health and more. Press OK and they switch on when you play.",
      detail: picked ? `${picked} on ›` : "Choose ›",
    },
    {
      type: "choice", key: "preset", label: "Look", help: "How sharp the game looks. Higher needs a faster computer.",
      choices: presetChoices(data, true), value: game.options.preset ?? null,
    },
  ];
  data.options.mods.forEach((mod) => {
    if (mod.choices) {
      rows.push({
        type: "choice", key: mod.key, label: mod.label, help: mod.help,
        choices: mod.choices.map((c) => ({ value: c, label: `${c}×` })),
        value: game.options[mod.key] ?? mod.default,
      });
    } else {
      rows.push({ type: "toggle", key: mod.key, label: mod.label, help: mod.help, value: Boolean(game.options[mod.key] ?? mod.default) });
    }
  });
  return rows;
}

const KIND_ICON = { mod: "✨", cheat: "🎯" };

/** Rows for the Mods & Cheats panel. `selected` is a Set of group names. */
export function modRows(result, selected) {
  const rows = [{
    type: "action", key: "apply", label: "✓ OK, use these",
    help: selected.size ? `${selected.size} picked. They switch on next time you press Play.` : "Nothing picked: the game runs normally.",
    detail: "",
  }];
  (result.groups ?? []).forEach((g) => {
    const parts = [g.description, g.sourceLabel].filter(Boolean);
    rows.push({
      type: "toggle", key: `mod:${g.name}`, label: `${KIND_ICON[g.kind] ?? "🧩"} ${g.label}`,
      help: parts.join(" · "), value: selected.has(g.name),
    });
  });
  if (!result.groups?.length) {
    rows.push({ type: "action", key: "none", label: "Nothing found", help: result.note || "No mods or cheats for this game yet.", detail: "" });
  }
  return rows;
}

function shortPath(path) {
  if (!path) return "Not set";
  const parts = path.split(/[\\/]/).filter(Boolean);
  return parts.slice(-2).join("/") || path;
}

/** Rows for the Settings panel. */
export function settingsRows(data) {
  const s = data.settings;
  const emu = data.emulator ?? {};
  const biosCount = data.bios?.length ?? 0;
  return [
    { type: "choice", key: "defaultPreset", label: "Default look", help: "Used for games you haven’t changed.", choices: presetChoices(data, false), value: s.defaultPreset },
    {
      type: "choice", key: "vibration", label: "Vibration",
      help: "How hard the controller rumbles in games. Strong and Max boost the deep motor most, for a punchy feel.",
      choices: (data.options.vibration ?? []).map((v) => ({ value: v.key, label: v.label })), value: s.vibration ?? "normal",
    },
    { type: "toggle", key: "menuVibration", label: "Menu vibration", help: "A light tick when you move in NOVX2 and a bump when you press Play.", value: s.menuVibration !== false },
    {
      type: "choice", key: "confirmButton", label: "OK button in NOVX2",
      help: "Bottom = PlayStation style (✕ is OK). Right = Nintendo style (A is OK). Games always use the PS2 layout.",
      choices: [{ value: "bottom", label: "Bottom (✕)" }, { value: "right", label: "Right (A)" }], value: s.confirmButton ?? "bottom",
    },
    { type: "toggle", key: "achievements", label: "Achievements", help: "Earn trophies with RetroAchievements. Sign in once inside the emulator’s settings.", value: Boolean(s.achievements) },
    { type: "toggle", key: "cloudSaves", label: "Cloud saves", help: "Keep memory cards and save states in a cloud folder (iCloud Drive, Google Drive).", value: Boolean(s.cloudSaves) },
    { type: "action", key: "pickCloud", label: "Cloud folder", help: "Where cloud saves go.", detail: shortPath(s.cloudDir) },
    { type: "toggle", key: "onlinePlay", label: "Online play (beta)", help: "Uses fan-run servers for games whose online mode was shut down. Some games also need patches.", value: Boolean(s.onlinePlay) },
    { type: "toggle", key: "coversEnabled", label: "Game covers", help: "Download box art automatically.", value: Boolean(s.coversEnabled) },
    { type: "toggle", key: "fullscreen", label: "Full screen", help: "Start games in full screen.", value: Boolean(s.fullscreen) },
    { type: "action", key: "pickEmulator", label: "Emulator", help: emu.found ? "ARMSX2 or PCSX2 app." : "Not found. Install ARMSX2 (Mac) or PCSX2 (Windows).", detail: emu.found ? shortPath(emu.path) : "Choose…" },
    { type: "action", key: "pickBios", label: "BIOS folder", help: biosCount ? `${biosCount} BIOS file${biosCount === 1 ? "" : "s"} found` : "BIOS dumped from your own console.", detail: shortPath(s.biosDir) },
    { type: "action", key: "pickGames", label: "Games folder", help: `${data.games.length} games`, detail: shortPath(s.gamesDir) },
    { type: "action", key: "rescan", label: "Scan for games again", help: "Use after adding new games." },
    { type: "action", key: "setup", label: "Run setup again", help: "The 3-step welcome guide." },
  ];
}
