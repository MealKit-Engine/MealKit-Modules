// Registry site: draws the list/search/filters from a single index.json, and module pages render docs/index.md at that version's commit.
// Addresses: #/ (list, ?q=&tag=&engine=), <name>/ (latest, ?tab=; its own page from tools/build_site.py, also reached by #/<name>),
// #/<name>@<version>. Hosted on GitHub Pages without a server.
"use strict";

// The site's folder. Fixed as the base, since a module's page changes the address without loading a new document
const ROOT = new URL(".", document.baseURI).href;
(document.querySelector("base") || document.head.appendChild(document.createElement("base"))).href = ROOT;

const app = document.getElementById("app");
let index = null;

const TEXT = {
  en: {
    menu: "Menu", language: "Language", download: "Download", docs: "Docs", modules: "Modules", registry: "Registry on GitHub",
    notice: "Every module is listed the same way; there are no official modules. CI does not review module code: read what you add.",
    lead: "Ready-made parts to add to your MealKit game.", register: "Register a module", search: "Search modules", tag: "Tag", engine: "Engine version",
    allTags: "All tags", anyEngine: "Any engine", withEngine: v => `Engine ${v}`, onEngine: v => `engine ${v}`,
    count: (n, all) => n === all ? `${n} modules` : `${n} of ${all} modules`, none: "No module matches.",
    unknown: n => `No module named "${n}". `, noVersion: (n, v) => `${n} has no version ${v}. `, latest: "Latest", all: "All modules", loading: "Loading…",
    noDocs: "No docs.", docsFailed: "Could not load the docs. ", openGitHub: "Open on GitHub", listFailed: "Could not load index.json.", docsLanguage: "",
    add: "Add to your project", copy: "Copy", copied: "Copied", addOther: "Or use File > Modules… in the editor, or the Modules tab in MkManager.",
    version: "This version", requires: "Requires ", source: "Source", versions: "Versions", author: "Author",
    groups: { combat: "Combat and stats", characters: "Characters", world: "World", interface: "Interface", match: "Match", "": "Other" },
    contents: { ui: "Ready-made UI", demo: "Editor demo", system: "Works in game.compose" }, alone: "No other modules needed", onPage: "On this page", tags: "Tags",
    related: "Works well with ", kits: { combat: "Combat set", match: "Match set" }, kitAdd: "Adds all of them, already connected:", play: "Play", pause: "Pause", demo: "Editor demo",
    tested: v => `Tested with engine ${v}`, lacks: "Preview. This page still lacks:", lacksNothing: "Preview. This page has everything.",
    sections: "Module docs", overview: "Overview", guide: "Guide", reference: "Reference",
  },
  ko: {
    menu: "메뉴", language: "언어", download: "다운로드", docs: "문서", modules: "모듈", registry: "GitHub의 레지스트리",
    notice: "모든 모듈을 똑같이 싣습니다. 공식 모듈은 없습니다. CI는 모듈 코드를 검토하지 않으니, 추가할 코드를 직접 읽어 보세요.",
    lead: "MealKit 게임에 바로 붙이는 부품입니다.", register: "모듈 등록", search: "모듈 검색", tag: "태그", engine: "엔진 버전",
    allTags: "모든 태그", anyEngine: "모든 엔진", withEngine: v => `엔진 ${v}`, onEngine: v => `엔진 ${v}`,
    count: (n, all) => n === all ? `모듈 ${n}개` : `모듈 ${all}개 중 ${n}개`, none: "맞는 모듈이 없습니다.",
    unknown: n => `"${n}" 모듈이 없습니다. `, noVersion: (n, v) => `${n}에 ${v} 버전이 없습니다. `, latest: "최신 버전", all: "모든 모듈", loading: "불러오는 중…",
    noDocs: "문서가 없습니다.", docsFailed: "문서를 불러오지 못했습니다. ", openGitHub: "GitHub에서 열기", listFailed: "index.json을 불러오지 못했습니다.", docsLanguage: "이 모듈의 문서는 영어로만 있습니다.",
    add: "프로젝트에 추가", copy: "복사", copied: "복사됨", addOther: "에디터의 파일 > 모듈…이나 MkManager의 모듈 탭에서도 추가할 수 있습니다.",
    version: "이 버전", requires: "필요한 모듈: ", source: "소스", versions: "버전", author: "만든 이",
    groups: { combat: "전투와 능력치", characters: "캐릭터", world: "월드", interface: "인터페이스", match: "매치", "": "기타" },
    contents: { ui: "UI 포함", demo: "에디터 데모", system: "game.compose에서 사용 가능" }, alone: "다른 모듈 필요 없음", onPage: "이 페이지에서", tags: "태그",
    related: "함께 쓰기 좋은 모듈: ", kits: { combat: "전투 세트", match: "매치 세트" }, kitAdd: "서로 연결된 상태로 한 번에 추가합니다:", play: "재생", pause: "일시 정지", demo: "에디터 데모",
    tested: v => `엔진 ${v}에서 테스트됨`, lacks: "미리보기입니다. 이 페이지에 아직 없는 것:", lacksNothing: "미리보기입니다. 빠진 것이 없습니다.",
    sections: "모듈 문서", overview: "개요", guide: "가이드", reference: "레퍼런스",
  },
};

