// Draws the game row, background and game info on the home screen.

const HERO_SWAP_MS = 180;

/** @param {string} title */
export const initials = (title) =>
  title
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0])
    .join("")
    .toUpperCase();

/** @param {number} seconds */
export function formatPlayTime(seconds) {
  if (!seconds) return "Not played yet";
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  if (hours === 0) return `${Math.max(1, minutes)} min played`;
  return minutes ? `${hours} h ${minutes} min played` : `${hours} hours played`;
}

/** @param {number | null} unixSeconds */
export function formatLastPlayed(unixSeconds) {
  if (!unixSeconds) return "";
  const days = Math.floor((Date.now() / 1000 - unixSeconds) / 86400);
  if (days <= 0) return "Last played today";
  if (days === 1) return "Last played yesterday";
  return `Last played ${days} days ago`;
}

export function createHome(els, { onPick }) {
  let frontBg = "a";

  function tileFor(game, index) {
    const li = document.createElement("li");
    li.className = "tile";
    li.setAttribute("role", "option");
    li.dataset.index = String(index);
    li.style.setProperty("--t1", game.colors[0]);
    li.style.setProperty("--t2", game.colors[1]);

    const art = document.createElement("div");
    art.className = "tile-art";
    const label = document.createElement("span");
    label.className = "tile-initials";
    label.textContent = initials(game.title);
    art.append(label);

    if (game.cover) {
      const img = document.createElement("img");
      img.className = "tile-cover";
      img.alt = "";
      img.loading = "lazy";
      img.src = game.cover;
      img.addEventListener("load", () => li.classList.add("has-cover"));
      img.addEventListener("error", () => img.remove());
      art.append(img);
    }

    const name = document.createElement("span");
    name.className = "tile-name";
    name.textContent = game.title;

    li.append(art, name);
    li.addEventListener("click", () => onPick(index));
    return li;
  }

  function scrollTo(index) {
    const rootStyle = getComputedStyle(document.documentElement);
    const tile = parseFloat(rootStyle.getPropertyValue("--tile")) || 0;
    const gap = parseFloat(rootStyle.getPropertyValue("--gap")) || 0;
    els.rail.style.transform = `translateX(${-index * (tile + gap)}px)`;
  }

  function paintBackground(colors) {
    const [c1, c2] = colors;
    frontBg = frontBg === "a" ? "b" : "a";
    const incoming = frontBg === "a" ? els.bgA : els.bgB;
    const outgoing = frontBg === "a" ? els.bgB : els.bgA;
    incoming.style.setProperty("--layer-c1", c1);
    incoming.style.setProperty("--layer-c2", c2);
    incoming.style.opacity = "1";
    outgoing.style.opacity = "0";
    document.documentElement.style.setProperty("--c1", c1);
    document.documentElement.style.setProperty("--c2", c2);
  }

  function paintHero(game) {
    els.hero.classList.add("is-swapping");
    window.setTimeout(() => {
      const meta = [game.genre, game.year, game.serial, game.format?.toUpperCase()].filter(Boolean);
      els.heroMeta.textContent = meta.join(" · ");
      els.heroTitle.textContent = game.title;
      els.heroStats.textContent = [formatPlayTime(game.playSeconds), formatLastPlayed(game.lastPlayed)].filter(Boolean).join(" · ");
      els.hero.classList.remove("is-swapping");
    }, HERO_SWAP_MS);
  }

  return {
    render(games) {
      const fragment = document.createDocumentFragment();
      games.forEach((g, i) => fragment.append(tileFor(g, i)));
      els.rail.replaceChildren(fragment);
      const isEmpty = games.length === 0;
      els.hero.hidden = isEmpty;
      els.empty.hidden = !isEmpty;
    },
    select(games, index) {
      Array.from(els.rail.children).forEach((tile, i) => {
        tile.classList.toggle("is-active", i === index);
        tile.setAttribute("aria-selected", String(i === index));
      });
      const game = games[index];
      if (!game) return;
      paintBackground(game.colors);
      paintHero(game);
      requestAnimationFrame(() => scrollTo(index));
    },
    refreshHero(game) {
      if (game) paintHero(game);
    },
    scrollTo,
  };
}
