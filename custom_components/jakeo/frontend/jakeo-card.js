/* Carte « Jakeo » : mur d'affiches alimenté par l'intégration. */
const CARD_VERSION = "0.13.1";

/* Valeurs des options absentes de la configuration, pour les cartes et pour leur éditeur. */
const CARD_DEFAULTS = {
  sort: "recent", layout: "grid", show_titles: true, show_tabs: true,
  show_search: true, show_unseen: true, show_sort: true,
  show_resume: true, show_random: true, show_player: true, show_refresh: true,
  new_days: 7, poster_width: 130, launcher_source: "com.plexapp.android",
};
const YT_DEFAULTS = {
  hero: true, max: 40, days: 30, video_width: 205, show_search: true, show_refresh: true, show_random: true,
  show_player: true, app: "com.amazon.firetv.youtube",
};

/* L'éditeur montre la valeur réelle des options qui n'ont pas été changées : directement pour
   les interrupteurs, nombres et textes ; en aide sous les listes, qui n'affichent pas de défaut. */
function withDefaults(form, defaults) {
  for (const field of form.schema) if (field.name in defaults) field.default = defaults[field.name];
  form.computeHelper = (field) => {
    const select = field.selector && field.selector.select;
    const option = select && select.options.find((item) => item.value === defaults[field.name]);
    return option ? `Sans choix : ${option.label}` : undefined;
  };
  return form;
}

/* Applis qui savent lire une vidéo YouTube sur la télé. */
const YT_APPS = [
  { value: "com.amazon.firetv.youtube", label: "YouTube (Fire TV)" },
  { value: "com.google.android.youtube.tv", label: "YouTube (Google TV / Android TV)" },
  { value: "org.smarttube.stable", label: "SmartTube" },
  { value: "org.smarttube.beta", label: "SmartTube (bêta)" },
  { value: "app.smarttube.fdroid", label: "SmartTube (F-Droid)" },
];

const STYLE = `
  /* Style « Aurore » : la carte garde ses propres couleurs, quel que soit le thème. */
  :host { display: block;
    --primary-text-color: #f6f4ff; --secondary-text-color: #d4cee8; --divider-color: #3a3744;
    --card-background-color: #0c0a14; --secondary-background-color: #1c1928;
    --primary-color: #6a4bff; --text-primary-color: #fff; --violet: #b08cff; --playing: #e5a00d; }
  ha-card { padding: 12px; overflow: hidden; position: relative; border: 0; border-radius: 28px;
    background: #05040a; color: var(--primary-text-color); }
  button:focus-visible, input:focus-visible, a:focus-visible { outline: 3px solid #fff; outline-offset: 2px; }
  .header { display: flex; align-items: baseline; justify-content: space-between;
    gap: 8px; padding: 4px 8px 12px; }
  .title { font-size: 24px; font-weight: 300; }
  .count { font-size: 14px; color: var(--secondary-text-color); white-space: nowrap; }
  .toolbar { padding-bottom: 14px; }
  .search { display: block; width: 100%; height: 44px; box-sizing: border-box; margin-bottom: 10px;
    border: 1px solid var(--divider-color); border-radius: 22px; padding: 0 16px 0 46px;
    font: inherit; font-size: 16px; color: var(--primary-text-color);
    background: #121018 url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='%23f6f4ff' stroke-width='1.8' stroke-linecap='round'%3E%3Ccircle cx='11' cy='11' r='7'/%3E%3Cpath d='m20 20-4-4'/%3E%3C/svg%3E") 16px center / 20px no-repeat; }
  .search::placeholder { color: var(--secondary-text-color); opacity: 1; }
  /* Les boutons restent sur une ligne, que l'on fait défiler quand la place manque. */
  .chips { display: flex; gap: 8px; overflow-x: auto; scrollbar-width: none; margin: 0 -12px;
    padding: 0 12px; overscroll-behavior-x: contain; }
  .chips::-webkit-scrollbar { display: none; }
  .chips .tabs { display: contents; }
  .chips .chip { flex: 1 0 auto; }
  .chip { display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    min-height: 44px; box-sizing: border-box; padding: 0 15px; border-radius: 22px; cursor: pointer;
    border: 1px solid var(--divider-color); background: #121018; color: var(--primary-text-color);
    font: inherit; font-size: 15px; font-weight: 500; line-height: 1.2; white-space: nowrap; }
  .chip.on { background: var(--primary-color); border-color: var(--primary-color); color: #fff; }
  .ico { width: 20px; height: 20px; flex: none; display: block; fill: none; stroke: currentColor;
    stroke-width: 1.8; stroke-linecap: round; stroke-linejoin: round; }
  /* Actualisation en cours : bouton inactif, icône qui tourne. */
  .chip.busy[disabled] { opacity: 1; border-color: var(--violet); background: #1d1733; }
  .chip.busy .ico { animation: turn 1s linear infinite; }
  @keyframes turn { to { transform: rotate(360deg); } }
  .ico.full { fill: currentColor; stroke: none; }
  /* Panneau : fond nuit et halos violets dans deux coins. */
  .panel { position: relative; overflow: hidden; isolation: isolate; box-sizing: border-box;
    --edge: 24px; padding: 20px var(--edge) 16px; border: 1px solid #2a2735; border-radius: 30px;
    background: radial-gradient(260px 260px at 90px 10px, rgb(106 75 255 / .55), rgb(163 107 255 / .2) 45%, transparent 70%),
      radial-gradient(210px 210px at calc(100% - 40px) calc(100% + 30px), rgb(163 107 255 / .28), transparent 68%), #0c0a14; }
  .panel + .panel { margin-top: 14px; }
  .narrow .panel { --edge: 18px; padding: 16px var(--edge) 12px; border-radius: 26px; }
  .section-head { display: flex; align-items: baseline; justify-content: space-between;
    gap: 12px; padding-bottom: 8px; }
  .section-title { font-size: 24px; font-weight: 300; line-height: 1.3; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; }
  .grid { display: grid; gap: 14px;
    grid-template-columns: repeat(auto-fill, minmax(var(--poster-width, 130px), 1fr)); }
  .item { min-width: 0; cursor: pointer; }
  /* Bande horizontale : une seule ligne, que l'on fait défiler au doigt. La marge intérieure
     laisse la place au cadre du titre en lecture. */
  .grid.row { display: flex; overflow-x: auto; overflow-y: hidden; padding: 9px 9px 6px;
    margin: 0 -9px; scroll-padding: 0 9px;
    scroll-snap-type: x proximity; -webkit-overflow-scrolling: touch;
    scrollbar-width: none; overscroll-behavior-x: contain; }
  .grid.row::-webkit-scrollbar { display: none; }
  .grid.row .item { flex: 0 0 var(--poster-width, 130px); scroll-snap-align: start; }
  .grid.row .more-cell { flex: 0 0 auto; display: flex; align-items: center; padding: 0 6px; }
  .poster { position: relative; aspect-ratio: 2 / 3; border-radius: 16px; overflow: hidden;
    background: var(--secondary-background-color); }
  .poster img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .placeholder { position: absolute; inset: 0; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 6px; padding: 10px;
    text-align: center; color: #fff; }
  .placeholder .name { font-size: 14px; font-weight: 600; line-height: 1.25;
    overflow-wrap: anywhere; display: -webkit-box; -webkit-line-clamp: 5;
    -webkit-box-orient: vertical; overflow: hidden; }
  .placeholder .year { font-size: 12px; opacity: .8; }
  .badge, .episodes, .left { position: absolute; top: 7px; left: 7px; padding: 3px 9px; border-radius: 11px;
    font-size: 12px; font-weight: 600; line-height: 1.3; white-space: nowrap; background: #0a0810; color: #fff; }
  .badge { background: var(--violet); color: #140b2e; }
  .badge ~ .episodes { top: auto; left: auto; bottom: 7px; right: 7px; }
  .seen { position: absolute; top: 7px; right: 7px; width: 24px; height: 24px;
    border-radius: 50%; background: #0a0810; color: #7ee29a; font-size: 14px;
    font-weight: 700; display: flex; align-items: center; justify-content: center; }
  .progress { position: absolute; left: 8px; right: 8px; bottom: 8px; height: 5px; border-radius: 3px;
    overflow: hidden; background: #0a0810; }
  .progress span { display: block; height: 100%; background: var(--playing); }
  .caption { padding: 10px 1px 0; font-size: 14px; font-weight: 500; line-height: 1.3; }
  .caption div { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .caption .year { color: var(--secondary-text-color); font-weight: 400; }
  /* Ce que la télé joue en ce moment : cadre orange, et « En lecture » sous l'image. */
  .lit { box-shadow: 0 0 0 3px #0c0a14, 0 0 0 7px var(--playing), 0 0 26px 6px rgb(229 160 13 / .3); }
  .caption .playing, .playing { color: #f5b62b; font-weight: 600; }
  .empty { padding: 24px 8px; text-align: center; color: var(--secondary-text-color); }
  .more { display: block; margin: 14px auto 2px; }
  .banner { display: flex; align-items: center; justify-content: space-between; gap: 10px;
    margin: 0 0 12px; padding: 10px 14px; border-radius: 18px; font-size: 14px;
    background: var(--secondary-background-color); }
  .overlay { position: fixed; inset: 0; z-index: 200; background: rgba(2,2,4,.8);
    display: flex; align-items: center; justify-content: center; padding: 16px; }
  .sheet { color: var(--primary-text-color); border: 1px solid var(--divider-color);
    border-radius: 26px; max-width: 640px; width: 100%; max-height: 90vh; overflow: auto;
    box-shadow: 0 8px 40px rgba(0,0,0,.6); padding: 22px; box-sizing: border-box;
    background: radial-gradient(240px 240px at 50px 0, rgb(106 75 255 / .5), transparent 70%) no-repeat, #0c0a14; }
  .sheet .top { display: flex; gap: 20px; }
  .sheet .cover { flex: 0 0 34%; max-width: 200px; }
  .sheet .info { flex: 1; min-width: 0; }
  .sheet h2 { margin: 0 0 8px; font-size: 27px; font-weight: 300; line-height: 1.2;
    overflow-wrap: anywhere; }
  .sheet .meta { color: var(--secondary-text-color); font-size: 14.5px; line-height: 1.6; }
  .sheet .summary { margin: 16px 0 0; font-size: 15px; line-height: 1.5; white-space: pre-line; }
  .sheet .file { margin-top: 12px; font-size: 12px; color: var(--secondary-text-color);
    overflow-wrap: anywhere; }
  .sheet .actions { display: flex; flex-wrap: wrap; gap: 10px; margin-top: 18px;
    align-items: center; }
  .btn { display: inline-flex; align-items: center; justify-content: center; gap: 8px;
    min-height: 46px; box-sizing: border-box; border: 1px solid var(--divider-color); border-radius: 23px;
    padding: 0 18px; font: inherit; font-size: 15px; font-weight: 500; cursor: pointer;
    background: #121018; color: var(--primary-text-color); }
  .btn.primary { background: var(--primary-color); border-color: var(--primary-color); color: #fff; font-weight: 600; }
  .btn[disabled], .chip[disabled] { opacity: .5; cursor: default; }
  .sheet .pick { font-size: 14px; color: var(--violet); margin-bottom: 14px;
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  .seasons { display: flex; flex-wrap: wrap; gap: 6px; margin: 16px 0 6px; }
  .ep { display: flex; align-items: center; gap: 10px; min-height: 44px; padding: 0 8px; font-size: 14.5px;
    border-top: 1px solid #2a2735; }
  .ep.playable { cursor: pointer; }
  .ep.next { background: rgb(106 75 255 / .28); border-radius: 12px; border-top-color: transparent; }
  .ep .ok { width: 16px; color: #7ee29a; }
  .ep .num { width: 24px; color: var(--secondary-text-color); }
  .ep .name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .ep .dur { font-size: 13px; color: var(--secondary-text-color); white-space: nowrap; }
  .ep .go { color: var(--violet); font-size: 16px; }
  /* Barre de lecture, en bas de l'écran : teintée par l'image de ce qui joue. */
  .now { position: fixed; bottom: 12px; z-index: 5; height: 74px; box-sizing: border-box; overflow: hidden;
    display: flex; align-items: center; gap: 12px; padding: 0 12px 0 18px; border-radius: 24px; color: #fff;
    background: linear-gradient(90deg, rgb(var(--tint-a, 48 46 58)), rgb(var(--tint-b, 24 23 30)));
    border: 1px solid rgb(var(--tint-c, 88 84 104)); box-shadow: 0 12px 30px rgba(0,0,0,.65); }
  .now.pic { padding-left: 12px; }
  .now .mini { height: 54px; width: auto; max-width: 92px; flex: none; object-fit: cover;
    border-radius: 7px; background: #000; }
  .now.narrow { gap: 8px; }
  .now.narrow .mini { max-width: 58px; }
  .now .what { flex: 1; min-width: 0; }
  .now .t1 { font-size: 16px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .now .t2 { font-size: 14px; margin-top: 1px; opacity: .9; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .now .line { position: absolute; left: 0; right: 0; bottom: 0; height: 4px; background: rgb(255 255 255 / .22); }
  .now .line span { display: block; height: 100%; width: 0; background: var(--playing); }
  .now .keys { display: flex; align-items: center; gap: 8px; flex: 0 0 auto; }
  .key { width: 44px; height: 44px; border-radius: 50%; padding: 0; cursor: pointer; flex: none;
    border: 1px solid rgb(255 255 255 / .5); background: none; color: #fff;
    font: inherit; font-size: 13px; display: flex; align-items: center; justify-content: center; }
  .key.main { font-size: 16px; border-color: #fff; background: #fff; color: #111; }
  .key svg { width: 20px; height: 20px; fill: currentColor; display: block; }
  .key.on { background: rgb(255 255 255 / .2); border-color: #fff; }
  .now.narrow .keys { gap: 6px; }
  .now.narrow .keys.many { gap: 4px; }
  .now.narrow .many .key { width: 40px; height: 44px; }
  /* Volume : petite fenêtre accrochée à la barre, au-dessus de son bouton. */
  .vol { position: fixed; bottom: 96px; z-index: 6; box-sizing: border-box; width: 320px; max-width: calc(100vw - 20px);
    padding: 12px 16px 14px; border-radius: 22px; background: #171421; color: var(--primary-text-color);
    border: 1px solid var(--divider-color); box-shadow: 0 10px 30px rgba(0,0,0,.55); }
  .vol::after { content: ""; position: absolute; bottom: -7px; left: var(--tip, 50%); width: 12px; height: 12px;
    margin-left: -6px; transform: rotate(45deg); background: inherit;
    border-right: 1px solid var(--divider-color); border-bottom: 1px solid var(--divider-color); }
  .vol .head { display: flex; align-items: baseline; gap: 10px; margin-bottom: 8px; }
  .vol .name { flex: 1; min-width: 0; font-size: 14px; color: var(--secondary-text-color);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .vol .pct { font-size: 20px; font-weight: 300; font-variant-numeric: tabular-nums; }
  .vol .row { display: flex; align-items: center; gap: 12px; }
  .vol input { flex: 1; min-width: 0; height: 44px; margin: 0; accent-color: var(--violet); }
  /* Carrousel en vedette : l'affiche du centre de face, ses voisines inclinées. */
  .track { position: relative; display: flex; align-items: center; height: var(--track-h, 372px);
    margin: 0 calc(var(--edge) * -1); padding: 0 calc(50% + var(--edge) - var(--hero-w, 232px) / 2); box-sizing: border-box;
    overflow-x: auto; overflow-y: hidden; scroll-snap-type: x mandatory; scrollbar-width: none;
    overscroll-behavior-x: contain; -webkit-overflow-scrolling: touch; }
  .track::-webkit-scrollbar { display: none; }
  /* L'emplacement ne bouge pas (l'aimantation s'y fie) ; seule la carte qu'il porte s'incline. */
  .hcard { flex: 0 0 var(--hero-w, 232px); position: relative; pointer-events: none;
    margin: 0 calc(var(--hero-w, 232px) * -0.19); scroll-snap-align: center; }
  .hcard:first-child { margin-left: 0; }
  .hcard:last-child { margin-right: 0; }
  .face { position: relative; box-sizing: border-box; padding: 10px; border-radius: 24px; cursor: pointer;
    pointer-events: auto; will-change: transform; border: 1px solid #4b4660;
    background: linear-gradient(180deg, #3a3550, #191626); box-shadow: 0 14px 26px rgba(0,0,0,.55); }
  .face::after { content: ""; position: absolute; inset: -1px; border-radius: inherit; background: #05040a;
    opacity: var(--dim, 0); pointer-events: none; }
  .face.lit { border-color: var(--playing); box-shadow: inset 0 0 0 3px var(--playing), 0 0 30px 4px rgb(229 160 13 / .35); }
  .art { position: relative; aspect-ratio: 2 / 3; border-radius: 15px; overflow: hidden; background: #222; }
  .art img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .dots { display: flex; justify-content: center; height: 40px; }
  .dot { flex: 0 1 44px; min-width: 0; padding: 0; border: 0; background: none; cursor: pointer;
    display: flex; align-items: center; justify-content: center; }
  .dot span { width: 10px; height: 10px; border-radius: 5px; background: var(--c); opacity: .5; transition: width .2s; }
  .dot.on span { width: 28px; opacity: 1; }
  .hinfo { display: flex; align-items: center; gap: 20px; min-height: 76px; padding-top: 10px;
    border-top: 1px solid #2a2735; }
  .narrow .hinfo { gap: 12px; min-height: 64px; }
  .htext { flex: 1; min-width: 0; }
  .hnum { font-size: 42px; font-weight: 200; letter-spacing: -.02em; line-height: 1.08; white-space: nowrap;
    overflow: hidden; text-overflow: ellipsis; }
  .hsub { margin-top: 1px; font-size: 15px; line-height: 1.3; color: var(--secondary-text-color);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .narrow .hnum { font-size: 32px; }
  .narrow .hsub { font-size: 14px; }
  .hinfo .btn { flex: none; }
  .narrow .hinfo .btn { width: 46px; padding: 0; }
  .narrow .hinfo .btn span { display: none; }
  .rings { position: relative; flex: none; width: 76px; height: 76px; }
  .narrow .rings { width: 64px; height: 64px; }
  .rings svg { width: 100%; height: 100%; display: block; fill: none; stroke-width: 8; }
  .rings div { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
    font-size: 14px; white-space: nowrap; }
  .narrow .rings div { font-size: 12px; }
  .status { font-size: 14px; color: var(--secondary-text-color); flex-basis: 100%; }
  @media (prefers-reduced-motion: reduce) { .dot span { transition: none; } .chip.busy .ico { animation: none; } }
`;

