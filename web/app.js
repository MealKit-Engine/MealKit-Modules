// Registry site: draws the list/search/filters from a single index.json, and module pages render docs/index.md at that version's commit.
// Addresses: #/ (list, ?q=&tag=&engine=), #/<name> (latest), #/<name>@<version>. Hosted on GitHub Pages without a server.
"use strict";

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
    add: "Add to your project", copy: "Copy", copied: "Copied", addOther: "Or use File > Modules… in the editor, or the Modules tab in MealKit Manager.",
    version: "This version", requires: "Requires ", source: "Source", versions: "Versions", author: "Author",
  },
  ko: {
    menu: "메뉴", language: "언어", download: "다운로드", docs: "문서", modules: "모듈", registry: "GitHub의 레지스트리",
    notice: "모든 모듈을 똑같이 싣습니다. 공식 모듈은 없습니다. CI는 모듈 코드를 검토하지 않으니, 추가할 코드를 직접 읽어 보세요.",
    lead: "MealKit 게임에 바로 붙이는 부품입니다.", register: "모듈 등록", search: "모듈 검색", tag: "태그", engine: "엔진 버전",
    allTags: "모든 태그", anyEngine: "모든 엔진", withEngine: v => `엔진 ${v}`, onEngine: v => `엔진 ${v}`,
    count: (n, all) => n === all ? `모듈 ${n}개` : `모듈 ${all}개 중 ${n}개`, none: "맞는 모듈이 없습니다.",
    unknown: n => `"${n}" 모듈이 없습니다. `, noVersion: (n, v) => `${n}에 ${v} 버전이 없습니다. `, latest: "최신 버전", all: "모든 모듈", loading: "불러오는 중…",
    noDocs: "문서가 없습니다.", docsFailed: "문서를 불러오지 못했습니다. ", openGitHub: "GitHub에서 열기", listFailed: "index.json을 불러오지 못했습니다.", docsLanguage: "이 모듈의 문서는 영어로만 있습니다.",
    add: "프로젝트에 추가", copy: "복사", copied: "복사됨", addOther: "에디터의 파일 > 모듈…이나 MealKit Manager의 모듈 탭에서도 추가할 수 있습니다.",
    version: "이 버전", requires: "필요한 모듈: ", source: "소스", versions: "버전", author: "만든 이",
  },
};

