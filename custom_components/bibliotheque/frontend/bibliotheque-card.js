/* Carte « Bibliothèque » : mur d'affiches alimenté par l'intégration. */
const CARD_VERSION = "0.3.1";

const STYLE = `
  :host { display: block; }
  ha-card { padding: 12px; overflow: hidden; position: relative; }
  .header { display: flex; align-items: baseline; justify-content: space-between;
    gap: 8px; padding: 4px 4px 10px; }
  .title { font-size: var(--ha-card-header-font-size, 20px); font-weight: 500;
    color: var(--ha-card-header-color, var(--primary-text-color)); }
  .count { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; }
  .toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; padding: 0 2px 12px; }
  .tabs { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { border: 1px solid var(--divider-color, #444); background: none; cursor: pointer;
    color: var(--primary-text-color); border-radius: 16px; padding: 6px 13px;
    font: inherit; font-size: 13px; line-height: 1.2; }
  .chip.on { background: var(--primary-color); border-color: var(--primary-color);
    color: var(--text-primary-color, #fff); }
  .search { flex: 1 1 150px; min-width: 120px; box-sizing: border-box;
    border: 1px solid var(--divider-color, #444); border-radius: 16px; padding: 7px 13px;
    font: inherit; font-size: 14px; color: var(--primary-text-color);
    background: var(--secondary-background-color); outline: none; }
  .search:focus { border-color: var(--primary-color); }
  .grid { display: grid; gap: 10px;
    grid-template-columns: repeat(auto-fill, minmax(var(--poster-width, 130px), 1fr)); }
  .item { min-width: 0; cursor: pointer; }
  /* Bande horizontale : une seule ligne, que l'on fait défiler au doigt. */
  .grid.row { display: flex; overflow-x: auto; overflow-y: hidden; padding-bottom: 8px;
    scroll-snap-type: x proximity; -webkit-overflow-scrolling: touch;
    scrollbar-width: thin; overscroll-behavior-x: contain; }
  .grid.row .item { flex: 0 0 var(--poster-width, 130px); scroll-snap-align: start; }
  .grid.row .more-cell { flex: 0 0 auto; display: flex; align-items: center; padding: 0 6px; }
  .poster { position: relative; aspect-ratio: 2 / 3; border-radius: 8px; overflow: hidden;
    background: var(--secondary-background-color); box-shadow: 0 1px 4px rgba(0,0,0,.3); }
  .poster img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .placeholder { position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 6px; padding: 10px;
    text-align: center; color: #fff; }
  .placeholder .name { font-size: 14px; font-weight: 600; line-height: 1.25;
    overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 5;
    -webkit-box-orient: vertical; overflow: hidden; }
  .placeholder .year { font-size: 12px; opacity: .8; }
  .badge { position: absolute; top: 6px; left: 6px; padding: 2px 7px; border-radius: 10px;
    font-size: 10px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase;
    background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .seen { position: absolute; top: 6px; right: 6px; width: 20px; height: 20px;
    border-radius: 50%; background: rgba(0,0,0,.7); color: #7ddc8a; font-size: 13px;
    font-weight: 700; display: flex; align-items: center; justify-content: center; }
  .episodes { position: absolute; bottom: 6px; right: 6px; padding: 2px 7px;
    border-radius: 10px; font-size: 11px; background: rgba(0,0,0,.65); color: #fff; }
  .caption { padding: 6px 2px 0; font-size: 12.5px; line-height: 1.3;
    color: var(--primary-text-color); white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }
  .caption .year { color: var(--secondary-text-color); }
  .empty { padding: 24px 8px; text-align: center; color: var(--secondary-text-color); }
  .more { display: block; margin: 14px auto 2px; }
  .overlay { position: fixed; inset: 0; z-index: 9; background: rgba(0,0,0,.72);
    display: flex; align-items: center; justify-content: center; padding: 16px; }
  .sheet { background: var(--card-background-color, #1c1c1c); color: var(--primary-text-color);
    border-radius: 14px; max-width: 640px; width: 100%; max-height: 90vh; overflow: auto;
    box-shadow: 0 8px 40px rgba(0,0,0,.6); padding: 18px; box-sizing: border-box; }
  .sheet .top { display: flex; gap: 16px; }
  .sheet .cover { flex: 0 0 34%; max-width: 180px; }
  .sheet .info { flex: 1; min-width: 0; }
  .sheet h2 { margin: 0 0 6px; font-size: 21px; font-weight: 600; line-height: 1.2;
    overflow-wrap: anywhere; }
  .sheet .meta { color: var(--secondary-text-color); font-size: 13.5px; line-height: 1.6; }
  .sheet .summary { margin: 14px 0 0; font-size: 14.5px; line-height: 1.5; white-space: pre-line; }
  .sheet .file { margin-top: 12px; font-size: 11.5px; color: var(--secondary-text-color);
    overflow-wrap: anywhere; }
  .sheet .actions { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px;
    align-items: center; }
  .btn { border: 0; border-radius: 18px; padding: 9px 18px; font: inherit; font-size: 14px;
    cursor: pointer; background: var(--secondary-background-color);
    color: var(--primary-text-color); }
  .btn.primary { background: var(--primary-color); color: var(--text-primary-color, #fff); }
  .btn[disabled] { opacity: .5; cursor: default; }
  .status { font-size: 13px; color: var(--secondary-text-color); flex-basis: 100%; }
`;

