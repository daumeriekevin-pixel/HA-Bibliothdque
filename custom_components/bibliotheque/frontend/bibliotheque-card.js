/* Carte « Bibliothèque » : mur d'affiches alimenté par l'intégration. */
const CARD_VERSION = "0.2.1";

const STYLE = `
  :host { display: block; }
  ha-card { padding: 12px; overflow: hidden; }
  .header { display: flex; align-items: baseline; justify-content: space-between;
    gap: 8px; padding: 4px 4px 12px; }
  .title { font-size: var(--ha-card-header-font-size, 20px); font-weight: 500;
    color: var(--ha-card-header-color, var(--primary-text-color)); }
  .count { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; }
  .grid { display: grid; gap: 10px;
    grid-template-columns: repeat(auto-fill, minmax(var(--poster-width, 130px), 1fr)); }
  .item { min-width: 0; }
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
  .episodes { position: absolute; bottom: 6px; right: 6px; padding: 2px 7px;
    border-radius: 10px; font-size: 11px; background: rgba(0,0,0,.65); color: #fff; }
  .caption { padding: 6px 2px 0; font-size: 12.5px; line-height: 1.3;
    color: var(--primary-text-color); white-space: nowrap; overflow: hidden;
    text-overflow: ellipsis; }
  .caption .year { color: var(--secondary-text-color); }
  .empty { padding: 24px 8px; text-align: center; color: var(--secondary-text-color); }
`;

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

class BibliothequeCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._libraries = null;
    this._config = {};
  }

  static getStubConfig() {
    return { title: "Films", sort: "recent" };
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
        { name: "max", selector: { number: { min: 1, max: 2000, mode: "box" } } },
        { name: "poster_width", selector: { number: { min: 70, max: 300, mode: "box", unit_of_measurement: "px" } } },
        { name: "new_days", selector: { number: { min: 0, max: 365, mode: "box", unit_of_measurement: "j" } } },
        { name: "show_titles", selector: { boolean: {} } },
      ],
      computeLabel: (schema) =>
        ({
          title: "Titre de la carte",
          library: "Bibliothèque (vide = toutes)",
          sort: "Tri",
          max: "Nombre maximum d'affiches",
          poster_width: "Largeur minimale d'une affiche",
          new_days: "Badge « Nouveau » pendant",
          show_titles: "Afficher les titres sous les affiches",
        })[schema.name],
    };
  }

  setConfig(config) {
    this._config = { sort: "recent", show_titles: true, new_days: 7, poster_width: 130, ...config };
    this._render();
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
        this._render();
      },
      { type: "bibliotheque/subscribe" }
    );
    this._unsub.catch((err) => {
      this._unsub = null;
      this._error = (err && err.message) || "Intégration Bibliothèque indisponible";
      this._render();
    });
  }

  _items() {
    const wanted = (this._config.library || "").trim().toLowerCase();
    let items = [];
    for (const lib of this._libraries || []) {
      if (wanted && lib.name.toLowerCase() !== wanted && lib.entry_id !== this._config.library) continue;
      items = items.concat(lib.items);
    }
    if (this._config.sort === "title") {
      items.sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: "base", numeric: true }));
    } else {
      items.sort((a, b) => b.added - a.added);
    }
    const total = items.length;
    const max = Number(this._config.max);
    if (max > 0) items = items.slice(0, max);
    return { items, total };
  }

  _render() {
    const root = this.shadowRoot;
    root.replaceChildren();
    root.appendChild(el("style", null, STYLE));
    const card = el("ha-card");
    root.appendChild(card);

    const { items, total } = this._items();
    if (this._config.title || total) {
      const header = el("div", "header");
      header.appendChild(el("div", "title", this._config.title || ""));
      if (this._libraries) header.appendChild(el("div", "count", `${total} titre${total > 1 ? "s" : ""}`));
      card.appendChild(header);
    }

    if (this._error) return card.appendChild(el("div", "empty", this._error));
    if (!this._libraries) return card.appendChild(el("div", "empty", "Chargement…"));
    if (!this._libraries.length)
      return card.appendChild(el("div", "empty", "Aucune bibliothèque configurée. Ajoutez l'intégration « Bibliothèque » dans Paramètres → Appareils et services."));
    if (!items.length) return card.appendChild(el("div", "empty", "Aucun titre trouvé dans ce dossier."));

    const grid = el("div", "grid");
    grid.style.setProperty("--poster-width", `${Number(this._config.poster_width) || 130}px`);
    const newLimit = Date.now() / 1000 - (Number(this._config.new_days) || 0) * 86400;
    for (const item of items) {
      const cell = el("div", "item");
      cell.title = item.year ? `${item.title} (${item.year})` : item.title;
      const poster = el("div", "poster");
      const placeholder = () => {
        const box = el("div", "placeholder");
        const h = hue(item.title);
        box.style.background = `linear-gradient(160deg, hsl(${h} 45% 34%), hsl(${(h + 40) % 360} 50% 18%))`;
        box.appendChild(el("div", "name", item.title));
        if (item.year) box.appendChild(el("div", "year", String(item.year)));
        return box;
      };
      if (item.poster) {
        const img = el("img");
        img.loading = "lazy";
        img.alt = item.title;
        img.src = this._hass && this._hass.hassUrl ? this._hass.hassUrl(item.poster) : item.poster;
        img.onerror = () => img.replaceWith(placeholder());
        poster.appendChild(img);
      } else {
        poster.appendChild(placeholder());
      }
      if (Number(this._config.new_days) > 0 && item.added >= newLimit) poster.appendChild(el("div", "badge", "Nouveau"));
      if (item.episodes > 1) poster.appendChild(el("div", "episodes", `${item.episodes} ép.`));
      cell.appendChild(poster);
      if (this._config.show_titles && item.poster) {
        const caption = el("div", "caption", item.title);
        if (item.year) caption.appendChild(el("span", "year", ` (${item.year})`));
        cell.appendChild(caption);
      }
      grid.appendChild(cell);
    }
    card.appendChild(grid);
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