// ?lang= (links from the docs and the main site), then the choice kept in mk-lang (shared with the main site), then the browser's language
function pickLanguage() {
  const asked = new URLSearchParams(location.search).get("lang");
  if (TEXT[asked]) { keepLanguage(asked); const rest = new URLSearchParams(location.search); rest.delete("lang"); history.replaceState(null, "", location.pathname + (rest.size ? "?" + rest : "") + location.hash); return asked; }
  let kept = null;
  try { kept = localStorage.getItem("mk-lang"); } catch {}
  return TEXT[kept] ? kept : (navigator.language || "en").startsWith("ko") ? "ko" : "en";
}
function keepLanguage(l) { try { localStorage.setItem("mk-lang", l); } catch {} }

let lang = pickLanguage(), t = TEXT[lang];
function applyLanguage() {
  t = TEXT[lang];
  document.documentElement.lang = lang;
  for (const e of document.querySelectorAll("[data-text]")) e.textContent = t[e.dataset.text];
  for (const e of document.querySelectorAll("[data-label]")) { e.setAttribute("aria-label", t[e.dataset.label]); if (e.tagName === "SUMMARY") e.title = t[e.dataset.label]; }
  for (const a of document.querySelectorAll("[data-lang]")) a.dataset.lang === lang ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current");
  const site = "https://mealkit-engine.github.io/" + (lang === "ko" ? "ko/" : "");
  document.getElementById("home").href = site;
  document.getElementById("download").href = site + "download/";
  document.getElementById("docs").href = `https://mealkit.readthedocs.io/${lang}/latest/`;
}

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k === "onclick" || k === "oninput" || k === "onchange") e[k] = v;
    else if (v !== undefined && v !== null && v !== false) e.setAttribute(k, v);
  }
  for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined) e.append(k);
  return e;
}

function engineKey(v) { return v.split(".").map(Number); }
function cmpEngine(a, b) { const x = engineKey(a), y = engineKey(b); return x[0] - y[0] || x[1] - y[1] || (x[2] || 0) - (y[2] || 0); }
// A version listed with 0.9 is for every 0.9 engine, one with 0.9.74 for 0.9 engines from 0.9.74 on. The filter 0.9 finds both
function runsOn(needs, engine) {
  const n = engineKey(needs), e = engineKey(engine);
  return n[0] === e[0] && n[1] === e[1] && (e.length < 3 || (n[2] || 0) <= e[2]);
}
function engines(m) { return [...new Set(m.versions.map(v => v.engine))]; }

// Module icon keywords (MealKit-Contract docs/CONTRACT.md "Module icons"): icon, else the first tag that is one, else the name. Pictures: icons.svg
const ICONS = new Set(["gameplay", "game", "timer", "combat", "health", "ai", "map", "save", "ui", "audio", "render", "rhi", "camera", "physics", "net", "online",
  "input", "data", "asset", "scene", "debug", "tool", "editor", "settings", "loc", "feedback", "live", "session", "sim"]);