const PAGE = 120;

function hue(text) {
  let h = 0;
  for (let i = 0; i < text.length; i++) h = (h * 31 + text.charCodeAt(i)) % 360;
  return h;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function fold(text) {
  return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

class BibliothequeCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._libraries = null;
    this._config = {};
    this._tab = "";
    this._query = "";
    this._unseen = false;
    this._limit = PAGE;
  }

  static getStubConfig() {
    return { sort: "recent" };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "library", selector: { text: {} } },
        {
          name: "sort",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "recent", label: "Derniers ajouts d'abord" },
                { value: "title", label: "Ordre alphabétique" },
              ],
            },
          },
        },
        {
          name: "layout",
          selector: {
            select: {
              mode: "dropdown",
              options: [
                { value: "grid", label: "Grille" },
                { value: "row", label: "Bande horizontale défilante" },
              ],
            },
          },
        },
        { name: "max", selector: { number: { min: 1, max: 5000, mode: "box" } } },
        { name: "poster_width", selector: { number: { min: 70, max: 300, mode: "box", unit_of_measurement: "px" } } },
        { name: "new_days", selector: { number: { min: 0, max: 365, mode: "box", unit_of_measurement: "j" } } },
        { name: "show_titles", selector: { boolean: {} } },
        { name: "show_tabs", selector: { boolean: {} } },
        { name: "show_search", selector: { boolean: {} } },
        { name: "show_unseen", selector: { boolean: {} } },
        { name: "player", selector: { entity: { domain: "media_player", integration: "plex" } } },
        { name: "launcher", selector: { entity: { domain: "media_player" } } },
        { name: "launcher_source", selector: { text: {} } },
        { name: "scan_button", selector: { entity: { domain: "button", integration: "plex" } } },
      ],
      computeLabel: (schema) =>
        ({
          title: "Titre de la carte",
          library: "Bibliothèque (vide = toutes, avec onglets)",
          sort: "Tri",
          layout: "Présentation",
          show_unseen: "Afficher le bouton « Non vus »",
          max: "Nombre maximum d'affiches",
          poster_width: "Largeur minimale d'une affiche",
          new_days: "Badge « Nouveau » pendant",
          show_titles: "Afficher les titres sous les affiches",
          show_tabs: "Afficher les onglets des bibliothèques",
          show_search: "Afficher la recherche",
          player: "Lecteur Plex pour le bouton « Lire »",
          launcher: "Appareil à allumer si le lecteur Plex est fermé",
          launcher_source: "Application à ouvrir sur cet appareil",
          scan_button: "Bouton Plex « Scanner les clients »",
        })[schema.name],
    };
  }

  setConfig(config) {
    this._config = {
      sort: "recent", layout: "grid", show_titles: true, show_tabs: true,
      show_search: true, show_unseen: true,
      new_days: 7, poster_width: 130, launcher_source: "com.plexapp.android", ...config,
    };
    this._build();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._subscribe();
  }

  connectedCallback() {
    this._subscribe();
  }

  disconnectedCallback() {
    if (this._unsub) {
      this._unsub.then((unsub) => unsub()).catch(() => {});
      this._unsub = null;
    }
  }

  _subscribe() {
    if (this._unsub || !this._hass || !this.isConnected) return;
    this._unsub = this._hass.connection.subscribeMessage(
      (data) => {
        this._libraries = data.libraries || [];
        this._error = null;
        this._refresh();
      },
      { type: "bibliotheque/subscribe" }
    );
    this._unsub.catch((err) => {
      this._unsub = null;
      this._error = (err && err.message) || "Intégration Bibliothèque indisponible";
      this._refresh();
    });
  }

  /* Bibliothèques retenues par la configuration de la carte. */
  _shown() {
    const wanted = (this._config.library || "").trim().toLowerCase();
    return (this._libraries || []).filter(
      (lib) => !wanted || lib.name.toLowerCase() === wanted || lib.entry_id === this._config.library
    );
  }

  _items() {
    const libs = this._shown();
    let items = [];
    for (const lib of libs) {
      if (this._tab && lib.entry_id !== this._tab) continue;
      for (const item of lib.items) items.push({ ...item, entry_id: lib.entry_id });
    }
    const query = fold(this._query.trim());
    if (query) items = items.filter((item) => fold(item.title).includes(query));
    if (this._unseen) items = items.filter((item) => item.watched === false);
    if (this._config.sort === "title") {
      items.sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: "base", numeric: true }));
    } else {
      items.sort((a, b) => b.added - a.added);
    }
    const max = Number(this._config.max);
    if (max > 0) items = items.slice(0, max);
    return items;
  }

  /* Structure fixe : construite une fois, pour que la recherche garde le focus. */
  _build() {
    const root = this.shadowRoot;
    root.replaceChildren();
    root.appendChild(el("style", null, STYLE));
    const card = el("ha-card");
    root.appendChild(card);

    this._header = el("div", "header");
    this._titleEl = el("div", "title", this._config.title || "");
    this._countEl = el("div", "count");
    this._header.append(this._titleEl, this._countEl);

    this._toolbar = el("div", "toolbar");
    this._tabsEl = el("div", "tabs");
    this._searchEl = el("input", "search");
    this._searchEl.type = "search";
    this._searchEl.placeholder = "Rechercher un titre…";
    this._searchEl.value = this._query;
    this._searchEl.addEventListener("input", () => {
      this._query = this._searchEl.value;
      this._limit = PAGE;
      this._renderGrid();
    });
    this._unseenEl = el("button", "chip", "Non vus");
    this._unseenEl.addEventListener("click", () => {
      this._unseen = !this._unseen;
      this._limit = PAGE;
      this._refresh();
    });
    this._toolbar.append(this._tabsEl, this._searchEl, this._unseenEl);

    this._body = el("div");
    card.append(this._header, this._toolbar, this._body);
    this._card = card;
    this._refresh();
  }

  _refresh() {
    if (!this._body) return;
    const libs = this._shown();
    if (this._tab && !libs.some((lib) => lib.entry_id === this._tab)) this._tab = "";

    const ready = !this._error && this._libraries && libs.length > 0;
    this._toolbar.style.display = ready ? "" : "none";

    this._tabsEl.replaceChildren();
    const tabs = this._config.show_tabs && libs.length > 1;
    this._tabsEl.style.display = tabs ? "" : "none";
    if (tabs) {
      const add = (id, label) => {
        const chip = el("button", "chip" + (this._tab === id ? " on" : ""), label);
        chip.addEventListener("click", () => {
          this._tab = id;
          this._limit = PAGE;
          this._refresh();
        });
        this._tabsEl.appendChild(chip);
      };
      add("", "Tout");
      for (const lib of libs) add(lib.entry_id, lib.name);
    }
    this._searchEl.style.display = this._config.show_search ? "" : "none";
    const known = libs.some((lib) => lib.items.some((item) => item.watched !== undefined));
    this._unseenEl.style.display = known && this._config.show_unseen ? "" : "none";
    if (!this._config.show_unseen) this._unseen = false;
    const shown = [tabs, this._config.show_search, known && this._config.show_unseen];
    if (ready && !shown.some(Boolean)) this._toolbar.style.display = "none";
    this._unseenEl.className = "chip" + (this._unseen ? " on" : "");
    this._renderGrid();
  }

  _message(text) {
    this._body.replaceChildren(el("div", "empty", text));
  }

  _renderGrid() {
    const libs = this._shown();
    this._header.style.display = this._config.title || this._libraries ? "" : "none";
    this._countEl.textContent = "";
    if (this._error) return this._message(this._error);
    if (!this._libraries) return this._message("Chargement…");
    if (!this._libraries.length)
      return this._message("Aucune bibliothèque configurée. Ajoutez l'intégration « Bibliothèque » dans Paramètres → Appareils et services.");
    if (!libs.length) return this._message(`Bibliothèque « ${this._config.library} » introuvable.`);

    const items = this._items();
    this._countEl.textContent = `${items.length} titre${items.length > 1 ? "s" : ""}`;
    if (!items.length) {
      if (libs.some((lib) => lib.ready === false)) return this._message("Analyse des dossiers en cours…");
      if (libs.some((lib) => lib.available === false)) return this._message("Dossier inaccessible : le NAS est-il allumé ?");
      return this._message(this._query || this._unseen ? "Aucun titre ne correspond." : "Aucun titre trouvé dans ce dossier.");
    }

    const row = this._config.layout === "row";
    const previous = row && this._body.querySelector(".grid.row");
    const scroll = previous ? previous.scrollLeft : 0;
    const grid = el("div", row ? "grid row" : "grid");
    grid.style.setProperty("--poster-width", `${Number(this._config.poster_width) || 130}px`);
    const newDays = Number(this._config.new_days) || 0;
    const newLimit = Date.now() / 1000 - newDays * 86400;
    for (const item of items.slice(0, this._limit)) {
      const cell = el("div", "item");
      cell.title = item.year ? `${item.title} (${item.year})` : item.title;
      cell.addEventListener("click", () => this._open(item));
      const poster = el("div", "poster");
      poster.appendChild(this._picture(item));
      if (newDays > 0 && item.added >= newLimit) poster.appendChild(el("div", "badge", "Nouveau"));
      if (item.watched) {
        const seen = el("div", "seen", "✓");
        seen.title = "Vu";
        poster.appendChild(seen);
      }
      if (item.episodes > 1) poster.appendChild(el("div", "episodes", `${item.episodes} ép.`));
      cell.appendChild(poster);
      if (this._config.show_titles && item.poster) {
        const caption = el("div", "caption", item.title);
        if (item.year) caption.appendChild(el("span", "year", ` (${item.year})`));
        cell.appendChild(caption);
      }
      grid.appendChild(cell);
    }
    this._body.replaceChildren(grid);
    if (items.length > this._limit) {
      const rest = items.length - this._limit;
      const more = el("button", row ? "btn" : "btn more", row ? `+ ${rest}` : `Afficher plus (${rest} restants)`);
      more.addEventListener("click", () => {
        this._limit += PAGE;
        this._renderGrid();
      });
      if (row) {
        const cell = el("div", "more-cell");
        cell.appendChild(more);
        grid.appendChild(cell);
      } else {
        this._body.appendChild(more);
      }
    }
    // Une mise à jour (nouveau scan) ne doit pas ramener la bande au début.
    if (scroll) grid.scrollLeft = scroll;
  }

  _picture(item) {
    const placeholder = () => {
      const box = el("div", "placeholder");
      const h = hue(item.title);
      box.style.background = `linear-gradient(160deg, hsl(${h} 45% 34%), hsl(${(h + 40) % 360} 50% 18%))`;
      box.appendChild(el("div", "name", item.title));
      if (item.year) box.appendChild(el("div", "year", String(item.year)));
      return box;
    };
    if (!item.poster) return placeholder();
    const img = el("img");
    img.loading = "lazy";
    img.alt = item.title;
    img.src = this._hass && this._hass.hassUrl ? this._hass.hassUrl(item.poster) : item.poster;
    img.onerror = () => img.replaceWith(placeholder());
    return img;
  }

  /* Fiche d'un titre. */
  async _open(item) {
    this._close();
    const overlay = el("div", "overlay");
    overlay.addEventListener("click", (ev) => {
      if (ev.target === overlay) this._close();
    });
    const sheet = el("div", "sheet");
    overlay.appendChild(sheet);
    this._overlay = overlay;
    this._card.appendChild(overlay);

    const top = el("div", "top");
    const cover = el("div", "cover");
    const poster = el("div", "poster");
    poster.appendChild(this._picture(item));
    cover.appendChild(poster);
    const info = el("div", "info");
    info.appendChild(el("h2", null, item.title));
    const meta = el("div", "meta", item.year ? String(item.year) : "");
    info.appendChild(meta);
    top.append(cover, info);
    const summary = el("div", "summary", "");
    const file = el("div", "file", "");
    const actions = el("div", "actions");
    const close = el("button", "btn", "Fermer");
    close.addEventListener("click", () => this._close());
    actions.appendChild(close);
    sheet.append(top, summary, file, actions);

    let detail;
    try {
      detail = await this._hass.callWS({ type: "bibliotheque/details", entry_id: item.entry_id, item_id: item.id });
    } catch (err) {
      summary.textContent = "Fiche indisponible.";
      return;
    }
    if (this._overlay !== overlay) return;

    const lines = [];
    const first = [];
    if (detail.year) first.push(String(detail.year));
    if (detail.minutes) first.push(detail.minutes >= 60 ? `${Math.floor(detail.minutes / 60)} h ${String(detail.minutes % 60).padStart(2, "0")}` : `${detail.minutes} min`);
    if (detail.episodes > 1) first.push(`${detail.episodes} épisodes`);
    if (detail.certificate) first.push(detail.certificate);
    if (first.length) lines.push(first.join(" · "));
    if (detail.rating) lines.push(`Note : ${String(detail.rating).replace(".", ",")} / 10`);
    if (detail.genres && detail.genres.length) lines.push(detail.genres.join(", "));
    if (detail.watched !== null && detail.watched !== undefined) lines.push(detail.watched ? "✓ Vu" : "Pas encore vu");
    lines.push(`${detail.library} · ajouté le ${new Date(detail.added * 1000).toLocaleDateString()}`);
    meta.replaceChildren(...lines.map((line) => el("div", null, line)));
    if (detail.plex_title && fold(detail.plex_title) !== fold(detail.title)) {
      info.querySelector("h2").textContent = detail.plex_title;
    }
    summary.textContent = detail.summary || (detail.plex_key ? "" : "Ce titre n'est pas connu de Plex : pas de résumé.");
    file.textContent = detail.file || "";

    if (detail.plex_key && this._config.player) {
      const state = this._hass.states[this._config.player];
      const name = (state && state.attributes.friendly_name) || this._config.player;
      const play = el("button", "btn primary", "▶ Lire");
      play.title = `Lire sur ${name}`;
      const status = el("div", "status", "");
      play.addEventListener("click", () => this._play(detail, play, status));
      actions.prepend(play);
      actions.appendChild(status);
    }
  }

  _close() {
    if (this._overlay) this._overlay.remove();
    this._overlay = null;
  }

  _available(entity) {
    const state = this._hass.states[entity];
    return !!state && state.state !== "unavailable" && state.state !== "unknown";
  }

  /* Lance la lecture dans Plex ; ouvre d'abord l'application si elle est fermée. */
  async _play(detail, button, status) {
    const { player, launcher, launcher_source: source, scan_button: scan } = this._config;
    button.disabled = true;
    try {
      if (!this._available(player)) {
        if (!launcher) throw new Error("Le lecteur Plex est fermé : ouvrez Plex sur l'appareil.");
        status.textContent = "Ouverture de Plex sur l'appareil…";
        await this._hass.callService("media_player", "turn_on", { entity_id: launcher }).catch(() => {});
        await sleep(1500);
        if (source) await this._hass.callService("media_player", "select_source", { entity_id: launcher, source });
        for (let i = 0; i < 12 && !this._available(player); i++) {
          await sleep(4000);
          if (scan) await this._hass.callService("button", "press", { entity_id: scan }).catch(() => {});
        }
        if (!this._available(player)) throw new Error("Plex ne s'est pas ouvert sur l'appareil.");
      }
      status.textContent = "Lancement…";
      await this._hass.callService("media_player", "play_media", {
        entity_id: player,
        media_content_type: detail.media_type === "show" ? "tvshow" : "movie",
        media_content_id: String(detail.plex_key),
      });
      status.textContent = "Lecture lancée.";
    } catch (err) {
      status.textContent = (err && err.message) || "Lecture impossible.";
    } finally {
      button.disabled = false;
    }
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6 };
  }
}

if (!customElements.get("bibliotheque-card")) {
  customElements.define("bibliotheque-card", BibliothequeCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "bibliotheque-card",
    name: "Bibliothèque",
    description: "Mur d'affiches de vos films et séries",
    preview: false,
  });
  console.info(`%c BIBLIOTHEQUE-CARD %c ${CARD_VERSION} `, "background:#3f51b5;color:#fff", "");
}