// ?lang= (links from the docs and the main site), then the choice kept in mk-lang (shared with the main site), then the browser's language
function pickLanguage() {
  const asked = new URLSearchParams(location.search).get("lang");
  if (TEXT[asked]) { keepLanguage(asked); history.replaceState(null, "", location.pathname + location.hash); return asked; }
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
function cmpEngine(a, b) { const x = engineKey(a), y = engineKey(b); return x[0] - y[0] || x[1] - y[1]; }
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
function rawUrl(m, commit, path) { return m.repo.replace("https://github.com/", "https://raw.githubusercontent.com/") + `/${commit}/${path}`; }
function blobUrl(m, commit, path) { return `${m.repo}/blob/${commit}/${path}`; }

function route() {
  const h = decodeURIComponent(location.hash.replace(/^#\/?/, ""));
  const [path, query] = h.split("?");
  const params = new URLSearchParams(query || "");
  if (!path) return renderList(params);
  const [name, version] = path.split("@");
  const m = index.modules.find(x => x.name === name);
  if (!m) return show("", el("p", {}, t.unknown(name), el("a", { href: "#/" }, t.all)));
  renderModule(m, version);
}

function show(title, ...nodes) { document.title = (title ? title + " · " : "") + `MealKit ${t.modules}`; app.replaceChildren(...nodes); window.scrollTo(0, 0); }

function renderList(params) {
  const state = { q: params.get("q") || "", tag: params.get("tag") || "", engine: params.get("engine") || "" };
  const allTags = [...new Set(index.modules.flatMap(m => m.tags))].sort();
  const allEngines = [...new Set(index.modules.flatMap(engines))].sort(cmpEngine).reverse();
  const count = el("p", { class: "count", role: "status" });
  const list = el("div", { class: "list" });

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
      const text = [m.name, m.title, m.summary, m.author, ...m.tags].join(" ").toLowerCase();
      return words.every(w => text.includes(w)) && (!state.tag || m.tags.includes(state.tag)) && (!state.engine || engines(m).includes(state.engine));
    });
    count.textContent = hits.length ? t.count(hits.length, index.modules.length) : t.none;
    list.replaceChildren(...hits.map(m =>
      el("article", { class: "card" }, badge(m),
        el("div", {},
          el("h2", {}, el("a", { href: `#/${m.name}` }, m.title), " ", el("span", { class: "name" }, m.name)),
          el("p", {}, m.summary),
          el("div", { class: "meta" },
            el("span", {}, `v${m.latest}`), el("span", {}, t.onEngine(engines(m).join(", "))), el("span", {}, m.author),
            m.tags.map(tag => el("button", { class: "tag", type: "button", onclick: () => update({ tag }) }, tag)))))));
  };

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

function renderModule(m, version) {
  const v = version ? m.versions.find(x => x.version === version) : m.versions[0];
  if (!v) return show(m.title, el("p", {}, t.noVersion(m.name, version), el("a", { href: `#/${m.name}` }, t.latest)));
  const docLang = v.docs?.[lang] ? lang : Object.keys(v.docs || {})[0];
  const add = `tools\\module.ps1 add ${m.name}` + (v === m.versions[0] ? "" : `@${v.version}`);
  const doc = el("article", { class: "doc" }, el("p", { class: "muted" }, t.loading));
  async function loadDoc() {
    const path = v.docs[docLang];
    if (!path) { doc.replaceChildren(el("p", { class: "muted" }, t.noDocs)); return; }
    try {
      const r = await fetch(rawUrl(m, v.commit, path));
      if (!r.ok) throw new Error(r.status);
      doc.innerHTML = DOMPurify.sanitize(marked.parse(await r.text()));
      if (doc.firstElementChild?.tagName === "H1") doc.firstElementChild.remove();  // the page already has the title
      fixLinks(doc, m, v.commit, path);
    } catch (e) {
      doc.replaceChildren(el("p", { class: "bad" }, t.docsFailed), el("a", { href: blobUrl(m, v.commit, path) }, t.openGitHub));
    }
  }

  show(m.title, el("a", { class: "back", href: "#/" }, "← " + t.all),
    el("div", { class: "page" },
      el("div", {},
        el("div", { class: "head" }, badge(m),
          el("div", {}, el("h1", {}, m.title, " ", el("span", { class: "name" }, m.name)), el("p", {}, m.summary),
            el("div", { class: "meta" }, m.tags.map(tag => el("a", { class: "tag", href: `#/?tag=${encodeURIComponent(tag)}` }, tag))))),
        docLang && docLang !== lang && t.docsLanguage ? el("p", { class: "note" }, t.docsLanguage) : null, doc),
      el("aside", {},
        el("h2", {}, t.add),
        el("div", { class: "cmd" }, el("code", {}, add),
          el("button", { type: "button", onclick: e => navigator.clipboard?.writeText(add).then(() => { e.target.textContent = t.copied; setTimeout(() => { e.target.textContent = t.copy; }, 1200); }) }, t.copy)),
        el("p", { class: "muted" }, t.addOther),
        el("h2", {}, t.version),
        el("div", {}, `v${v.version} · ${t.onEngine(v.engine)} · ${m.license}`),
        needs(v),
        checksLine(v),
        el("div", { class: "meta" }, el("a", { href: `${m.repo}/tree/${v.tag}` }, t.source), el("span", {}, `commit ${v.commit.slice(0, 10)}`)),
        el("h2", {}, t.versions),
        el("ul", { class: "versions" }, m.versions.map(x =>
          el("li", {}, x === v ? el("strong", {}, x.version) : el("a", { href: `#/${m.name}@${x.version}` }, x.version), el("span", { class: "muted" }, ` ${t.onEngine(x.engine)}`)))),
        el("h2", {}, t.author),
        el("div", {}, m.author),
        el("a", { href: m.repo }, m.repo.replace("https://github.com/", "")))));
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