function badge(m) {
  const id = [m.icon, ...(m.tags || []).filter(t => t !== "engine"), m.name, m.name.split("-")[0]].find(w => ICONS.has(w)) || "module";
  const span = el("span", { class: "badge", "aria-hidden": "true" });
  span.innerHTML = `<svg class="icon"><use href="icons.svg#${id}"/></svg>`;  // id is from the fixed list above
  return span;
}

// "owner/repo" → file URL at that commit (raw) and the human-facing URL (blob)
// files: the folder of a module shown by tools/preview_module.py, which is on no server yet
function rawUrl(m, commit, path) { return m.files && commit === m.versions[0].commit ? ROOT + m.files + path : m.repo.replace("https://github.com/", "https://raw.githubusercontent.com/") + `/${commit}/${path}`; }
// The module's own cover or clip, else the one the registry made from its demo (tools/make_clips.py)
function picture(m, kind) { return m.made?.[kind] ? ROOT + m.made[kind] : m[kind] ? rawUrl(m, m.versions[0].commit, m[kind]) : ""; }
function blobUrl(m, commit, path) { return `${m.repo}/blob/${commit}/${path}`; }

// The list picture: the module's cover.png, else the corner of its demo.png where the demo draws, else its icon
function cover(m) {
  const box = el("div", { class: "cover" }), icon = badge(m);
  const src = picture(m, "cover");
  if (!src) { box.append(icon); return box; }
  const img = el("img", { src, alt: "", loading: "lazy", class: src.endsWith("/demo.png") ? "demo" : null });
  img.addEventListener("error", () => img.replaceWith(icon));
  box.append(img);
  return box;
}

// module.txt has summary.ko and features.ko beside the English ones; without them the English text is shown
const summaryOf = m => m.text?.[lang]?.summary || m.summary;
const featuresOf = m => m.text?.[lang]?.features || m.features || [];

// The engine's module kits (tools/kits/<name>/kit.txt) and the command that adds one
const KITS = {
  combat: { modules: ["tags", "stats", "effects", "health"], add: "tools\\kit.ps1 add combat -Kind <object kind>" },
  match: { modules: ["matchflow", "screens", "camrig"], add: "tools\\kit.ps1 add match" },
};
const links = names => names.map(n => index.modules.find(x => x.name === n)).filter(Boolean).map((x, i) => [i ? ", " : "", el("a", { href: `${x.name}/` }, x.title)]);
function command(text) {
  return el("div", { class: "cmd" }, el("code", {}, text),
    el("button", { type: "button", onclick: e => navigator.clipboard?.writeText(text).then(() => { e.target.textContent = t.copied; setTimeout(() => { e.target.textContent = t.copy; }, 1200); }) }, t.copy));
}
function related(m) {
  const kit = Object.keys(KITS).find(k => KITS[k].modules.includes(m.name)), others = links(m.with || []);
  return [
    kit ? [el("h2", {}, t.kits[kit]), el("p", {}, links(KITS[kit].modules)), el("p", { class: "muted" }, t.kitAdd), command(KITS[kit].add)] : null,
    others.length ? el("p", {}, t.related, others) : null,
  ];
}

// The demo in motion instead of its still picture. Stopped, it is one frame drawn on a canvas, so the page keeps its shape.
// It waits for the button when the system asks for less motion. onFail: the clip can't be loaded
function clip(m, onFail) {
  const moving = el("img", { alt: `${m.title}: ${t.demo}` }), frame = el("canvas", { role: "img", "aria-label": moving.alt });
  const button = el("button", { type: "button", onclick: () => play(!on) });
  let on = false;
  const play = next => { on = next; moving.hidden = !on; frame.hidden = on; button.textContent = on ? t.pause : t.play; if (!on) draw(); };
  const draw = () => {
    if (!moving.naturalWidth) return;
    frame.width = moving.naturalWidth; frame.height = moving.naturalHeight;
    frame.getContext("2d").drawImage(moving, 0, 0);
  };
  moving.addEventListener("load", () => { if (!on) draw(); });
  const box = el("div", { class: "shot" }, moving, frame, button);
  moving.addEventListener("error", () => onFail ? box.replaceWith(onFail) : box.remove());
  moving.src = picture(m, "clip");
  play(!matchMedia("(prefers-reduced-motion: reduce)").matches);
  return box;
}