const PAGE = 120;

function hue(text) {
  let h = 0;
  for (let i = 0; i < text.length; i++) h = (h * 31 + text.charCodeAt(i)) % 360;
  return h;
}

const ICON_SOUND = "M14 3.2v2.1a7 7 0 0 1 0 13.4v2.1a9 9 0 0 0 0-17.6ZM3 9v6h4l5 5V4L7 9H3Zm13.5 3A4.5 4.5 0 0 0 14 8v8a4.5 4.5 0 0 0 2.5-4Z";
const ICON_MUTED = "M16.5 12A4.5 4.5 0 0 0 14 8v2.2l2.4 2.4c.1-.2.1-.4.1-.6Zm2.5 0c0 .9-.2 1.8-.5 2.6l1.5 1.5A9 9 0 0 0 14 3.2v2.1A7 7 0 0 1 19 12ZM4.3 3 3 4.3 7.7 9H3v6h4l5 5v-6.7l4.2 4.2c-.7.5-1.4.9-2.2 1.2v2.1a9 9 0 0 0 3.7-1.9l2 2 1.3-1.2L4.3 3ZM12 4 9.9 6.1 12 8.2V4Z";

/* Remplace le contenu d'un bouton par une icône. */
function icon(button, path) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.appendChild(document.createElementNS("http://www.w3.org/2000/svg", "path")).setAttribute("d", path);
  button.replaceChildren(svg);
}

/* Icônes au trait des boutons, et le triangle de lecture. */
const ICONS = {
  dice: "M8 4h8a4 4 0 0 1 4 4v8a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4V8a4 4 0 0 1 4-4ZM8.5 8.5h.01M15.5 8.5h.01M12 12h.01M8.5 15.5h.01M15.5 15.5h.01",
  sync: "M20 11a8 8 0 0 0-14-4L4 9M4 4v5h5M4 13a8 8 0 0 0 14 4l2-2M20 20v-5h-5",
  info: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v5M12 8h.01",
  play: "M7 4v16l13-8z",
};

function svg(tag, attributes) {
  const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
  return node;
}

/* Bouton à icône ; son texte se change ensuite par `label`. */
function iconButton(className, name, text) {
  const button = el("button", className);
  const picture = svg("svg", { viewBox: "0 0 24 24", class: name === "play" ? "ico full" : "ico", "aria-hidden": "true" });
  picture.appendChild(svg("path", { d: ICONS[name] }));
  button.append(picture, el("span", null, text));
  return button;
}

function label(button, text) {
  button.lastChild.textContent = text;
}

/* Couleurs des titres du carrousel : points, anneaux et tour de la bulle de chaîne. */
const COLORS = ["#b08cff", "#ff7fc4", "#4fa3ff", "#38e0d4"];

/* En dessous de cette largeur, la carte prend sa forme « téléphone ». */
const NARROW = 520;

/* Couleur la plus présente d'une image (et non sa moyenne, qui tire vers le gris), assombrie
   pour garder un texte blanc lisible : départ et fin du dégradé, puis bordure. */
function tintOf(img) {
  const size = 16;
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0, size, size);
  const data = ctx.getImageData(0, 0, size, size).data;
  const bins = Array.from({ length: 12 }, () => [0, 0, 0, 0]);
  for (let i = 0; i < data.length; i += 4) {
    const [r, g, b] = [data[i], data[i + 1], data[i + 2]];
    const top = Math.max(r, g, b);
    const chroma = top - Math.min(r, g, b);
    if (chroma < 12) continue;
    const h = top === r ? ((g - b) / chroma + 6) % 6 : top === g ? (b - r) / chroma + 2 : (r - g) / chroma + 4;
    const bin = bins[Math.floor(h * 2) % 12];
    bin[0] += r * chroma;
    bin[1] += g * chroma;
    bin[2] += b * chroma;
    bin[3] += chroma;
  }
  const [r, g, b, weight] = bins.sort((x, y) => y[3] - x[3])[0];
  if (weight < size * size * 4) return null; // image presque grise : la barre le reste aussi
  const top = Math.max(r, g, b);
  return [108, 46, 165].map((value) => [r, g, b].map((c) => Math.round((c / top) * value)).join(" "));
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

function duration(minutes) {
  return minutes >= 60 ? `${Math.floor(minutes / 60)} h ${String(minutes % 60).padStart(2, "0")}` : `${minutes} min`;
}

function remaining(minutes) {
  return `reste ${duration(minutes)}`;
}

