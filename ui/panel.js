// A side panel with rows you can move through with keyboard or controller.
// Row types: "choice" (left/right to change), "toggle" (press to flip), "action" (press to run).

/**
 * @typedef {{ type: "choice" | "toggle" | "action", key: string, label: string, help?: string,
 *   value?: unknown, choices?: { value: unknown, label: string }[], detail?: string }} Row
 */

export function createPanel(root) {
  let rows = /** @type {Row[]} */ ([]);
  let focus = 0;
  let handlers = { onChange: async () => {}, onAction: async () => {}, onClose: () => {} };
  let isOpen = false;

  const titleEl = root.querySelector(".panel-title");
  const subEl = root.querySelector(".panel-sub");
  const listEl = root.querySelector(".panel-list");

  function valueLabel(row) {
    if (row.type === "toggle") return row.value ? "On" : "Off";
    if (row.type === "choice") return row.choices.find((c) => c.value === row.value)?.label ?? "";
    return row.detail ?? "›";
  }

  function render() {
    const fragment = document.createDocumentFragment();
    rows.forEach((row, i) => {
      const li = document.createElement("li");
      li.className = `panel-row is-${row.type}`;
      li.classList.toggle("is-focus", i === focus);
      li.classList.toggle("is-on", row.type === "toggle" && Boolean(row.value));

      const text = document.createElement("div");
      text.className = "panel-text";
      const label = document.createElement("span");
      label.className = "panel-label";
      label.textContent = row.label;
      text.append(label);
      if (row.help) {
        const help = document.createElement("span");
        help.className = "panel-help";
        help.textContent = row.help;
        text.append(help);
      }

      const value = document.createElement("span");
      value.className = "panel-value";
      if (row.type === "toggle") {
        value.innerHTML = '<span class="switch"><span class="knob"></span></span>';
      } else if (row.type === "choice") {
        value.textContent = `‹ ${valueLabel(row)} ›`;
      } else {
        value.textContent = valueLabel(row);
      }

      li.append(text, value);
      li.addEventListener("click", () => {
        focus = i;
        activate(row.type === "choice" ? 1 : 0);
      });
      fragment.append(li);
    });
    listEl.replaceChildren(fragment);
    listEl.children[focus]?.scrollIntoView({ block: "nearest" });
  }

  async function activate(step) {
    const row = rows[focus];
    if (!row) return;
    if (row.type === "action") {
      await handlers.onAction(row.key);
      return;
    }
    let next = row.value;
    if (row.type === "toggle") next = !row.value;
    if (row.type === "choice") {
      const idx = row.choices.findIndex((c) => c.value === row.value);
      const len = row.choices.length;
      next = row.choices[(idx + (step || 1) + len) % len].value;
    }
    rows = rows.map((r, i) => (i === focus ? { ...r, value: next } : r));
    render();
    await handlers.onChange(row.key, next);
  }

  return {
    open({ title, subtitle = "", rows: newRows, ...callbacks }) {
      rows = newRows;
      focus = 0;
      handlers = { ...handlers, ...callbacks };
      titleEl.textContent = title;
      subEl.textContent = subtitle;
      render();
      root.classList.add("is-open");
      root.setAttribute("aria-hidden", "false");
      isOpen = true;
    },
    update(newRows) {
      rows = newRows;
      focus = Math.min(focus, rows.length - 1);
      render();
    },
    close() {
      if (!isOpen) return;
      root.classList.remove("is-open");
      root.setAttribute("aria-hidden", "true");
      isOpen = false;
      handlers.onClose();
    },
    get isOpen() {
      return isOpen;
    },
    /** @returns {boolean} true if the panel used the action */
    handle(action) {
      if (!isOpen) return false;
      if (action === "up") focus = Math.max(0, focus - 1);
      else if (action === "down") focus = Math.min(rows.length - 1, focus + 1);
      else if (action === "left" && rows[focus]?.type === "choice") activate(-1);
      else if (action === "right" && rows[focus]?.type === "choice") activate(1);
      else if (action === "confirm") activate(1);
      else if (action === "back" || action === "menu") this.close();
      else return true;
      if (["up", "down"].includes(action)) render();
      return true;
    },
  };
}