// What a reader asks first: does it need other modules, what comes with it
function facts(m, v) {
  const others = v.requires.map(r => index.modules.find(x => x.name === r.name)).filter(Boolean);
  const list = others.length ? [[t.requires, others.map((x, i) => [i ? ", " : "", el("a", { href: `${x.name}/` }, x.title)])]] : [t.alone];
  // The index knows these for the newest version only
  if (v === m.versions[0]) for (const c of m.contents || []) if (t.contents[c]) list.push(t.contents[c]);
  return el("ul", { class: "facts" }, list.map(f => el("li", {}, f)));
}

function route() {
  const own = location.hash ? "" : (location.origin + location.pathname).slice(ROOT.length).replace(/\/(index\.html)?$|^index\.html$/, "");
  const h = own ? own + location.search : decodeURIComponent(location.hash.replace(/^#\/?/, ""));
  const [path, query] = h.split("?");
  const params = new URLSearchParams(query || "");
  if (!path) return renderList(params);
  const [name, version] = path.split("@");
  const m = index.modules.find(x => x.name === name);
  if (!m) return show("", el("p", {}, t.unknown(name), el("a", { href: "#/" }, t.all)));
  renderModule(m, version, params.get("tab"));
}

function show(title, ...nodes) { document.title = (title ? title + " · " : "") + `MealKit ${t.modules}`; app.replaceChildren(...nodes); window.scrollTo(0, 0); }

function renderList(params) {
  const state = { q: params.get("q") || "", tag: params.get("tag") || "", engine: params.get("engine") || "" };
  const allTags = [...new Set(index.modules.flatMap(m => m.tags))].sort();
  const allEngines = [...new Set(index.modules.flatMap(engines))].sort(cmpEngine).reverse();
  const count = el("p", { class: "count", role: "status" });
  const list = el("div", { class: "groups" });

  // Only the results are redrawn, so the search box keeps its caret and an unfinished Korean syllable
  const update = change => {
    Object.assign(state, change);
    const p = new URLSearchParams(Object.entries(state).filter(([, v]) => v));
    history.replaceState(null, "", "#/" + (p.toString() ? "?" + p : ""));
    draw();
  };
  const draw = () => {
    tags.value = state.tag;
    const words = state.q.toLowerCase().split(/\s+/).filter(Boolean);
    const hits = index.modules.filter(m => {
      const text = [m.name, m.title, m.summary, ...(m.features || []), summaryOf(m), ...featuresOf(m), m.author, ...m.tags].join(" ").toLowerCase();
      return words.every(w => text.includes(w)) && (!state.tag || m.tags.includes(state.tag)) && (!state.engine || engines(m).some(v => runsOn(v, state.engine)));
    });
    count.textContent = hits.length ? t.count(hits.length, index.modules.length) : t.none;
    hits.sort((a, b) => Boolean(b.complete) - Boolean(a.complete));  // a complete page first; the rest stays by name
    // By purpose. Modules without a category come last, and one group alone needs no heading
    const groups = Object.keys(t.groups).map(id => [id, hits.filter(m => (t.groups[m.category] ? m.category : "") === id)]).filter(([, of]) => of.length);
    list.replaceChildren(...groups.map(([id, of]) => el("section", {},
      groups.length > 1 ? el("h2", {}, t.groups[id]) : null,
      el("div", { class: "list" }, of.map(card)))));
  };
  const card = m => el("article", { class: "card" }, cover(m),
    el("div", { class: "text" },
      el("h3", {}, el("a", { href: `${m.name}/` }, m.title)),
      el("p", {}, summaryOf(m)),
      el("div", { class: "meta" }, m.tags.filter(tag => tag !== "gameplay" && tag !== m.category).slice(0, 2).map(tag =>
        el("button", { class: "tag", type: "button", onclick: () => update({ tag }) }, tag)))));

  const tags = el("select", { "aria-label": t.tag, onchange: e => update({ tag: e.target.value }) },
    el("option", { value: "" }, t.allTags), allTags.map(tag => el("option", { value: tag }, tag)));
  const versions = el("select", { "aria-label": t.engine, onchange: e => update({ engine: e.target.value }) },
    el("option", { value: "" }, t.anyEngine), allEngines.map(v => el("option", { value: v }, t.withEngine(v))));
  versions.value = state.engine;

  show("",
    el("div", { class: "title" },
      el("div", {}, el("h1", {}, t.modules), el("p", {}, t.lead)),
      el("a", { class: "btn", href: "https://github.com/MealKit-Engine/MealKit-Modules#register-a-module" }, t.register)),
    el("div", { class: "filters" },
      el("input", { type: "search", placeholder: t.search, value: state.q, "aria-label": t.search, oninput: e => update({ q: e.target.value }) }),
      tags, versions),
    count, list);
  draw();
}

// module.txt has "requires name minVersion ..."; index.json lists each word as its own entry, so a number belongs to the name before it.
// Engine modules (camera, input...) come with the engine and have no page here.
function needs(v) {
  const list = [];
  for (const r of v.requires) /^\d/.test(r.name) && list.length ? list.at(-1).version = r.name : list.push({ ...r });
  if (!list.length) return null;
  return el("div", {}, t.requires, list.map((r, i) => {
    const label = r.name + (r.version ? ` ${r.version}` : "");
    return [i ? ", " : "", index.modules.some(m => m.name === r.name) ? el("a", { href: `#/${r.name}` }, label) : label];
  }));
}

function checksLine(v) {
  const c = Object.entries(v.checks || {});
  if (!c.length) return null;
  return el("div", { class: "meta" }, c.map(([k, r]) =>
    el("span", { class: r === "pass" || r === "ok" ? "ok" : "bad" }, `${k}: ${r}`)));
}

// The docs are one long page; its "## " headings decide the tab. A heading not listed here goes to the guide.
const TABS = ["overview", "guide", "reference", "versions"];
const HEADINGS = { "in the editor": "overview", "designer surface": "reference", "reference": "reference", "version history": "versions" };

// Moves the rendered docs into the tab panels: the first picture on top, then the opening text. The opening list (state types, headers) is reference.
function splitDoc(root, panels, motion) {
  let tab = "overview", intro = true;
  const picture = root.querySelector("img");
  for (const node of [...root.childNodes]) {
    if (node.nodeName === "H2") { intro = false; tab = HEADINGS[node.textContent.trim().toLowerCase()] || "guide"; }
    else if (intro && node.nodeName === "UL") tab = "reference";
    panels[tab].append(node);
  }
  if (!picture) { if (motion) panels.overview.prepend(motion(null)); return; }
  const from = picture.parentElement;
  picture.remove();
  const still = el("p", { class: "shot" }, picture);
  panels.overview.prepend(motion ? motion(still) : still);
  if (from.nodeName === "P" && !from.childNodes.length) from.remove();
}

// "On this page" for a long guide. Buttons, not links: hashes are used as site addresses
function addContents(panel) {
  const heads = [...panel.querySelectorAll("h2, h3")];
  if (heads.length < 3) return;
  panel.prepend(el("nav", { class: "contents", "aria-label": t.onPage }, heads.map(h =>
    el("button", { type: "button", class: h.nodeName === "H3" ? "sub" : null, onclick: () => { h.tabIndex = -1; h.focus({ preventScroll: true }); h.scrollIntoView(); } }, h.textContent))));
}

function renderModule(m, version, startTab) {
  const v = version ? m.versions.find(x => x.version === version) : m.versions[0];
  if (!v) return show(m.title, el("p", {}, t.noVersion(m.name, version), el("a", { href: `#/${m.name}` }, t.latest)));
  const docLang = v.docs?.[lang] ? lang : Object.keys(v.docs || {})[0];
  const add = `tools\\module.ps1 add ${m.name}` + (v === m.versions[0] ? "" : `@${v.version}`);
  const features = v === m.versions[0] && featuresOf(m).length ? el("ul", { class: "features" }, featuresOf(m).map(f => el("li", {}, f))) : null;
  const panels = {}, buttons = {};
  for (const id of TABS) {
    panels[id] = el("div", { class: "doc", role: "tabpanel", id: `panel-${id}`, "aria-labelledby": `tab-${id}`, tabindex: "0" });
    buttons[id] = el("button", { type: "button", role: "tab", id: `tab-${id}`, "aria-controls": `panel-${id}`, onclick: () => select(id, true) }, t[id]);
  }
  const versionList = el("ul", { class: "versions" }, m.versions.map(x =>
    el("li", {}, x === v ? el("strong", {}, x.version) : el("a", { href: `#/${m.name}@${x.version}?tab=versions` }, x.version), el("span", { class: "muted" }, ` ${t.onEngine(x.engine)}`))));
  panels.overview.append(el("p", { class: "muted" }, t.loading));
  panels.versions.append(versionList);
  const tabs = el("div", { class: "tabs", role: "tablist", "aria-label": t.sections }, TABS.map(id => buttons[id]));
  tabs.addEventListener("keydown", e => {
    const shown = TABS.filter(id => !buttons[id].hidden), at = shown.findIndex(id => buttons[id] === document.activeElement);
    const to = { ArrowRight: (at + 1) % shown.length, ArrowLeft: (at - 1 + shown.length) % shown.length, Home: 0, End: shown.length - 1 }[e.key];
    if (at < 0 || to === undefined) return;
    e.preventDefault();
    select(shown[to], true);
    buttons[shown[to]].focus();
  });
  // The tab is kept in the address, so a tab can be linked to. The latest version has a page of its own
  const address = id => `${version ? `#/${m.name}@${version}` : m.name + "/"}${id === "overview" ? "" : "?tab=" + id}`;
  function select(id, keep) {
    for (const x of TABS) {
      panels[x].hidden = x !== id;
      buttons[x].setAttribute("aria-selected", String(x === id));
      buttons[x].tabIndex = x === id ? 0 : -1;
    }
    if (keep) history.replaceState(null, "", address(id));
  }
  // Tabs with nothing in them are not shown
  function showTabs() {
    for (const id of TABS) buttons[id].hidden = id !== "overview" && !panels[id].childNodes.length;
    const current = TABS.find(id => buttons[id].getAttribute("aria-selected") === "true");
    if (!current || buttons[current].hidden) select("overview");
  }
  async function loadDoc() {
    const path = v.docs[docLang];
    if (!path) { panels.overview.replaceChildren(el("p", { class: "muted" }, t.noDocs)); showTabs(); return; }
    try {
      const r = await fetch(rawUrl(m, v.commit, path));
      if (!r.ok) throw new Error(r.status);
      const doc = el("div");
      doc.innerHTML = DOMPurify.sanitize(marked.parse(await r.text()));
      if (doc.firstElementChild?.tagName === "H1") doc.firstElementChild.remove();  // the page already has the title
      fixLinks(doc, m, v.commit, path);
      panels.overview.replaceChildren();
      splitDoc(doc, panels, v === m.versions[0] && picture(m, "clip") ? still => clip(m, still) : null);
      if (features) panels.overview.prepend(features);
      addContents(panels.guide);
    } catch (e) {
      panels.overview.replaceChildren(el("p", { class: "bad" }, t.docsFailed), el("a", { href: blobUrl(m, v.commit, path) }, t.openGitHub));
    }
    showTabs();
  }

  show(m.title, el("a", { class: "back", href: "#/" }, "← " + t.all),
    el("div", { class: "page" },
      el("div", {},
        el("div", { class: "head" }, badge(m),
          el("div", {}, el("h1", {}, m.title, " ", el("span", { class: "name" }, m.name)), el("p", {}, summaryOf(m)), facts(m, v))),
        m.checklist ? el("div", { class: "todo" }, el("strong", {}, m.checklist.length ? t.lacks : t.lacksNothing), el("ul", {}, m.checklist.map(x => el("li", {}, x)))) : null,
        docLang && docLang !== lang && t.docsLanguage ? el("p", { class: "note" }, t.docsLanguage) : null, tabs, TABS.map(id => panels[id])),
      el("aside", {},
        el("h2", {}, t.add),
        command(add),
        el("p", { class: "muted" }, t.addOther),
        related(m),
        el("h2", {}, t.version),
        el("div", {}, `v${v.version} · ${t.onEngine(v.engine)} · ${m.license}`),
        needs(v),
        checksLine(v),
        v === m.versions[0] && m.tested?.engine ? el("div", {}, el("a", { class: "ok", href: m.tested.run, title: m.tested.date }, t.tested(m.tested.engine))) : null,
        el("div", { class: "meta" }, el("a", { href: `${m.repo}/tree/${v.tag}` }, t.source), el("span", {}, `commit ${v.commit.slice(0, 10)}`)),
        el("h2", {}, t.tags),
        el("div", { class: "meta" }, m.tags.map(tag => el("a", { class: "tag", href: `#/?tag=${encodeURIComponent(tag)}` }, tag))),
        el("h2", {}, t.author),
        el("div", {}, m.author),
        el("a", { href: m.repo }, m.repo.replace("https://github.com/", "")))));
  select(TABS.includes(startTab) ? startTab : "overview", !version);  // #/<name> becomes <name>/, the address worth sharing
  loadDoc();
}

// Relative paths inside docs are rewritten relative to the module repo (images raw, links blob, # as is)
function fixLinks(root, m, commit, docPath) {
  const dir = docPath.includes("/") ? docPath.slice(0, docPath.lastIndexOf("/") + 1) : "";
  const resolve = p => new URL(p, "https://x/" + dir).pathname.slice(1);
  const relative = p => p && !/^([a-z]+:|\/\/|#)/i.test(p);
  root.querySelectorAll("img[src]").forEach(i => { if (relative(i.getAttribute("src"))) i.src = rawUrl(m, commit, resolve(i.getAttribute("src"))); });
  root.querySelectorAll("a[href]").forEach(a => {
    const h = a.getAttribute("href");
    if (relative(h)) a.href = blobUrl(m, commit, resolve(h));
    else if (h.startsWith("#")) a.removeAttribute("href");  // hashes are used as site addresses
  });
}

// Header: the phone menu and the language list
const menu = document.getElementById("mk-menu"), menuButton = document.getElementById("mk-menu-button"), languages = document.getElementById("mk-lang");
const openMenu = on => { menu.toggleAttribute("data-open", on); menuButton.setAttribute("aria-expanded", String(on)); };
menuButton.addEventListener("click", () => openMenu(!menu.hasAttribute("data-open")));
languages.addEventListener("toggle", () => { if (languages.open) openMenu(false); });
addEventListener("click", e => { if (!languages.contains(e.target)) languages.open = false; });
addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  if (languages.open) { languages.open = false; languages.querySelector("summary").focus(); }
  if (menu.hasAttribute("data-open")) { openMenu(false); menuButton.focus(); }
});
menu.addEventListener("click", () => openMenu(false));
for (const a of languages.querySelectorAll("[data-lang]")) a.addEventListener("click", e => {
  e.preventDefault();
  lang = a.dataset.lang;
  keepLanguage(lang);
  applyLanguage();
  languages.open = false;
  if (index) route();
});

applyLanguage();
app.append(el("p", { class: "muted" }, t.loading));
fetch("index.json", { cache: "no-cache" })
  .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
  .then(j => { index = j; addEventListener("hashchange", route); route(); })
  .catch(() => show("", el("p", { class: "bad" }, t.listFailed)));