function clock(seconds) {
  const s = Math.max(0, Math.floor(seconds));
  const pad = (n) => String(n).padStart(2, "0");
  return s >= 3600 ? `${Math.floor(s / 3600)}:${pad(Math.floor(s / 60) % 60)}:${pad(s % 60)}` : `${Math.floor(s / 60)}:${pad(s % 60)}`;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

class JakeoCard extends HTMLElement {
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
    return withDefaults({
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
                { value: "release", label: "Dernières sorties d'abord" },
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
                { value: "rows", label: "Une bande par bibliothèque, recherche commune" },
              ],
            },
          },
        },
        { name: "max", selector: { number: { min: 1, max: 5000, mode: "box" } } },
        { name: "fit_height", selector: { boolean: {} } },
        { name: "hero", selector: { boolean: {} } },
        { name: "poster_width", selector: { number: { min: 70, max: 300, mode: "box", unit_of_measurement: "px" } } },
        { name: "new_days", selector: { number: { min: 0, max: 365, mode: "box", unit_of_measurement: "j" } } },
        { name: "show_titles", selector: { boolean: {} } },
        { name: "show_tabs", selector: { boolean: {} } },
        { name: "show_search", selector: { boolean: {} } },
        { name: "show_unseen", selector: { boolean: {} } },
        { name: "show_sort", selector: { boolean: {} } },
        { name: "show_resume", selector: { boolean: {} } },
        { name: "show_random", selector: { boolean: {} } },
        { name: "show_player", selector: { boolean: {} } },
        { name: "show_refresh", selector: { boolean: {} } },
        { name: "player", selector: { entity: { domain: "media_player", integration: "plex" } } },
        { name: "launcher", selector: { entity: { domain: "media_player" } } },
        { name: "launcher_source", selector: { text: {} } },
        { name: "volume", selector: { entity: { domain: "media_player" } } },
        { name: "scan_button", selector: { entity: { domain: "button", integration: "plex" } } },
        { name: "sessions", selector: { entity: { domain: "sensor", integration: "plex" } } },
      ],
      computeLabel: (schema) =>
        ({
          title: "Titre de la carte",
          library: "Bibliothèque (vide = toutes, avec onglets)",
          sort: "Tri",
          layout: "Présentation",
          hero: "Bandes : carrousel en vedette (lectures en cours, sinon derniers films)",
          fit_height: "Bandes : ajuster la taille pour remplir la hauteur de l'écran",
          show_unseen: "Afficher le bouton « Non vus »",
          show_sort: "Afficher le choix du tri (ajout / sortie)",
          show_resume: "Bandes : afficher la bande « Reprendre »",
          show_random: "Afficher le bouton « Au hasard »",
          show_refresh: "Afficher le bouton « Actualiser » (Plex et dossiers)",
          show_player: "Afficher la barre de lecture (pause, stop, muet)",
          max: "Nombre maximum d'affiches",
          poster_width: "Largeur minimale d'une affiche",
          new_days: "Badge « Nouveau » pendant",
          show_titles: "Afficher les titres sous les affiches",
          show_tabs: "Afficher les onglets des bibliothèques",
          show_search: "Afficher la recherche",
          player: "Lecteur Plex pour le bouton « Lire »",
          launcher: "Appareil à allumer si le lecteur Plex est fermé",
          launcher_source: "Application à ouvrir sur cet appareil",
          volume: "Appareil du son (enceintes, ampli, télé) pour le volume de la barre de lecture",
          scan_button: "Bouton Plex « Scanner les clients »",
          sessions: "Capteur du serveur Plex (titre en cours dans la barre de lecture)",
        })[schema.name],
    }, CARD_DEFAULTS);
  }

  setConfig(config) {
    this._config = {
      ...CARD_DEFAULTS, ...config,
    };
    // Le tri choisi sur l'écran est retenu par appareil.
    let saved = null;
    try {
      saved = window.localStorage.getItem("jakeo-card-sort");
    } catch (err) { /* stockage indisponible */ }
    this._sort = this._config.show_sort && ["recent", "release"].includes(saved) ? saved : this._config.sort;
    this._build();
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._subscribe();
    this._subscribeNow();
    this._updateNow();
  }

  /* Ce que joue l'appareil : titre, auteur, état et position, relus par l'intégration. */
  _subscribeNow() {
    const launcher = this._config.launcher;
    if (this._nowUnsub || this._nowOff || !launcher || !this._hass || !this._hass.connection || !this.isConnected) return;
    const unsub = this._hass.connection.subscribeMessage((data) => this._onNow(data), { type: "jakeo/now", entity_id: launcher });
    this._nowUnsub = unsub;
    // Appareil d'une autre intégration, ou ancienne version : la barre garde ses autres sources.
    unsub.catch(() => {
      if (this._nowUnsub === unsub) this._nowUnsub = null;
      this._nowOff = true;
      this._updateNow();
    });
  }

  _onNow(data) {
    const before = this._playingKey();
    this._nowKnown = true;
    this._nowInfo = data.now ? { ...data.now, picture: data.picture || null, at: Date.now() } : null;
    const changes = data.seen_changes || 0;
    if (this._seenChanges !== undefined && changes !== this._seenChanges) this._onSeenChanged();
    this._seenChanges = changes;
    this._updateNow();
    if (this._playingKey() !== before) this._renderGrid();
  }

  _playingKey() {
    const now = this._nowInfo;
    return now ? `${now.title}|${now.artist || ""}|${now.state}` : "";
  }

  _onSeenChanged() { /* seule la carte YouTube suit les vidéos vues */ }

  /* Vrai si ce titre est celui que la télé joue (le film, ou la série de l'épisode). */
  _isPlaying(title) {
    const now = this._nowInfo;
    if (!now || !title) return false;
    const wanted = fold(title);
    return fold(now.title) === wanted || (!!now.artist && fold(now.artist) === wanted);
  }

  _playingText() {
    return this._nowInfo && this._nowInfo.state === "paused" ? "❚❚ En pause" : "▶ En lecture";
  }

  /* Forme « téléphone » ou « tablette », selon la largeur de la carte. */
  _narrow() {
    const narrow = (this._card && this._card.clientWidth ? this._card.clientWidth : window.innerWidth) < NARROW;
    if (this._card) this._card.classList.toggle("narrow", narrow);
    return narrow;
  }

  connectedCallback() {
    this._subscribe();
    this._subscribeNow();
    if (!this._onResize) {
      this._onResize = () => {
        if (this._config.layout === "rows") this._renderGrid();
      };
    }
    window.addEventListener("resize", this._onResize);
    // La position de la carte n'est connue qu'une fois la page mise en place.
    requestAnimationFrame(() => this._onResize());
  }

  disconnectedCallback() {
    window.removeEventListener("resize", this._onResize);
    clearInterval(this._tick);
    this._tick = null;
    if (this._volAway) document.removeEventListener("pointerdown", this._volAway, true);
    this._volAway = null;
    this._volOpen = false;
    if (this._nowUnsub) {
      this._nowUnsub.then((unsub) => unsub()).catch(() => {});
      this._nowUnsub = null;
    }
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
        this._server = data.version;
        this._plexServer = data.plex_server;
        this._error = null;
        this._refresh();
      },
      { type: "jakeo/subscribe" }
    );
    this._unsub.catch((err) => {
      this._unsub = null;
      this._error = (err && err.message) || "Intégration Jakeo indisponible";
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
    if (this._sort === "title") {
      items.sort((a, b) => a.title.localeCompare(b.title, undefined, { sensitivity: "base", numeric: true }));
    } else if (this._sort === "release") {
      // Date de sortie décroissante ; les titres sans date vont à la fin.
      items.sort((a, b) => (b.released || "").localeCompare(a.released || "") || b.added - a.added);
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
    this._searchEl.setAttribute("aria-label", "Rechercher");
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
    this._sortEl = el("div", "tabs");
    for (const [value, label] of [["recent", "Derniers ajouts"], ["release", "Dernières sorties"]]) {
      const chip = el("button", "chip", label);
      chip.dataset.sort = value;
      chip.addEventListener("click", () => {
        this._sort = value;
        try {
          window.localStorage.setItem("jakeo-card-sort", value);
        } catch (err) { /* stockage indisponible */ }
        this._limit = PAGE;
        this._limits = {};
        this._refresh();
      });
      this._sortEl.appendChild(chip);
    }
    this._randomEl = iconButton("chip", "dice", "Au hasard");
    this._randomEl.addEventListener("click", () => this._random());
    this._refreshEl = iconButton("chip", "sync", "Actualiser");
    this._refreshEl.title = "Plex analyse ses dossiers, puis la bibliothèque est relue";
    this._refreshEl.addEventListener("click", () => this._reload());
    const chips = el("div", "chips");
    chips.append(this._tabsEl, this._sortEl, this._unseenEl, this._randomEl, this._refreshEl);
    this._toolbar.append(this._searchEl, chips);

    this._body = el("div");
    this._banner = el("div", "banner");
    this._banner.style.display = "none";
    this._banner.appendChild(el("span", null, "La carte a été mise à jour."));
    const reload = el("button", "btn primary", "Recharger");
    reload.addEventListener("click", () => window.location.reload());
    this._banner.appendChild(reload);
    this._now = el("div", "now");
    this._now.style.display = "none";
    this._nowSig = null;
    this._vol = el("div", "vol");
    this._vol.style.display = "none";
    card.append(this._banner, this._header, this._toolbar, this._body, this._now, this._vol);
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
    // L'appli garde parfois l'ancienne carte en mémoire après une mise à jour.
    this._banner.style.display = this._server && this._server !== CARD_VERSION ? "" : "none";
    const rows = this._config.layout === "rows";
    const tabs = !rows && this._config.show_tabs && libs.length > 1;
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
    this._sortEl.style.display = this._config.show_sort ? "" : "none";
    for (const chip of this._sortEl.children) chip.className = "chip" + (chip.dataset.sort === this._sort ? " on" : "");
    this._randomEl.style.display = this._config.show_random ? "" : "none";
    this._refreshEl.style.display = this._config.show_refresh ? "" : "none";
    const shown = [tabs, this._config.show_search, this._config.show_sort, known && this._config.show_unseen, this._config.show_random, this._config.show_refresh];
    if (ready && !shown.some(Boolean)) this._toolbar.style.display = "none";
    this._unseenEl.className = "chip" + (this._unseen ? " on" : "");
    this._header.style.display = rows && !this._config.title ? "none" : "";
    this._renderGrid();
    this._updateNow();
  }

  _message(text) {
    this._body.replaceChildren(el("div", "empty", text));
  }

  _cell(item) {
    const newDays = Number(this._config.new_days) || 0;
    const cell = el("div", "item");
    cell.title = item.year ? `${item.title} (${item.year})` : item.title;
    cell.addEventListener("click", () => this._open(item));
    const poster = el("div", "poster");
    poster.appendChild(this._picture(item));
    if (item.resuming) poster.appendChild(el("div", "left", remaining(item.resuming.left)));
    else if (newDays > 0 && item.added >= Date.now() / 1000 - newDays * 86400) poster.appendChild(el("div", "badge", "Nouveau"));
    const part = item.resuming ? item.resuming.progress : item.progress;
    if (part) {
      const bar = el("div", "progress");
      bar.appendChild(el("span")).style.width = `${Math.round(part * 100)}%`;
      poster.appendChild(bar);
    }
    if (item.watched) {
      const seen = el("div", "seen", "✓");
      seen.title = "Vu";
      poster.appendChild(seen);
    }
    const playing = this._isPlaying(item.name || item.title);
    if (playing) poster.classList.add("lit");
    if (item.resuming) { /* la bande « Reprendre » montre le temps restant */ }
    else if (item.unseen) poster.appendChild(el("div", "episodes", `${item.unseen} ép. non vu${item.unseen > 1 ? "s" : ""}`));
    else if (item.episodes > 1) poster.appendChild(el("div", "episodes", `${item.episodes} ép.`));
    cell.appendChild(poster);
    const titled = this._config.show_titles && item.poster;
    if (titled || playing) {
      const caption = el("div", "caption");
      if (titled) caption.appendChild(el("div", null, item.title));
      caption.appendChild(playing ? el("div", "playing", this._playingText()) : el("div", "year", item.year ? String(item.year) : "\u00a0"));
      cell.appendChild(caption);
    }
    return cell;
  }

  /* Grille ou bande d'affiches, avec « afficher plus » au-delà de la limite. */
  _strip(items, row, limit, onMore) {
    const grid = el("div", row ? "grid row" : "grid");
    grid.style.setProperty("--poster-width", `${this._posterWidth || Number(this._config.poster_width) || 130}px`);
    for (const item of items.slice(0, limit)) grid.appendChild(this._cell(item));
    let extra = null;
    if (items.length > limit) {
      const rest = items.length - limit;
      const more = el("button", row ? "btn" : "btn more", row ? `+ ${rest}` : `Afficher plus (${rest} restants)`);
      more.addEventListener("click", onMore);
      if (row) {
        const cell = el("div", "more-cell");
        cell.appendChild(more);
        grid.appendChild(cell);
      } else {
        extra = more;
      }
    }
    return { grid, extra };
  }

  _empty(libs) {
    if (libs.some((lib) => lib.ready === false)) return "Analyse des dossiers en cours…";
    if (libs.some((lib) => lib.available === false)) return "Dossier inaccessible : le NAS est-il allumé ?";
    return this._query || this._unseen ? "Aucun titre ne correspond." : "Aucun titre trouvé dans ce dossier.";
  }

  _renderGrid() {
    const libs = this._shown();
    if (this._config.layout !== "rows") this._header.style.display = this._config.title || this._libraries ? "" : "none";
    this._countEl.textContent = "";
    if (this._error) return this._message(this._error);
    if (!this._libraries) return this._message("Chargement…");
    if (!this._libraries.length)
      return this._message("Aucune bibliothèque configurée. Ajoutez l'intégration « Jakeo » dans Paramètres → Appareils et services.");
    if (!libs.length) return this._message(`Bibliothèque « ${this._config.library} » introuvable.`);
    if (this._config.layout === "rows") return this._renderRows(libs);

    const items = this._items();
    this._countEl.textContent = `${items.length} titre${items.length > 1 ? "s" : ""}`;
    if (!items.length) return this._message(this._empty(libs));

    const row = this._config.layout === "row";
    const previous = row && this._body.querySelector(".grid.row");
    const scroll = previous ? previous.scrollLeft : 0;
    const { grid, extra } = this._strip(items, row, this._limit, () => {
      this._limit += PAGE;
      this._renderGrid();
    });
    this._body.replaceChildren(grid);
    if (extra) this._body.appendChild(extra);
    // Une mise à jour (nouveau scan) ne doit pas ramener la bande au début.
    if (scroll) grid.scrollLeft = scroll;
  }

  /* Une bande par bibliothèque ; la recherche porte sur toutes à la fois. */
  _renderRows(libs) {
    const searching = !!this._query.trim() || this._unseen;
    const scrolls = {};
    for (const node of this._body.querySelectorAll(".section")) {
      const grid = node.querySelector(".grid");
      if (grid) scrolls[node.dataset.key] = grid.scrollLeft;
    }
    const hero = !searching && this._config.hero ? this._heroItems(libs) : null;
    const resume = hero || searching || !this._config.show_resume ? [] : this._resumable(libs);
    this._fit(libs.length + (resume.length ? 1 : 0), !!hero);
    const sections = [];
    if (hero) sections.push(this._heroSection(hero));
    if (resume.length) {
      const section = el("div", "section panel");
      section.dataset.key = "resume";
      const head = el("div", "section-head");
      head.appendChild(el("div", "section-title", "Reprendre"));
      head.appendChild(el("div", "count", `${resume.length} en cours`));
      section.append(head, this._strip(resume, true, PAGE, () => {}).grid);
      sections.push(section);
    }
    const tab = this._tab;
    for (const lib of libs) {
      this._tab = lib.entry_id; // _items() filtre, trie et limite pour cette bibliothèque
      const max = this._config.max;
      if (searching) this._config.max = 0; // une recherche couvre toute la bibliothèque
      const items = this._items();
      this._config.max = max;
      if (!items.length && (searching || lib.ready !== false)) continue;
      const section = el("div", "section panel");
      section.dataset.key = `${lib.entry_id}|${this._query}|${this._unseen}|${this._sort}`;
      const head = el("div", "section-head");
      head.appendChild(el("div", "section-title", lib.name));
      head.appendChild(el("div", "count", items.length ? `${items.length} titre${items.length > 1 ? "s" : ""}` : ""));
      section.appendChild(head);
      if (!items.length) {
        section.appendChild(el("div", "empty", this._empty([lib])));
      } else {
        const limits = (this._limits = this._limits || {});
        const { grid } = this._strip(items, true, limits[lib.entry_id] || PAGE, () => {
          limits[lib.entry_id] = (limits[lib.entry_id] || PAGE) + PAGE;
          this._renderGrid();
        });
        section.appendChild(grid);
      }
      sections.push(section);
    }
    this._tab = tab;
    if (!sections.length) return this._message(this._empty(libs));
    this._body.replaceChildren(...sections);
    this._shrink(sections.length - (hero ? 1 : 0));
    if (hero) sections[0]._start();
    for (const node of sections) {
      const left = scrolls[node.dataset.key];
      const grid = left && node.querySelector(".grid");
      if (grid) grid.scrollLeft = left;
    }
  }

  /* Bouton « Actualiser » : Plex analyse ses dossiers, puis tout est relu. */
  _reload() {
    return this._busy("Actualisation impossible", async (say) => {
      const result = await this._hass.callWS({ type: "jakeo/refresh" });
      const wait = result.wait || 0;
      // Les fiches et affiches de Plex arrivent un peu après ses propres analyses.
      if (wait) say("Plex analyse…");
      await sleep(wait * 1000 + 3000);
      return "À jour";
    });
  }

  /* Le bouton « Actualiser » reste inactif pendant le travail, puis dit comment il s'est fini. */
  async _busy(failure, work) {
    if (this._reloading) return;
    this._reloading = true;
    const chip = this._refreshEl;
    chip.disabled = true;
    chip.classList.add("busy");
    chip.setAttribute("aria-busy", "true");
    label(chip, "Actualisation…");
    let result = failure;
    try {
      // Une réponse immédiate laisserait le doute : l'état reste visible au moins une seconde.
      [result] = await Promise.all([work((text) => label(chip, text)), sleep(1000)]);
    } catch (err) { /* le bouton l'annonce */ }
    chip.classList.remove("busy");
    chip.removeAttribute("aria-busy");
    label(chip, result);
    await sleep(2500);
    label(chip, "Actualiser");
    chip.disabled = false;
    this._reloading = false;
  }

  /* La place réellement prise dépend du tableau de bord : on réduit s'il faut défiler. */
  _shrink(count) {
    if (!this._config.fit_height || !this._posterWidth || this._top === undefined) return;
    for (let pass = 0; pass < 4; pass++) {
      const over = this._top + this.offsetHeight + 12 - window.innerHeight;
      if (over <= 0 || this._posterWidth <= 100) break;
      this._posterWidth = Math.max(100, Math.floor(this._posterWidth - (over / count) * (2 / 3)) - 1);
      for (const grid of this._body.querySelectorAll(".grid")) grid.style.setProperty("--poster-width", `${this._posterWidth}px`);
    }
  }

  /* Contenu du carrousel : les lectures en cours, sinon les derniers films ajoutés. */
  _heroItems(libs) {
    const resume = this._resumable(libs);
    if (resume.length) return { key: "resume", title: "Reprendre", count: `${resume.length} en cours`, items: resume };
    const lib = libs.find((l) => l.kind === "films" && l.items.length) || libs.find((l) => l.items.length);
    if (!lib) return null;
    const items = [...lib.items].sort((a, b) => b.added - a.added).slice(0, 12).map((item) => ({ ...item, entry_id: lib.entry_id }));
    return { key: lib.entry_id, title: `Derniers ajouts · ${lib.name}`, count: "", items };
  }

  _heroSection(hero) {
    const box = el("div", "hero panel");
    const width = Math.round((this._trackHeight - 54) / 1.5 + 20);
    box.style.setProperty("--track-h", `${this._trackHeight}px`);
    box.style.setProperty("--hero-w", `${width}px`);
    const head = el("div", "section-head");
    head.append(el("div", "section-title", hero.title), el("div", "count", hero.count));
    box.appendChild(head);
    const entries = hero.items.map((item) => {
      const art = el("div", "art");
      art.appendChild(this._picture(item));
      if (item.resuming) {
        const bar = el("div", "progress");
        bar.appendChild(el("span")).style.width = `${Math.round(item.resuming.progress * 100)}%`;
        art.appendChild(bar);
      }
      return { art, title: item.title, lit: this._isPlaying(item.name || item.title), open: () => this._open(item) };
    });
    const key = `${hero.key}|${hero.items.map((item) => item.id).join(",")}`;
    return this._carousel(box, entries, key, width, (at) => this._heroInfo(hero.items, at));
  }

  /* Sous le carrousel : temps restant, bouton et anneaux du titre au centre. */
  _heroInfo(items, at) {
    const item = items[at];
    const playing = this._isPlaying(item.name || item.title);
    if (!item.resuming) {
      const open = iconButton("btn primary", "info", "Voir la fiche");
      open.addEventListener("click", () => this._open(item));
      const unseen = item.unseen ? ` · ${item.unseen} ép. non vu${item.unseen > 1 ? "s" : ""}` : "";
      return this._infoRow(item.year ? String(item.year) : item.title, (item.year ? item.title : "Derniers ajouts") + unseen, playing, open);
    }
    const resume = iconButton("btn primary", "play", "Reprendre");
    resume.addEventListener("click", () => this._resumeNow(item, resume));
    return this._infoRow(duration(item.resuming.left), playing ? item.title : `restant · ${item.title}`, playing, resume, this._rings(items, at));
  }

  _infoRow(number, text, playing, button, aside) {
    const row = el("div", "hinfo");
    const box = el("div", "htext");
    const sub = el("div", "hsub");
    if (this._launchText) sub.textContent = this._launchText;
    else if (playing) sub.append(el("span", "playing", this._playingText()), ` · ${text}`);
    else sub.textContent = text;
    sub.setAttribute("role", "status");
    box.append(el("div", "hnum", number), sub);
    row.appendChild(box);
    if (!playing && button) {
      button.title = button.textContent;
      button.setAttribute("aria-label", button.textContent);
      button.disabled = !!this._playing;
      row.appendChild(button);
    }
    if (aside) row.appendChild(aside);
    return row;
  }

  /* Un anneau par titre commencé, quatre à la fois ; celui du centre ressort. */
  _rings(items, at) {
    const first = Math.floor(at / 4) * 4;
    const box = el("div", "rings");
    const drawing = svg("svg", { viewBox: "0 0 250 250", "aria-hidden": "true" });
    items.slice(first, first + 4).forEach((item, k) => {
      const radius = 118 - k * 14;
      const around = 2 * Math.PI * radius;
      const group = svg("g", { transform: "rotate(-90 125 125)", opacity: first + k === at ? 1 : 0.5 });
      group.append(
        svg("circle", { cx: 125, cy: 125, r: radius, stroke: "#2b2740" }),
        svg("circle", { cx: 125, cy: 125, r: radius, stroke: COLORS[k], "stroke-linecap": "round",
          "stroke-dasharray": `${around * Math.min(1, item.resuming.progress)} ${around}` }),
      );
      drawing.appendChild(group);
    });
    const percent = `${Math.round(items[at].resuming.progress * 100)} %`;
    box.title = `${percent} vu`;
    box.append(drawing, el("div", null, percent));
    return box;
  }

  /* Messages de lancement : ils prennent la place du texte sous le chiffre, même si la carte
     est redessinée entre-temps. */
  _launchStatus() {
    const card = this;
    return {
      set textContent(text) {
        clearTimeout(card._launchTimer);
        card._launchText = text;
        const sub = card._body.querySelector(".hsub");
        if (sub) sub.textContent = text;
        card._launchTimer = setTimeout(() => {
          card._launchText = "";
          if (card._drawHero) card._drawHero();
        }, 20000);
      },
    };
  }

  /* Bouton « Reprendre » du carrousel : relance le titre là où il s'était arrêté. */
  async _resumeNow(item, button) {
    if (this._playing) return;
    button.disabled = true;
    let target = null;
    try {
      const detail = await this._hass.callWS({ type: "jakeo/details", entry_id: item.entry_id, item_id: item.id });
      const at = detail.resume || (detail.progress ? { key: detail.plex_key, offset: detail.offset } : null);
      if (detail.plex_key && this._config.player && at) {
        target = { key: at.key, type: detail.resume ? "episode" : "movie", resume: true, offset: at.offset };
      }
    } catch (err) { /* la fiche dira ce qui manque */ }
    button.disabled = false;
    if (!target) return this._open(item);
    await this._play(target, button, this._launchStatus());
    if (this._drawHero) this._drawHero();
  }

  /* Carrousel : la carte du centre de face, ses voisines inclinées ; dessous, un point par
     carte et ce que `info` dit de celle du centre. */
  _carousel(box, entries, key, width, info) {
    const track = el("div", "track");
    const dots = el("div", "dots");
    const many = entries.length > 12; // trop de points pour les toucher : on fait glisser
    const calm = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let current = -1;
    const go = (i) => track.scrollTo({
      left: cards[i].offsetLeft + cards[i].offsetWidth / 2 - track.clientWidth / 2, behavior: calm ? "auto" : "smooth",
    });
    const cards = entries.map((entry, i) => {
      const card = el("div", "hcard");
      const face = card.appendChild(el("div", entry.lit ? "face lit" : "face"));
      face.title = entry.title;
      face.appendChild(entry.art);
      face.addEventListener("click", () => (i === current ? entry.open() : go(i)));
      track.appendChild(card);
      if (entries.length > 1 && !many) {
        const dot = el("button", "dot");
        dot.setAttribute("aria-label", `Afficher ${entry.title}`);
        dot.appendChild(el("span")).style.setProperty("--c", COLORS[i % COLORS.length]);
        dot.addEventListener("click", () => go(i));
        dots.appendChild(dot);
      }
      return card;
    });
    box.append(track, dots, el("div", "hinfo"));

    const draw = () => box.lastChild.replaceWith(info(Math.max(0, current)));
    const update = () => {
      const middle = track.scrollLeft + track.clientWidth / 2;
      const slot = cards.length > 1 ? cards[1].offsetLeft - cards[0].offsetLeft : width;
      let nearest = 0;
      let best = Infinity;
      cards.forEach((card, i) => {
        const d = (card.offsetLeft + card.offsetWidth / 2 - middle) / slot;
        const t = Math.max(-3, Math.min(3, d));
        const far = Math.abs(t);
        // La première voisine se dégage du centre, les suivantes se tassent derrière elle.
        const shift = Math.sign(t) * (far < 1 ? far * 0.86 : 0.52 + far * 0.34) * width - d * slot;
        const face = card.firstChild;
        face.style.transform = `translateX(${shift}px) perspective(900px) rotateY(${-Math.sign(t) * Math.min(far * 26, 46)}deg) scale(${1 - far * 0.13})`;
        face.style.setProperty("--dim", String(Math.min(0.6, far * 0.24)));
        face.style.visibility = far >= 2.9 ? "hidden" : "";
        card.style.zIndex = String(100 - Math.round(Math.abs(d) * 10));
        if (Math.abs(d) < best) {
          best = Math.abs(d);
          nearest = i;
        }
      });
      this._heroScroll = { key, left: track.scrollLeft };
      if (nearest === current) return;
      current = nearest;
      [...dots.children].forEach((dot, i) => dot.classList.toggle("on", i === nearest));
      draw();
    };
    let frame = 0;
    track.addEventListener("scroll", () => {
      if (!frame) frame = requestAnimationFrame(() => { frame = 0; update(); });
    }, { passive: true });
    // Appelé une fois la section en place : les positions ne sont connues qu'alors.
    box._start = () => {
      const saved = this._heroScroll;
      if (saved && saved.key === key) track.scrollLeft = saved.left;
      this._drawHero = draw;
      update();
    };
    return box;
  }

  /* Films et épisodes commencés, le dernier regardé d'abord. */
  _resumable(libs) {
    const items = [];
    for (const lib of libs) {
      for (const item of lib.items) {
        const at = item.resume || (item.progress ? item : null);
        if (!at) continue;
        items.push({
          ...item,
          entry_id: lib.entry_id,
          name: item.title, // la télé annonce la série, sans le numéro de l'épisode
          title: item.resume ? `${item.title} ${item.resume.label}` : item.title,
          resuming: { left: at.left, progress: at.progress, viewed: at.viewed || 0 },
        });
      }
    }
    return items.sort((a, b) => b.resuming.viewed - a.resuming.viewed).slice(0, 20);
  }

  /* Un titre non vu tiré au sort (à défaut, n'importe lequel). */
  _random() {
    const libs = this._shown().filter((lib) => lib.items.length);
    if (!libs.length) return;
    if (!libs.some((lib) => lib.entry_id === this._randomLib)) this._randomLib = "";
    let pool = [];
    for (const lib of libs) {
      if (this._randomLib && lib.entry_id !== this._randomLib) continue;
      for (const item of lib.items) pool.push({ ...item, entry_id: lib.entry_id });
    }
    const unseen = pool.filter((item) => item.watched === false);
    const some = unseen.length > 0;
    if (some) pool = unseen;
    const item = pool[Math.floor(Math.random() * pool.length)];
    this._open(item, { libs, text: `Au hasard · parmi ${pool.length} titre${pool.length > 1 ? "s" : ""}${some ? " non vu" + (pool.length > 1 ? "s" : "") : ""}` });
  }

  /* Lecture en cours, la même pour toutes les cartes : le lecteur Plex s'il joue,
     sinon ce que l'appareil dit jouer, quelle que soit l'application. */
  _nowState() {
    const { player, launcher, launcher_source: source } = this._config;
    if (!this._hass || !this._config.show_player) return null;
    const active = (st) => st && ["playing", "paused", "buffering"].includes(st.state);
    const plex = player && this._hass.states[player];
    const tv = launcher && this._hass.states[launcher];
    const now = this._nowInfo;
    if (plex && plex.state === "playing") return plex;
    if (now && tv && !(active(plex) && /plex/i.test(now.app))) return { ...tv, state: now.state };
    if (active(plex)) return plex;
    // L'appareil joue sans dire quoi : la barre reste, avec le nom de l'application.
    if (active(tv) && (this._nowKnown || !source || tv.attributes.app_id === source || tv.attributes.source === source)) return tv;
    return null;
  }

  /* Titre en cours d'après le capteur du serveur Plex (un attribut par lecteur). */
  _sessionTitle() {
    const now = this._nowInfo;
    if (now) return now.artist ? `${now.title} · ${now.artist}` : now.title;
    const st = this._config.sessions && this._hass && this._hass.states[this._config.sessions];
    if (!st) return "";
    const skip = ["friendly_name", "unit_of_measurement", "icon", "restored", "supported_features"];
    const key = Object.keys(st.attributes).find((name) => !skip.includes(name) && typeof st.attributes[name] === "string");
    return key ? st.attributes[key] : "";
  }

  _position(st) {
    const now = this._nowInfo;
    if (now && st.entity_id === this._config.launcher) {
      return now.position + (now.state === "playing" ? (Date.now() - now.at) / 1000 : 0);
    }
    const a = st.attributes;
    if (typeof a.media_position !== "number") return null;
    let pos = a.media_position;
    if (st.state === "playing" && a.media_position_updated_at) pos += (Date.now() - Date.parse(a.media_position_updated_at)) / 1000;
    return a.media_duration ? Math.min(pos, a.media_duration) : pos;
  }

  _updateNow() {
    if (!this._now) return;
    const st = this._nowState();
    const was = this._now.style.display !== "none";
    if (!st) {
      this._now.style.display = "none";
      this._nowSig = null;
      clearInterval(this._tick);
      this._tick = null;
    } else {
      const a = st.attributes;
      const sound = this._volumeState();
      const sig = [sound && sound.entity_id, sound && sound.attributes.is_volume_muted, this._volOpen, this._nowPicture(st), this._sessionTitle(), st.entity_id, st.state, a.media_title, a.media_series_title, a.is_volume_muted, a.media_position_updated_at, a.media_duration, a.supported_features].join("|");
      if (sig !== this._nowSig) {
        this._nowSig = sig;
        this._drawNow(st);
      }
      this._now.style.display = "";
      const rect = this._card.getBoundingClientRect();
      // 80 % de la largeur de la carte ; sur un écran étroit, presque toute la largeur.
      const width = Math.max(rect.width * 0.8, Math.min(rect.width - 20, 360));
      this._now.style.left = `${rect.left + (rect.width - width) / 2}px`;
      this._now.style.width = `${width}px`;
      this._now.classList.toggle("narrow", width < 420);
      if (!this._tick && this.isConnected) this._tick = setInterval(() => this._tickNow(), 1000);
    }
    this._updateVolume(st);
    this._body.style.paddingBottom = st ? "90px" : "";
    if (!!st !== was && this._config.layout === "rows" && this._config.fit_height) this._renderGrid();
  }

  /* Appareil choisi pour le son (enceintes, ampli, télé…), s'il sait régler son volume. */
  _volumeState() {
    const st = this._config.volume && this._hass && this._hass.states[this._config.volume];
    if (!st || st.state === "unavailable" || !((st.attributes.supported_features || 0) & 4)) return null;
    return st;
  }

  /* Fenêtre du volume : un curseur et son pourcentage, accrochés au bouton de la barre. */
  _updateVolume(playing) {
    const sound = playing && this._volOpen ? this._volumeState() : null;
    if (!sound) {
      this._vol.style.display = "none";
      if (!playing) this._volOpen = false;
      if (this._volAway) {
        document.removeEventListener("pointerdown", this._volAway, true);
        this._volAway = null;
      }
      return;
    }
    const a = sound.attributes;
    if (this._volFor !== sound.entity_id) {
      this._volFor = sound.entity_id;
      const call = (service, data) => this._hass.callService("media_player", service, { entity_id: this._volFor, ...data }).catch(() => {});
      const name = el("div", "name");
      const slider = el("input");
      slider.type = "range";
      slider.min = "0";
      slider.max = "100";
      slider.step = "1";
      slider.setAttribute("aria-label", "Volume");
      const pct = el("div", "pct");
      const send = () => {
        clearTimeout(this._volTimer);
        this._volTimer = null;
        this._volSent = Date.now();
        call("volume_set", { volume_level: Number(slider.value) / 100 });
      };
      slider.addEventListener("input", () => {
        pct.textContent = `${slider.value} %`;
        this._volHeld = true;
        // Pendant le glissement, un envoi au plus toutes les 400 ms.
        if (!this._volTimer) this._volTimer = setTimeout(send, 400);
      });
      slider.addEventListener("change", () => {
        this._volHeld = false;
        send();
      });
      const mute = el("button", "key");
      mute.addEventListener("click", () => {
        const now = this._volumeState();
        if (now) call("volume_mute", { is_volume_muted: !now.attributes.is_volume_muted });
      });
      this._volParts = { name, slider, pct, mute };
      const head = el("div", "head");
      head.append(name, pct);
      const row = el("div", "row");
      row.append(mute, slider);
      this._vol.replaceChildren(head, row);
    }
    const { name, slider, pct, mute } = this._volParts;
    name.textContent = a.friendly_name || sound.entity_id;
    mute.style.display = (a.supported_features || 0) & 8 ? "" : "none";
    icon(mute, a.is_volume_muted ? ICON_MUTED : ICON_SOUND);
    mute.title = a.is_volume_muted ? "Remettre le son" : "Couper le son";
    // Le curseur suit l'appareil, sauf pendant qu'on le tient ou juste après un envoi.
    if (!this._volHeld && Date.now() - (this._volSent || 0) > 2500 && typeof a.volume_level === "number") {
      slider.value = String(Math.round(a.volume_level * 100));
      pct.textContent = `${slider.value} %`;
    } else if (!pct.textContent) pct.textContent = `${slider.value} %`;
    this._vol.style.display = "";
    // Placée au-dessus du bouton, sans sortir de l'écran ; la pointe vise le bouton.
    const button = this._now.querySelector(".volkey");
    const at = button ? button.getBoundingClientRect() : this._now.getBoundingClientRect();
    const middle = at.left + at.width / 2;
    const width = this._vol.getBoundingClientRect().width;
    const left = Math.max(10, Math.min(window.innerWidth - width - 10, middle - width + 40));
    this._vol.style.left = `${left}px`;
    this._vol.style.setProperty("--tip", `${Math.max(18, Math.min(width - 18, middle - left))}px`);
    if (!this._volAway) {
      this._volAway = (ev) => {
        const path = ev.composedPath();
        if (path.includes(this._vol) || path.some((node) => node.classList && node.classList.contains("volkey"))) return;
        this._volOpen = false;
        this._updateNow();
      };
      document.addEventListener("pointerdown", this._volAway, true);
    }
  }

  /* Miniature de ce qui joue : celle que l'intégration a trouvée, sinon celle du lecteur
     (pour un appareil Android TV, la capture de son écran, quand elle est activée). */
  _nowPicture(st) {
    return (this._nowInfo && this._nowInfo.picture) || st.attributes.entity_picture_local
      || st.attributes.entity_picture || "";
  }

  _drawNow(st) {
    const a = st.attributes;
    const features = a.supported_features || 0;
    const name = a.friendly_name || st.entity_id;
    const title = a.media_series_title && a.media_title ? `${a.media_series_title} · ${a.media_title}` : a.media_title || this._sessionTitle() || a.app_name || a.source || name;
    const what = el("div", "what");
    what.appendChild(el("div", "t1", title));
    this._nowSub = what.appendChild(el("div", "t2", name));
    const line = what.appendChild(el("div", "line"));
    this._nowLine = line.appendChild(el("span"));
    const keys = el("div", "keys");
    const call = (service, data) => this._hass.callService("media_player", service, { entity_id: st.entity_id, ...data }).catch(() => {});
    const key = (label, tip, action, main) => {
      const button = el("button", main ? "key main" : "key", label);
      button.title = tip;
      button.addEventListener("click", action);
      keys.appendChild(button);
    };
    const seek = (delta) => () => {
      const now = this._nowState();
      const pos = now && this._position(now);
      if (pos !== null && pos !== undefined) call("media_seek", { seek_position: Math.max(0, pos + delta) });
    };
    const seekable = features & 2 && this._position(st) !== null;
    if (seekable) key("−30", "Reculer de 30 secondes", seek(-30));
    if (st.state === "playing") key("❚❚", "Pause", () => call(features & 1 ? "media_pause" : "media_play_pause"), true);
    else key("▶", "Lecture", () => call(features & 16384 ? "media_play" : "media_play_pause"), true);
    if (seekable) key("+30", "Avancer de 30 secondes", seek(30));
    if (features & 4096) key("■", "Arrêter", () => call("media_stop"));
    const sound = this._volumeState();
    if (sound) {
      key("", `Volume · ${sound.attributes.friendly_name || sound.entity_id}`, (ev) => {
        ev.stopPropagation();
        this._volOpen = !this._volOpen;
        this._updateNow();
      });
      icon(keys.lastChild, sound.attributes.is_volume_muted ? ICON_MUTED : ICON_SOUND);
      keys.lastChild.classList.add("volkey");
      if (this._volOpen) keys.lastChild.classList.add("on");
    } else if (features & 8) {
      key("", a.is_volume_muted ? "Remettre le son" : "Couper le son", () => call("volume_mute", { is_volume_muted: !a.is_volume_muted }));
      icon(keys.lastChild, a.is_volume_muted ? ICON_MUTED : ICON_SOUND);
    }
    const parts = [what, keys];
    const picture = this._nowPicture(st);
    if (picture) {
      const mini = el("img", "mini");
      mini.alt = "";
      // Lire les couleurs d'une image d'un autre site demande son accord : YouTube le donne.
      if (picture.startsWith("https://i.ytimg.com/")) mini.crossOrigin = "anonymous";
      mini.addEventListener("load", () => {
        if (!mini.isConnected) return;
        let tint = null;
        try {
          tint = tintOf(mini);
        } catch (err) { /* image illisible : la barre reste grise */ }
        this._tint(tint);
      });
      mini.src = picture;
      // Image introuvable : la barre reprend sa forme sans miniature.
      mini.addEventListener("error", () => {
        if (mini.isConnected) this._tint(null);
        mini.remove();
        this._now.classList.remove("pic");
      });
      parts.unshift(mini);
    }
    if (!picture) this._tint(null);
    keys.classList.toggle("many", keys.children.length > 3);
    this._now.classList.toggle("pic", !!picture);
    this._now.replaceChildren(...parts);
    this._tickNow();
  }

  _tint(tint) {
    ["a", "b", "c"].forEach((name, i) => {
      if (tint) this._now.style.setProperty(`--tint-${name}`, tint[i]);
      else this._now.style.removeProperty(`--tint-${name}`);
    });
  }

  _tickNow() {
    const st = this._nowState();
    if (!st || !this._nowSub) return;
    const a = st.attributes;
    const name = a.friendly_name || st.entity_id;
    const pos = this._position(st);
    const paused = st.state === "paused" ? " · en pause" : "";
    if (pos === null) {
      this._nowSub.textContent = name + paused;
      this._nowLine.parentElement.style.display = "none";
      return;
    }
    this._nowSub.textContent = `${name} · ${clock(pos)}${a.media_duration ? " / " + clock(a.media_duration) : ""}${paused}`;
    this._nowLine.parentElement.style.display = a.media_duration ? "" : "none";
    if (a.media_duration) this._nowLine.style.width = `${Math.min(100, (pos / a.media_duration) * 100)}%`;
  }

  /* Taille des affiches pour que toutes les bandes tiennent dans la hauteur de l'écran. Si elles
     devenaient illisibles, la carte garde ses tailles normales et la page défile. */
  _fit(count, hero) {
    const narrow = this._narrow();
    this._trackHeight = narrow ? 324 : 372;
    this._posterWidth = 0;
    if (!this._config.fit_height || !count || !this.isConnected) return;
    const top = this.getBoundingClientRect().top;
    if (top >= 0) this._top = top; // mesuré page non défilée, puis conservé
    if (this._top === undefined) return;
    const used = (node) => (node && node.style.display !== "none" ? node.offsetHeight : 0);
    const free = window.innerHeight - this._top - 32 - used(this._banner) - used(this._header) - used(this._toolbar);
    // Autour du carrousel : titre, points, ligne d'informations et marges du panneau.
    const track = Math.round(Math.max(230, Math.min(this._trackHeight, free * 0.28)));
    const taken = hero ? track + 224 : 0;
    // Par bande : marges du panneau, titre, légende et espace avant la suivante.
    const perSection = (free - taken) / count - 52 - 40 - 15 - (this._config.show_titles ? 47 : 0);
    const width = Math.round(Math.min(420, perSection) * (2 / 3));
    if (width < 100) return;
    this._trackHeight = track;
    // La barre de lecture prend un peu de place, sans faire changer de présentation.
    this._posterWidth = Math.max(100, width - (this._nowState() ? Math.round((90 / count) * (2 / 3)) : 0));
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
  async _open(item, pick) {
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
    const list = el("div");
    sheet.append(top, summary, actions, list, file);
    if (pick) {
      const head = el("div", "pick");
      head.appendChild(el("span", null, pick.text));
      if (pick.libs.length > 1) {
        for (const lib of [{ entry_id: "", name: "Tout" }, ...pick.libs]) {
          const chip = el("button", "chip" + ((this._randomLib || "") === lib.entry_id ? " on" : ""), lib.name);
          chip.addEventListener("click", () => {
            this._randomLib = lib.entry_id;
            this._random();
          });
          head.appendChild(chip);
        }
      }
      sheet.prepend(head);
      const again = iconButton("btn", "dice", "Un autre");
      again.addEventListener("click", () => this._random());
      actions.prepend(again);
    }

    let detail;
    try {
      detail = await this._hass.callWS({ type: "jakeo/details", entry_id: item.entry_id, item_id: item.id });
    } catch (err) {
      summary.textContent = "Fiche indisponible.";
      return;
    }
    if (this._overlay !== overlay) return;

    const lines = [];
    const first = [];
    if (detail.released) first.push(`Sorti le ${new Date(detail.released + "T12:00:00").toLocaleDateString()}`);
    else if (detail.year) first.push(String(detail.year));
    if (detail.minutes) first.push(duration(detail.minutes));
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

    const canPlay = !!(detail.plex_key && this._config.player);
    const status = el("div", "status", "");
    const kind = detail.media_type === "show" ? "tvshow" : "movie";
    if (canPlay) {
      const state = this._hass.states[this._config.player];
      const name = (state && state.attributes.friendly_name) || this._config.player;
      const add = (label, target, primary) => {
        const button = el("button", primary ? "btn primary" : "btn", label);
        button.title = `Lire sur ${name}`;
        button.addEventListener("click", () => this._play(target, button, status));
        return button;
      };
      const buttons = [];
      if (detail.resume) {
        buttons.push(add(`▶ Reprendre ${detail.resume.label} · ${remaining(detail.resume.left)}`, { key: detail.resume.key, type: "episode", resume: true, offset: detail.resume.offset }, true));
      } else if (detail.progress) {
        buttons.push(add(`▶ Reprendre · ${remaining(detail.left)}`, { key: detail.plex_key, type: kind, resume: true, offset: detail.offset }, true));
        buttons.push(add("Depuis le début", { key: detail.plex_key, type: kind }));
      }
      if (detail.next) buttons.push(add(`${detail.resume ? "Épisode suivant" : "▶ Suite :"} ${detail.next.label}`, { key: detail.next.key, type: "episode" }, !detail.resume));
      if (!buttons.length) {
        // Une série se lance par son premier épisode non vu.
        const list = detail.episode_list || [];
        const first = kind === "tvshow" ? list.find((ep) => !ep.watched) || list[0] : null;
        buttons.push(add(first ? `▶ Lire ${first.label}` : "▶ Lire", first ? { key: first.key, type: "episode" } : { key: detail.plex_key, type: kind }, true));
      }
      actions.prepend(...buttons);
      actions.appendChild(status);
    }

    const episodes = detail.episode_list || [];
    if (episodes.length) {
      const seasons = [...new Set(episodes.map((ep) => ep.s))];
      const marked = (detail.resume || detail.next || {}).key;
      const current = episodes.find((ep) => ep.key === marked);
      let season = current ? current.s : seasons[0];
      const draw = () => {
        list.replaceChildren();
        if (seasons.length > 1) {
          const chips = el("div", "seasons");
          for (const n of seasons) {
            const done = episodes.filter((ep) => ep.s === n).every((ep) => ep.watched);
            const chip = el("button", "chip" + (n === season ? " on" : ""), `${n ? "Saison " + n : "Hors-série"}${done ? " ✓" : ""}`);
            chip.addEventListener("click", () => {
              season = n;
              draw();
            });
            chips.appendChild(chip);
          }
          list.appendChild(chips);
        } else {
          list.appendChild(el("div", "seasons"));
        }
        for (const ep of episodes.filter((e) => e.s === season)) {
          const row = el("div", "ep" + (ep.key === marked ? " next" : "") + (canPlay ? " playable" : ""));
          row.appendChild(el("span", "ok", ep.watched ? "✓" : ""));
          row.appendChild(el("span", "num", String(ep.e)));
          row.appendChild(el("span", "name", ep.title || ep.label));
          const parts = [];
          if (ep.minutes) parts.push(`${ep.minutes} min`);
          if (ep.left) parts.push(remaining(ep.left));
          row.appendChild(el("span", "dur", parts.join(" · ")));
          if (canPlay) {
            row.appendChild(el("span", "go", "▶"));
            row.addEventListener("click", () => this._play({ key: ep.key, type: "episode", resume: !!ep.left, offset: ep.offset }, null, status));
          }
          list.appendChild(row);
        }
      };
      draw();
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
  async _play(target, button, status) {
    const { player, launcher, launcher_source: source, scan_button: scan } = this._config;
    if (this._playing) return;
    this._playing = true;
    if (button) button.disabled = true;
    try {
      // L'appli Plex récente ne se laisse plus piloter : on lui envoie un lien par l'appareil.
      if (!this._available(player) && launcher && this._plexServer) {
        const inPlex = () => {
          const st = this._hass.states[launcher];
          return !!st && !["off", "standby", "unavailable"].includes(st.state) && (!source || st.attributes.app_id === source || st.attributes.source === source);
        };
        if (!inPlex()) {
          status.textContent = "Ouverture de Plex sur l'appareil…";
          await this._hass.callService("media_player", "turn_on", { entity_id: launcher }).catch(() => {});
          await sleep(1500);
          if (source) await this._hass.callService("media_player", "select_source", { entity_id: launcher, source }).catch(() => {});
          for (let i = 0; i < 15 && !inPlex(); i++) await sleep(2000);
          if (!inPlex()) throw new Error("Plex ne s'est pas ouvert sur l'appareil.");
          // Un lien reçu avant que Plex ait rejoint le serveur est refusé.
          status.textContent = "Plex se connecte au serveur…";
          await sleep(13000);
        }
        status.textContent = "Lancement…";
        const action = target.type === "tvshow" ? "details_tv" : "play";
        const request = { type: "jakeo/play", entity_id: launcher, key: String(target.key), action };
        // Reprise : la position connue de Plex part avec le lien.
        if (action === "play" && target.resume && target.offset > 0) request.offset = Math.floor(target.offset);
        await this._hass.callWS(request);
        status.textContent = action === "play" ? "Lecture lancée." : "Fiche ouverte sur l'appareil.";
        return;
      }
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
        if (!this._available(player)) {
          throw new Error("Plex est ouvert, mais il ne se laisse pas piloter depuis Home Assistant.");
        }
      }
      status.textContent = "Lancement…";
      const send = (id) => this._hass.callService("media_player", "play_media", {
        entity_id: player, media_content_type: target.type, media_content_id: id,
      });
      if (target.resume) {
        // Reprise là où la lecture s'était arrêtée ; à défaut, lecture simple.
        await send(JSON.stringify({ plex_key: Number(target.key), resume: 1 })).catch(() => send(String(target.key)));
      } else {
        await send(String(target.key));
      }
      status.textContent = "Lecture lancée.";
    } catch (err) {
      status.textContent = (err && err.message) || "Lecture impossible.";
    } finally {
      this._playing = false;
      if (button) button.disabled = false;
    }
  }

  getCardSize() {
    return 8;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6 };
  }
}

/* Carte « Jakeo YouTube » : les vidéos des chaînes suivies, dans l'ordre de publication. */
const YT_STYLE = `
  .hero.wide .art { aspect-ratio: 16 / 9; }
  .vid { flex: 0 0 var(--video-width, 205px); min-width: 0; cursor: pointer; scroll-snap-align: start; }
  .thumb { position: relative; aspect-ratio: 16 / 9; border-radius: 16px; overflow: hidden;
    background: var(--secondary-background-color); }
  .thumb img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .vt { margin-top: 11px; font-size: 14px; font-weight: 500; line-height: 1.3; min-height: 2.6em; overflow: hidden;
    display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow-wrap: anywhere; }
  .vm { margin-top: 3px; font-size: 14px; line-height: 1.3; color: var(--secondary-text-color);
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .vm.playing { color: #f5b62b; }
  .chans { display: flex; gap: 8px; overflow-x: auto; margin: 0 calc(var(--edge) * -1); padding: 3px var(--edge); scrollbar-width: none; }
  .chans::-webkit-scrollbar { display: none; }
  .chan { flex: 0 0 auto; }
  .chan:not(.all), .who { padding-left: 7px; }
  .round { width: 30px; height: 30px; border-radius: 50%; flex: none; object-fit: cover;
    display: inline-flex; align-items: center; justify-content: center; color: #fff;
    font-size: 13px; font-weight: 600; }
  .who { border-color: var(--violet); background: #1d1733; }
  .by { flex: none; width: 92px; display: flex; flex-direction: column; align-items: center; gap: 4px;
    font-size: 13px; line-height: 1.2; }
  .by > span:last-child { max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .by .round { width: 46px; height: 46px; padding: 3px; box-sizing: content-box; border: 3px solid var(--c);
    background-clip: content-box; font-size: 18px; }
  .narrow .by { width: 78px; }
  .narrow .by .round { width: 38px; height: 38px; }
  .menu { position: absolute; left: 12px; z-index: 150; min-width: 220px; padding: 6px;
    border-radius: 20px; background: #171421;
    border: 1px solid var(--divider-color); box-shadow: 0 14px 34px rgba(0,0,0,.6); }
  .menu button { display: flex; align-items: center; gap: 10px; width: 100%; min-height: 46px; padding: 0 10px;
    border: 0; border-radius: 14px; background: none; cursor: pointer; font: inherit;
    font-size: 15px; color: var(--primary-text-color); text-align: left; }
  .menu button.on { background: #2b2545; }
  .vid.done .thumb img { opacity: .45; }
  .sheet .video { border-radius: 18px; overflow: hidden; aspect-ratio: 16 / 9; background: #222; margin-bottom: 16px; }
  .sheet .video img { width: 100%; height: 100%; object-fit: cover; display: block; }
`;

const YT_POLL = 10 * 60 * 1000;

function when(published, now) {
  const date = new Date(published);
  const day = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()).getTime();
  const days = Math.round((day(now) - day(date)) / 86400000);
  const hour = date.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
  if (days <= 0) return `aujourd'hui ${hour}`;
  if (days === 1) return `hier ${hour}`;
  const options = { day: "numeric", month: "short" };
  if (date.getFullYear() !== now.getFullYear()) options.year = "numeric";
  return date.toLocaleDateString("fr-FR", options);
}

/* Ancienneté d'une vidéo ; au-delà d'un mois, sa date. */
function ago(published, now) {
  const minutes = Math.max(1, Math.floor((now.getTime() - Date.parse(published)) / 60000));
  if (minutes < 60) return `Il y a ${minutes} min`;
  if (minutes < 1440) return `Il y a ${Math.floor(minutes / 60)} h`;
  if (minutes < 31 * 1440) return `Il y a ${Math.floor(minutes / 1440)} j`;
  return when(published, now);
}

class JakeoYoutubeCard extends JakeoCard {
  static getStubConfig() {
    return {};
  }

  static getConfigForm() {
    return withDefaults({
      schema: [
        { name: "title", selector: { text: {} } },
        { name: "account", selector: { text: {} } },
        { name: "hero", selector: { boolean: {} } },
        { name: "max", selector: { number: { min: 5, max: 300, mode: "box" } } },
        { name: "days", selector: { number: { min: 0, max: 365, mode: "box", unit_of_measurement: "j" } } },
        { name: "video_width", selector: { number: { min: 120, max: 400, mode: "box", unit_of_measurement: "px" } } },
        { name: "show_search", selector: { boolean: {} } },
        { name: "show_random", selector: { boolean: {} } },
        { name: "show_refresh", selector: { boolean: {} } },
        { name: "show_player", selector: { boolean: {} } },
        { name: "launcher", selector: { entity: { domain: "media_player" } } },
        { name: "app", selector: { select: { mode: "dropdown", custom_value: true, options: YT_APPS } } },
        { name: "volume", selector: { entity: { domain: "media_player" } } },
        { name: "player", selector: { entity: { domain: "media_player", integration: "plex" } } },
        { name: "sessions", selector: { entity: { domain: "sensor", integration: "plex" } } },
      ],
      computeLabel: (schema) =>
        ({
          title: "Titre de la carte",
          account: "Compte YouTube imposé (vide = choix sur la carte)",
          hero: "Carrousel des dernières vidéos",
          max: "Nombre maximum de vidéos par bande",
          days: "Carrousel et « Abonnements » : vidéos des derniers jours (0 = toutes)",
          video_width: "Largeur d'une vignette",
          show_search: "Afficher la recherche",
          show_refresh: "Afficher le bouton « Actualiser »",
          show_random: "Afficher le bouton « Au hasard »",
          show_player: "Afficher la barre de lecture",
          launcher: "Appareil Android TV / Fire TV pour « Lire sur la télé »",
          app: "Application pour « Lire sur la télé »",
          volume: "Appareil du son (enceintes, ampli, télé) pour le volume de la barre de lecture",
          player: "Lecteur Plex, pour la barre de lecture pendant un film",
          sessions: "Capteur du serveur Plex (titre en cours dans la barre de lecture)",
        })[schema.name],
    }, YT_DEFAULTS);
  }

  setConfig(config) {
    this._config = {
      ...YT_DEFAULTS, ...config,
    };
    this._config.app = this._config.app || YT_DEFAULTS.app;
    // Sans relecture de l'appareil, la barre n'apparaît que lorsqu'il est dans l'appli YouTube.
    this._config.launcher_source = this._config.app;
    this._channel = "";
    this._query = this._query || "";
    try {
      this._account = window.localStorage.getItem("jakeo-youtube-account") || "";
      // Les vidéos sorties depuis la visite précédente portent « Nouveau ».
      const seen = Number(window.localStorage.getItem("jakeo-youtube-seen"));
      this._since = seen || Date.now() - 86400000;
      window.localStorage.setItem("jakeo-youtube-seen", String(Date.now()));
    } catch (err) {
      this._account = this._account || "";
      this._since = this._since || Date.now() - 86400000;
    }
    this._build();
  }

  connectedCallback() {
    this._subscribe();
    this._subscribeNow();
    if (!this._onResize) this._onResize = () => this._renderGrid();
    window.addEventListener("resize", this._onResize);
    if (!this._poll) this._poll = setInterval(() => this._load(false), YT_POLL);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._poll);
    this._poll = null;
  }

  _subscribe() {
    if (this._data || this._loading || !this._hass || !this.isConnected) return;
    this._load(false);
  }

  async _load(refresh) {
    if (this._loading || !this._hass) return;
    this._loading = true;
    let done = false;
    try {
      const data = await this._hass.callWS({ type: "jakeo/youtube", refresh });
      this._data = data;
      this._server = data.version;
      this._error = null;
      done = true;
    } catch (err) {
      if (!this._data) this._error = (err && err.message) || "Intégration Jakeo indisponible";
    } finally {
      this._loading = false;
      this._refresh();
    }
    return done;
  }

  _build() {
    const root = this.shadowRoot;
    root.replaceChildren();
    root.append(el("style", null, STYLE), el("style", null, YT_STYLE));
    const card = el("ha-card");
    root.appendChild(card);

    this._header = el("div", "header");
    this._header.append(el("div", "title", this._config.title || ""));
    this._header.style.display = this._config.title ? "" : "none";

    this._toolbar = el("div", "toolbar");
    this._searchEl = el("input", "search");
    this._searchEl.type = "search";
    this._searchEl.setAttribute("aria-label", "Rechercher");
    this._searchEl.placeholder = "Rechercher une vidéo ou une chaîne…";
    this._searchEl.value = this._query;
    this._searchEl.addEventListener("input", () => {
      this._query = this._searchEl.value;
      this._renderGrid();
    });
    this._refreshEl = iconButton("chip", "sync", "Actualiser");
    this._refreshEl.title = "Relire les dernières vidéos des chaînes";
    this._refreshEl.addEventListener("click", () => this._busy("Actualisation impossible", async () => {
      while (this._loading) await sleep(200); // une relecture automatique peut être en cours
      if (!(await this._load(true))) throw new Error("relecture impossible");
      const failed = this._data.failed || 0;
      return failed ? `${failed} chaîne${failed > 1 ? "s" : ""} sans réponse` : "À jour";
    }));
    this._seenEl = el("button", "chip", "Vues");
    this._seenEl.title = "Afficher aussi les vidéos déjà vues";
    this._seenEl.addEventListener("click", () => {
      this._showSeen = !this._showSeen;
      this._refresh();
    });
    this._whoEl = el("button", "chip who");
    this._whoEl.addEventListener("click", () => this._toggleMenu());
    this._randomEl = iconButton("chip", "dice", "Au hasard");
    this._randomEl.title = "Une vidéo au hasard parmi celles que vous n'avez pas vues";
    this._randomEl.addEventListener("click", () => this._randomVideo());
    const chips = el("div", "chips");
    chips.append(this._whoEl, this._seenEl, this._randomEl, this._refreshEl);
    this._toolbar.append(this._searchEl, chips);

    this._body = el("div");
    this._banner = el("div", "banner");
    this._banner.style.display = "none";
    this._banner.appendChild(el("span", null, "La carte a été mise à jour."));
    const reload = el("button", "btn primary", "Recharger");
    reload.addEventListener("click", () => window.location.reload());
    this._banner.appendChild(reload);
    this._now = el("div", "now");
    this._now.style.display = "none";
    this._nowSig = null;
    this._vol = el("div", "vol");
    this._vol.style.display = "none";
    card.append(this._banner, this._header, this._toolbar, this._body, this._now, this._vol);
    this._card = card;
    this._refresh();
  }

  /* Comptes proposés : celui de la configuration s'il est imposé, sinon tous. */
  _accounts() {
    const all = (this._data && this._data.accounts) || [];
    const wanted = this._config.account && fold(String(this._config.account));
    if (!wanted) return all;
    const forced = all.filter((account) => account.id === this._config.account || fold(account.title) === wanted);
    return forced.length ? forced : all;
  }

  /* Compte affiché : le dernier choisi sur cet appareil, sinon celui de l'utilisateur. */
  _current(accounts) {
    if (this._account === "*" && accounts.length > 1) return null;
    const saved = accounts.find((account) => account.id === this._account);
    if (saved) return saved;
    const user = this._hass && this._hass.user && fold(this._hass.user.name || "").split(" ")[0];
    return (user && accounts.find((account) => fold(account.title).includes(user))) || accounts[0];
  }

  _round(label, picture) {
    if (picture) {
      const img = el("img", "round");
      img.src = picture;
      img.alt = "";
      img.loading = "lazy";
      img.referrerPolicy = "no-referrer";
      return img;
    }
    const dot = el("span", "round", (label || "?").trim().charAt(0).toUpperCase());
    dot.style.background = `hsl(${hue(label || "")} 45% 38%)`;
    return dot;
  }

  _toggleMenu() {
    if (this._menu) {
      this._menu.remove();
      this._menu = null;
      return;
    }
    const accounts = this._accounts();
    const current = this._current(accounts);
    const menu = el("div", "menu");
    menu.style.top = `${this._toolbar.offsetTop + this._toolbar.offsetHeight - 6}px`;
    const add = (id, label, on) => {
      const row = el("button", on ? "on" : "");
      row.append(this._round(id === "*" ? "∞" : label), el("span", null, label));
      row.addEventListener("click", () => {
        this._account = id;
        this._channel = "";
        try {
          window.localStorage.setItem("jakeo-youtube-account", id);
        } catch (err) { /* stockage indisponible */ }
        this._toggleMenu();
        this._refresh();
      });
      menu.appendChild(row);
    };
    for (const account of accounts) add(account.id, account.title, current === account);
    add("*", "Tous", current === null);
    this._menu = menu;
    this._card.appendChild(menu);
  }

  _refresh() {
    if (!this._body) return;
    const accounts = this._accounts();
    this._banner.style.display = this._server && this._server !== CARD_VERSION ? "" : "none";
    this._toolbar.style.display = !this._error && accounts.length ? "" : "none";
    this._searchEl.style.display = this._config.show_search ? "" : "none";
    this._refreshEl.style.display = this._config.show_refresh ? "" : "none";
    this._seen = new Set((this._data && this._data.seen) || []);
    this._seenEl.style.display = this._seen.size ? "" : "none";
    this._randomEl.style.display = this._config.show_random ? "" : "none";
    this._seenEl.className = "chip" + (this._showSeen ? " on" : "");
    const current = this._current(accounts);
    this._whoEl.style.display = accounts.length > 1 ? "" : "none";
    const name = current ? current.title : "Tous";
    this._whoEl.replaceChildren(this._round(current ? name : "∞"), el("span", null, `${name} ▾`));
    this._renderGrid();
    this._updateNow();
  }

  _onSeenChanged() {
    this._load(false);
  }

  /* Une vidéo au hasard parmi celles du compte affiché, de préférence pas encore vues. */
  _randomVideo() {
    if (!this._data) return;
    const accounts = this._accounts();
    const current = this._current(accounts);
    const channels = new Map();
    for (const account of current ? [current] : accounts) {
      for (const channel of account.channels) channels.set(channel.id, channel);
    }
    const mine = this._data.videos.filter((video) => channels.has(video.channel));
    const seen = this._seen || new Set();
    const unseen = mine.filter((video) => !seen.has(video.id));
    let pool = unseen.length ? unseen : mine;
    if (!pool.length) return;
    // Pas deux fois de suite la même, tant qu'il y a le choix.
    if (pool.length > 1) pool = pool.filter((video) => video.id !== this._lastRandom);
    const video = pool[Math.floor(Math.random() * pool.length)];
    this._lastRandom = video.id;
    const count = unseen.length || mine.length;
    this._openVideo(video, channels.get(video.channel), `Au hasard · parmi ${count} vidéo${count > 1 ? "s" : ""}${unseen.length ? ` non vue${count > 1 ? "s" : ""}` : ""}`);
  }

  /* Une vidéo joue si la télé affiche son titre ; l'auteur départage deux titres identiques. */
  _videoPlaying(video, channel) {
    const now = this._nowInfo;
    if (!now || fold(now.title) !== fold(video.title)) return false;
    return !now.artist || !channel || fold(now.artist) === fold(channel.title);
  }

  _video(video, channels, now, eager) {
    const seen = this._seen && this._seen.has(video.id);
    const cell = el("div", seen ? "vid done" : "vid");
    const thumb = el("div", "thumb");
    thumb.appendChild(this._thumb(video, eager));
    const channel = channels.get(video.channel);
    if (seen) {
      const mark = el("div", "seen", "✓");
      mark.title = "Vue";
      thumb.appendChild(mark);
    } else if (Date.parse(video.published) > this._since) thumb.appendChild(el("div", "badge", "Nouveau"));
    const playing = this._videoPlaying(video, channel);
    if (playing) thumb.classList.add("lit");
    cell.append(thumb, el("div", "vt", video.title), playing ? el("div", "vm playing", this._playingText())
      : el("div", "vm", `${channel ? channel.title : ""} · ${when(video.published, now)}`));
    cell.title = video.title;
    cell.addEventListener("click", () => this._openVideo(video, channel));
    return cell;
  }

  _thumb(video, eager, large) {
    const img = el("img");
    img.alt = "";
    if (!eager) img.loading = "lazy";
    img.crossOrigin = "anonymous"; // pour lire la couleur dominante du carrousel
    img.referrerPolicy = "no-referrer";
    // La grande vignette est en 4:3 avec des bandes noires, que le cadrage 16:9 coupe.
    img.src = `https://i.ytimg.com/vi/${video.id}/${large ? "hqdefault" : "mqdefault"}.jpg`;
    return img;
  }

  _strip(title, count, videos, channels, now) {
    const section = el("div", "section panel");
    const head = el("div", "section-head");
    head.append(el("div", "section-title", title), el("div", "count", count));
    const row = el("div", "grid row");
    row.style.setProperty("--video-width", `${this._config.video_width}px`);
    for (const video of videos.slice(0, this._config.max)) row.appendChild(this._video(video, channels, now));
    section.append(head, row);
    return section;
  }

  _renderGrid() {
    if (!this._body) return;
    this._narrow();
    if (this._error) return this._message(this._error);
    if (!this._data) return this._message("Chargement…");
    const accounts = this._accounts();
    if (!accounts.length) {
      return this._message("Aucun compte YouTube : ajoutez l'intégration « YouTube » de Home Assistant et cochez-y vos chaînes.");
    }
    const current = this._current(accounts);
    const channels = new Map();
    for (const account of current ? [current] : accounts) {
      for (const channel of account.channels) channels.set(channel.id, channel);
    }
    if (!channels.size) return this._message("Aucune chaîne suivie sur ce compte : cochez des chaînes dans l'intégration « YouTube ».");
    const now = new Date();
    const query = fold(this._query.trim());
    const mine = this._data.videos.filter((video) => channels.has(video.channel));
    // Le fil ne garde que les derniers jours ; la recherche et « Par chaîne » voient tout.
    const days = Number(this._config.days) || 0;
    const seen = this._seen || new Set();
    const oldest = days > 0 ? now.getTime() - days * 86400000 : 0;
    const videos = query
      ? mine.filter((video) => fold(video.title).includes(query) || fold(channels.get(video.channel).title).includes(query))
      : mine.filter((video) => Date.parse(video.published) >= oldest
        && (this._showSeen || !seen.has(video.id) || this._videoPlaying(video, channels.get(video.channel))));
    const plural = (n) => `${n} vidéo${n > 1 ? "s" : ""}`;
    const parts = [];

    let hero = null;
    if (this._config.hero && !query && videos.length) {
      hero = this._videoHero(videos.slice(0, 10), channels, now);
      parts.push(hero);
    }
    if (!videos.length) {
      const none = !mine.length ? "Aucune vidéo pour l'instant : les flux des chaînes n'ont pas répondu." : `Aucune vidéo à voir sur ces ${days} derniers jours.`;
      parts.push(el("div", "empty", query ? "Aucune vidéo ne correspond à cette recherche." : none));
    } else {
      parts.push(this._strip(query ? "Résultats" : "Abonnements", query ? plural(videos.length) : this._narrow() ? "par date" : "dans l'ordre de publication", videos, channels, now));
    }
    if (!query && mine.length) parts.push(this._byChannel(mine, channels, now, plural));
    this._body.replaceChildren(...parts);
    if (hero) hero._start();
  }

  /* Une bulle par chaîne ; sans choix, la dernière vidéo de chacune. */
  _byChannel(videos, channels, now, plural) {
    const latest = new Map();
    for (const video of videos) if (!latest.has(video.channel)) latest.set(video.channel, video);
    // Les bulles dans l'ordre alphabétique, sans tenir compte des majuscules ni des accents.
    const order = [...channels.keys()].sort((a, b) =>
      channels.get(a).title.localeCompare(channels.get(b).title, "fr", { sensitivity: "base", numeric: true }));
    if (this._channel && !channels.has(this._channel)) this._channel = "";
    const shown = this._channel ? videos.filter((video) => video.channel === this._channel) : [...latest.values()];
    const title = this._channel ? channels.get(this._channel).title : "Par chaîne";
    const section = this._strip(title, this._channel ? plural(shown.length) : this._narrow() ? "de A à Z" : "la dernière vidéo de chacune", shown, channels, now);
    const chips = el("div", "chans");
    const add = (id, label, picture) => {
      const chip = el("button", `chip chan${id ? "" : " all"}${this._channel === id ? " on" : ""}`);
      if (id) chip.appendChild(this._round(label, picture));
      chip.appendChild(el("span", null, label));
      chip.addEventListener("click", () => {
        this._channel = id;
        this._chanScroll = chips.scrollLeft;
        this._renderGrid();
      });
      chips.appendChild(chip);
    };
    add("", "Toutes");
    for (const id of order) add(id, channels.get(id).title, channels.get(id).picture);
    section.insertBefore(chips, section.lastChild);
    requestAnimationFrame(() => (chips.scrollLeft = this._chanScroll || 0));
    return section;
  }

  _videoHero(videos, channels, now) {
    const box = el("div", "hero wide panel");
    const room = (this._card && this._card.clientWidth) || 800;
    const narrow = this._narrow();
    // La vignette du centre laisse voir ses voisines ; la hauteur en découle.
    const width = Math.round(narrow ? Math.min(270, room * 0.7) : Math.min(400, room * 0.5));
    box.style.setProperty("--track-h", `${Math.round(((width - 20) * 9) / 16 + 64)}px`);
    box.style.setProperty("--hero-w", `${width}px`);
    const head = el("div", "section-head");
    head.append(el("div", "section-title", "Dernières vidéos"), el("div", "count", narrow ? `${videos.length} récente${videos.length > 1 ? "s" : ""}` : "les plus récentes d'abord"));
    box.appendChild(head);
    const entries = videos.map((video) => {
      const channel = channels.get(video.channel);
      const art = el("div", "art");
      art.appendChild(this._thumb(video, true, true));
      if (Date.parse(video.published) > this._since) art.appendChild(el("div", "badge", "Nouveau"));
      return { art, title: video.title, lit: this._videoPlaying(video, channel), open: () => this._openVideo(video, channel) };
    });
    const info = (at) => {
      const video = videos[at];
      const channel = channels.get(video.channel);
      const play = this._config.launcher ? iconButton("btn primary", "play", `Lire sur ${this._launcherName()}`)
        : iconButton("btn primary", "info", "Voir la fiche");
      play.addEventListener("click", async () => {
        if (!this._config.launcher) return this._openVideo(video, channel);
        await this._playVideo(video, play, this._launchStatus());
        if (this._drawHero) this._drawHero();
      });
      let by = null;
      if (channel) {
        by = el("div", "by");
        by.style.setProperty("--c", COLORS[at % COLORS.length]);
        by.append(this._round(channel.title, channel.picture), el("span", null, channel.title));
      }
      return this._infoRow(ago(video.published, new Date()), video.title, this._videoPlaying(video, channel), play, by);
    };
    return this._carousel(box, entries, `yt|${videos.map((video) => video.id).join(",")}`, width, info);
  }

  _launcherName() {
    const st = this._hass && this._hass.states[this._config.launcher];
    return (st && st.attributes.friendly_name) || "la télé";
  }

  _openVideo(video, channel, random) {
    this._close();
    const overlay = el("div", "overlay");
    const sheet = el("div", "sheet");
    overlay.addEventListener("click", (ev) => {
      if (ev.target === overlay) this._close();
    });
    const picture = el("div", "video");
    picture.appendChild(this._thumb(video, true, true));
    const facts = [channel ? channel.title : "", new Date(video.published).toLocaleString("fr-FR", { dateStyle: "long", timeStyle: "short" })];
    if (typeof video.views === "number") facts.push(`${video.views.toLocaleString("fr-FR")} vues`);
    const actions = el("div", "actions");
    const status = el("div", "status");
    const launcher = this._config.launcher;
    if (launcher) {
      const play = iconButton("btn primary", "play", `Lire sur ${this._launcherName()}`);
      play.addEventListener("click", () => this._playVideo(video, play, status));
      actions.appendChild(play);
    }
    const open = el("a", `btn${launcher ? "" : " primary"}`, "Ouvrir dans YouTube");
    open.href = `https://www.youtube.com/watch?v=${video.id}`;
    open.target = "_blank";
    open.rel = "noopener noreferrer";
    open.style.textDecoration = "none";
    const seen = this._seen && this._seen.has(video.id);
    const mark = el("button", "btn", seen ? "Remettre dans le fil" : "✓ Marquer comme vue");
    mark.addEventListener("click", async () => {
      mark.disabled = true;
      try {
        await this._hass.callWS({ type: "jakeo/youtube_seen", video_id: video.id, seen: !seen });
        this._close();
        await this._load(false);
      } catch (err) {
        status.textContent = (err && err.message) || "Marquage impossible.";
        mark.disabled = false;
      }
    });
    const close = el("button", "btn", "Fermer");
    close.addEventListener("click", () => this._close());
    actions.append(open, mark);
    if (random) {
      const again = iconButton("btn", "dice", "Une autre");
      again.addEventListener("click", () => this._randomVideo());
      actions.appendChild(again);
    }
    actions.append(close, status);
    sheet.append(picture);
    if (random) sheet.appendChild(el("div", "meta", random));
    sheet.append(el("h2", null, video.title), el("div", "meta", facts.filter(Boolean).join(" · ")), actions);
    overlay.appendChild(sheet);
    this._overlay = overlay;
    this._card.appendChild(overlay);
  }

  /* Compte d'où vient la vidéo : celui affiché ; avec « Tous », le seul qui suit cette chaîne. */
  _accountOf(video) {
    const accounts = this._accounts();
    const current = this._current(accounts);
    if (current) return current.id;
    const followers = accounts.filter((account) => account.channels.some((channel) => channel.id === video.channel));
    return followers.length === 1 ? followers[0].id : undefined;
  }

  /* Envoie la vidéo à l'appli YouTube de l'appareil, allumé au besoin. */
  async _playVideo(video, button, status) {
    const launcher = this._config.launcher;
    if (this._playing) return;
    this._playing = true;
    button.disabled = true;
    try {
      const asleep = () => {
        const st = this._hass.states[launcher];
        return !st || ["off", "standby", "unavailable"].includes(st.state);
      };
      if (asleep()) {
        status.textContent = "Allumage de l'appareil…";
        await this._hass.callService("media_player", "turn_on", { entity_id: launcher }).catch(() => {});
        for (let i = 0; i < 10 && asleep(); i++) await sleep(1500);
        if (asleep()) throw new Error("L'appareil ne répond pas.");
      }
      status.textContent = "Lancement…";
      const message = { type: "jakeo/youtube_play", entity_id: launcher, video_id: video.id, app: this._config.app };
      const account = this._accountOf(video);
      if (account) message.account = account;
      const sent = await this._hass.callWS(message);
      this._launched = video.title;
      status.textContent = sent && sent.account ? `Vidéo envoyée, avec le compte ${sent.account}.` : "Vidéo envoyée à l'appareil.";
    } catch (err) {
      status.textContent = (err && err.message) || "Lecture impossible.";
    } finally {
      this._playing = false;
      button.disabled = false;
    }
  }

  /* Titre affiché dans la barre de lecture quand l'appareil n'en donne pas. */
  _sessionTitle() {
    return super._sessionTitle() || this._launched || "";
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6 };
  }
}

if (!customElements.get("jakeo-card")) {
  customElements.define("jakeo-card", JakeoCard);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: "jakeo-card",
    name: "Jakeo",
    description: "Mur d'affiches de vos films et séries",
    preview: false,
  });
  // Ancien nom de la carte : les tableaux de bord existants continuent de s'afficher.
  if (!customElements.get("bibliotheque-card")) customElements.define("bibliotheque-card", class extends JakeoCard {});
  customElements.define("jakeo-youtube-card", JakeoYoutubeCard);
  window.customCards.push({
    type: "jakeo-youtube-card",
    name: "Jakeo YouTube",
    description: "Les dernières vidéos de vos abonnements, dans l'ordre de publication",
    preview: false,
  });
  console.info(`%c JAKEO-CARD %c ${CARD_VERSION} `, "background:#3f51b5;color:#fff", "");
}
