/* ShareCellar web UI — vanilla JS, no dependencies. Untrusted text (file names) only ever goes
   through textContent / text nodes, never innerHTML. */
"use strict";

const I18N = {
  fr: {
    app: "ShareCellar", overview: "Vue d'ensemble", explorer: "Explorateur", catalog: "Catalogue",
    journal: "Journal", rules: "Règles", plan: "Plan & autorisation", logout: "Déconnexion",
    login: "Connexion", username: "Identifiant", password: "Mot de passe", signin: "Se connecter",
    setup: "Première configuration", setup_help: "Aucun compte n'existe. Saisissez le jeton affiché dans le journal du conteneur, puis créez le compte administrateur.",
    token: "Jeton de configuration", create: "Créer le compte", pw_min: "12 caractères minimum",
    mode_dry: "Simulation : rien n'est copié ni supprimé.", mode_copy: "Pilote : les fichiers sont copiés et vérifiés sur le NAS, SharePoint n'est jamais modifié.",
    mode_live: "Actif : les fichiers vérifiés sont supprimés de SharePoint.", mode: "Mode",
    archived_files: "Fichiers archivés", freed: "Espace libéré", saving: "Économie estimée / mois",
    next_run: "Prochain passage", run_now: "Lancer maintenant", sync: "Actualiser l'inventaire",
    kill_on: "Arrêt d'urgence", kill_off: "Lever l'arrêt d'urgence", killed: "ARRÊT D'URGENCE ACTIF : plus aucune action ne sera lancée.",
    running: "Un traitement est en cours…", libraries: "Bibliothèques", files: "fichiers", last_sync: "Inventaire",
    recent_runs: "Derniers passages", jobs: "Actions demandées", status: "Statut", size: "Taille", modified: "Modifié",
    name: "Nom", actions: "Actions", search: "Rechercher", state: "État", all: "Tous", path: "Chemin",
    s_active: "actif", s_archivable: "archivable", s_pinned: "épinglé", s_archived: "archivé", s_stub: "raccourci",
    archivable_on: "archivable le", due: "échéance", pin: "Ne jamais archiver", unpin: "Retirer l'épinglage",
    pinned_by: "Épinglé via", retention_custom: "Rétention personnalisée…", archive_now: "Archiver maintenant",
    restore: "Restaurer", nas_modified: "Modifié sur le NAS", nas_missing: "Introuvable sur le NAS", push_nas: "Remonter la version du NAS",
    confirm_push_nas: "Ce fichier a été modifié sur le NAS. Remonter CETTE version dans SharePoint (elle sera datée de sa dernière modification réelle) ?",
    restore_folder: "Remonter le dossier…", restore_folder_title: "Remonter ce dossier dans SharePoint",
    restore_folder_none: "Aucun fichier archivé dans ce dossier.", restore_folder_count: "fichier(s) archivé(s)",
    restore_folder_edited: "dont modifié(s) sur le NAS (leur version du NAS sera remontée)", restore_folder_go: "Remonter",
    nas_work: "Travail sur le NAS", nas_work_modified: "fichier(s) modifié(s) sur le NAS", nas_work_missing: "fichier(s) introuvable(s) sur le NAS",
    nas_mode_manual: "Remontée manuelle (à la demande)", nas_mode_auto: "Remontée automatique après", nas_minutes: "min sans modification",
    only_nas_modified: "Modifiés sur le NAS", open_sp: "Ouvrir dans SharePoint", retention_prompt: "Durée de rétention pour ce dossier (ex. 10y, 18m, 90d)",
    confirm_archive: "Archiver ce fichier maintenant ?", confirm_restore: "Restaurer ce fichier dans SharePoint ?",
    queued: "Action mise en file d'attente.", dryrun_note: "Mode simulation : l'action sera enregistrée mais rien ne sera modifié.",
    cancel: "Annuler", ok: "Valider", delete: "Supprimer", export_yaml: "Exporter en YAML", rule_kind: "Type",
    never: "Ne jamais archiver", retention: "Rétention", note: "Note", verify: "Vérifier l'intégrité du journal",
    plan_title: "Plan d'archivage", plan_count: "fichiers à archiver", plan_skipped: "Exclus", plan_confirm: "Autoriser les suppressions",
    plan_confirm_help: "Les suppressions dans SharePoint restent bloquées tant que vous ne les autorisez pas ici, après avoir relu ce plan. Saisissez votre mot de passe pour confirmer.",
    confirmed: "Suppressions autorisées", not_confirmed: "Suppressions non autorisées", revoke: "Révoquer l'autorisation",
    deletions_blocked: "La configuration n'autorise pas les suppressions (mode « live » et safety.allow_deletions requis).",
    failed: "en échec", retry: "Réessayer", none: "Aucun résultat", loading: "Chargement…", error: "Erreur",
    download_log: "Télécharger le journal", journal_where: "Le journal est conservé avec l'archive et n'est jamais tourné ni purgé.",
    theme_dark: "Thème sombre", theme_light: "Thème clair", events: "Événements", all_actions: "Tout", file_actions: "Actions sur fichiers",
    tagline: "Archivage SharePoint → NAS",
    folder_empty: "Dossier vide", old_files: "anciens", language: "Langue", change_pw: "Mot de passe", current_pw: "Mot de passe actuel",
    new_pw: "Nouveau mot de passe", saved: "Enregistré", action: "Action", result: "Résultat", when: "Date", run: "Passage",
    candidates: "Candidats", archived: "Archivés", errors: "Erreurs", skipped: "Ignorés", sync_started: "Traitement lancé.",
    explorer_empty: "Aucune bibliothèque synchronisée. Utilisez « Actualiser l'inventaire ».", library: "Bibliothèque",
  },
  en: {
    app: "ShareCellar", overview: "Overview", explorer: "Explorer", catalog: "Catalog",
    journal: "Journal", rules: "Rules", plan: "Plan & authorization", logout: "Sign out",
    login: "Sign in", username: "Username", password: "Password", signin: "Sign in",
    setup: "First-time setup", setup_help: "No account exists yet. Enter the token printed in the container log, then create the administrator account.",
    token: "Setup token", create: "Create account", pw_min: "at least 12 characters",
    mode_dry: "Simulation: nothing is copied or deleted.", mode_copy: "Pilot: files are copied and verified to the NAS; SharePoint is never modified.",
    mode_live: "Live: verified files are deleted from SharePoint.", mode: "Mode",
    archived_files: "Archived files", freed: "Space freed", saving: "Estimated saving / month",
    next_run: "Next run", run_now: "Run now", sync: "Refresh inventory",
    kill_on: "Emergency stop", kill_off: "Lift emergency stop", killed: "EMERGENCY STOP ACTIVE: no further action will start.",
    running: "A task is running…", libraries: "Libraries", files: "files", last_sync: "Inventory",
    recent_runs: "Recent runs", jobs: "Requested actions", status: "Status", size: "Size", modified: "Modified",
    name: "Name", actions: "Actions", search: "Search", state: "State", all: "All", path: "Path",
    s_active: "active", s_archivable: "archivable", s_pinned: "pinned", s_archived: "archived", s_stub: "shortcut",
    archivable_on: "archivable on", due: "due", pin: "Never archive", unpin: "Remove pin",
    pinned_by: "Pinned via", retention_custom: "Custom retention…", archive_now: "Archive now",
    restore: "Restore", nas_modified: "Modified on the NAS", nas_missing: "Missing on the NAS", push_nas: "Push the NAS version back",
    confirm_push_nas: "This file was modified on the NAS. Push THIS version back to SharePoint (dated with its real last modification)?",
    restore_folder: "Restore folder…", restore_folder_title: "Bring this folder back to SharePoint",
    restore_folder_none: "No archived file in this folder.", restore_folder_count: "archived file(s)",
    restore_folder_edited: "of which modified on the NAS (their NAS version will be pushed back)", restore_folder_go: "Restore",
    nas_work: "Work done on the NAS", nas_work_modified: "file(s) modified on the NAS", nas_work_missing: "file(s) missing on the NAS",
    nas_mode_manual: "Manual push back (on request)", nas_mode_auto: "Automatic push back after", nas_minutes: "min without changes",
    only_nas_modified: "Modified on the NAS", open_sp: "Open in SharePoint", retention_prompt: "Retention for this folder (e.g. 10y, 18m, 90d)",
    confirm_archive: "Archive this file now?", confirm_restore: "Restore this file to SharePoint?",
    queued: "Action queued.", dryrun_note: "Simulation mode: the action is recorded but nothing is changed.",
    cancel: "Cancel", ok: "Confirm", delete: "Delete", export_yaml: "Export as YAML", rule_kind: "Type",
    never: "Never archive", retention: "Retention", note: "Note", verify: "Verify journal integrity",
    plan_title: "Archiving plan", plan_count: "files to archive", plan_skipped: "Excluded", plan_confirm: "Authorize deletions",
    plan_confirm_help: "Deletions in SharePoint stay blocked until you authorize them here after reviewing this plan. Enter your password to confirm.",
    confirmed: "Deletions authorized", not_confirmed: "Deletions not authorized", revoke: "Revoke authorization",
    deletions_blocked: "The configuration does not allow deletions (mode 'live' and safety.allow_deletions are required).",
    failed: "failed", retry: "Retry", none: "No result", loading: "Loading…", error: "Error",
    download_log: "Download the log", journal_where: "The journal is stored with the archive and is never rotated or purged.",
    theme_dark: "Dark theme", theme_light: "Light theme", events: "Events", all_actions: "Everything", file_actions: "File actions",
    tagline: "SharePoint → NAS archiving",
    folder_empty: "Empty folder", old_files: "old", language: "Language", change_pw: "Password", current_pw: "Current password",
    new_pw: "New password", saved: "Saved", action: "Action", result: "Result", when: "When", run: "Run",
    candidates: "Candidates", archived: "Archived", errors: "Errors", skipped: "Skipped", sync_started: "Task started.",
    explorer_empty: "No library synced yet. Use “Refresh inventory”.", library: "Library",
  },
};

let LANG = localStorage.getItem("sc_lang") || "fr";
let SESSION = null;
const t = (k) => (I18N[LANG] && I18N[LANG][k]) || I18N.en[k] || k;

// ---------------------------------------------------------------- helpers
const ic = (name, cls) => h("span", { class: "ms " + (cls || ""), "aria-hidden": "true" }, name);
const THEMES = ["light", "dark"];
function applyTheme(th) { document.documentElement.dataset.theme = th; localStorage.setItem("sc_theme", th); }
applyTheme(localStorage.getItem("sc_theme") || (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light"));
const LOGO = () => {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 32 32"); svg.setAttribute("aria-hidden", "true");
  for (const [tag, a] of [["rect", { x: 3, y: 4, width: 26, height: 7, rx: 2 }], ["rect", { x: 3, y: 13, width: 26, height: 7, rx: 2 }],
    ["rect", { x: 3, y: 22, width: 26, height: 7, rx: 2 }], ["circle", { cx: 8, cy: 7.5, r: 1.2 }], ["circle", { cx: 8, cy: 16.5, r: 1.2 }], ["circle", { cx: 8, cy: 25.5, r: 1.2 }]]) {
    const e = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(a)) e.setAttribute(k, v);
    e.setAttribute("fill", tag === "circle" ? "currentColor" : "none"); if (tag === "rect") { e.setAttribute("stroke", "currentColor"); e.setAttribute("stroke-width", "1.8"); }
    svg.append(e);
  }
  svg.style.color = "var(--brand)"; return svg;
};
function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else if (k === "class") el.className = v;
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid.nodeType ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
const fmtSize = (n) => {
  if (n === null || n === undefined) return "";
  const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0, v = Number(n);
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  return (i === 0 ? v.toFixed(0) : v.toFixed(1)) + " " + u[i];
};
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString(LANG === "fr" ? "fr-FR" : "en-GB") : "");
const fmtDateTime = (s) => (s ? new Date(s).toLocaleString(LANG === "fr" ? "fr-FR" : "en-GB") : "");

function toast(msg, bad) {
  const box = document.getElementById("toast");
  const n = h("div", { class: bad ? "bad" : "" }, msg);
  box.append(n);
  setTimeout(() => n.remove(), 6000);
}

async function api(path, opts = {}) {
  const headers = { Accept: "application/json" };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (SESSION && SESSION.csrf) headers["X-CSRF-Token"] = SESSION.csrf;
  const res = await fetch("/api" + path, {
    method: opts.method || "GET", headers, credentials: "same-origin",
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  });
  if (res.status === 401 && !opts.quiet) { SESSION = null; await boot(); throw new Error("auth"); }
  if (!res.ok) {
    let detail = res.statusText;
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch (_) {}
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("json") ? res.json() : res.text();
}
const safe = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { if (e.message !== "auth") toast(e.message, true); } };

function dialog(title, bodyNodes, buttons) {
  return new Promise((resolve) => {
    const dlg = h("dialog", { "aria-labelledby": "dlg-title" });
    const form = h("form", { method: "dialog" },
      h("h2", { id: "dlg-title" }, title), ...bodyNodes,
      h("div", { class: "row", style: null },
        buttons.map((b) => h("button", { type: "button", class: b.primary ? "primary" : "", onclick: () => { dlg.close(b.value); } }, ic(b.primary ? "check" : "close", "sm"), b.label))));
    form.addEventListener("submit", (e) => { e.preventDefault(); const p = buttons.find((b) => b.primary); if (p) dlg.close(p.value); });
    dlg.append(form);
    dlg.addEventListener("close", () => { const v = dlg.returnValue; dlg.remove(); resolve(v); });
    document.body.append(dlg);
    dlg.showModal();
    const first = dlg.querySelector("input"); if (first) first.focus();
  });
}
const confirmDialog = async (msg, extra) => (await dialog(t("action"), [h("p", {}, msg), extra || null].filter(Boolean),
  [{ label: t("cancel"), value: "no" }, { label: t("ok"), value: "yes", primary: true }])) === "yes";
async function promptDialog(title, label, value = "", type = "text") {
  const input = h("input", { type, value, id: "dlg-input", autocomplete: "off", required: true });
  const r = await dialog(title, [h("label", { for: "dlg-input" }, label), input],
    [{ label: t("cancel"), value: "" }, { label: t("ok"), value: "ok", primary: true }]);
  return r === "ok" ? input.value : null;
}

// ----------------------------------------------------------------- shell
const ROUTES = ["overview", "explorer", "catalog", "journal", "rules", "plan"];
const ROUTE_ICON = { overview: "dashboard", explorer: "folder_open", catalog: "archive", journal: "history", rules: "push_pin", plan: "fact_check" };
const route = () => (location.hash.replace("#/", "") || "overview").split("?")[0];

function shell(content) {
  const cur = route();
  const root = document.getElementById("app");
  const dark = document.documentElement.dataset.theme === "dark";
  root.replaceChildren(h("div", { class: "layout" },
    h("aside", { id: "sidebar" },
      h("div", { class: "brand" }, LOGO(), h("div", {}, h("b", {}, "ShareCellar"), h("small", {}, t("tagline") + " · v" + SESSION.version))),
      h("nav", { "aria-label": "Main" }, ROUTES.map((r) => h("a", { class: "sidebar-link", href: "#/" + r, "aria-current": r === cur ? "page" : null }, ic(ROUTE_ICON[r]), t(r)))),
      h("div", { class: "sidebar-foot" },
        h("div", { class: "row", style: null }, h("span", { class: "mode " + SESSION.mode, title: t("mode") }, SESSION.mode.toUpperCase())),
        h("button", { class: "sidebar-link", onclick: () => { applyTheme(dark ? "light" : "dark"); render(); } }, ic(dark ? "light_mode" : "dark_mode"), dark ? t("theme_light") : t("theme_dark")),
        (() => { const s2 = h("select", { id: "lang", "aria-label": t("language"), onchange: (e) => { LANG = e.target.value; localStorage.setItem("sc_lang", LANG); render(); } },
          h("option", { value: "fr", selected: LANG === "fr" }, "Français"), h("option", { value: "en", selected: LANG === "en" }, "English")); return s2; })(),
        h("button", { class: "sidebar-link", onclick: safe(changePassword), title: t("change_pw") }, ic("key"), h("span", {}, SESSION.user)),
        h("button", { class: "sidebar-link", onclick: safe(async () => { await api("/logout", { method: "POST" }); SESSION = null; await boot(); }) }, ic("logout"), t("logout")))),
    h("main", { id: "main", tabindex: "-1" }, content)));
  document.documentElement.lang = LANG;
}

async function changePassword() {
  const cur = h("input", { type: "password", id: "cp-cur", autocomplete: "current-password", required: true });
  const nw = h("input", { type: "password", id: "cp-new", autocomplete: "new-password", required: true });
  const r = await dialog(t("change_pw"), [h("label", { for: "cp-cur" }, t("current_pw")), cur, h("label", { for: "cp-new" }, t("new_pw") + " (" + t("pw_min") + ")"), nw],
    [{ label: t("cancel"), value: "" }, { label: t("ok"), value: "ok", primary: true }]);
  if (r === "ok") { await api("/password", { method: "POST", body: { current: cur.value, new: nw.value } }); toast(t("saved")); }
}

// ----------------------------------------------------------------- login
function loginView(setupRequired) {
  const u = h("input", { id: "u", autocomplete: "username", required: true });
  const p = h("input", { id: "p", type: "password", autocomplete: setupRequired ? "new-password" : "current-password", required: true });
  const tok = h("input", { id: "tok", autocomplete: "off", required: setupRequired });
  const err = h("p", { class: "b-bad", role: "alert" });
  const form = h("form", { class: "card login", onsubmit: async (e) => {
    e.preventDefault(); err.textContent = "";
    try {
      const body = { username: u.value, password: p.value };
      if (setupRequired) body.token = tok.value;
      const r = await api(setupRequired ? "/setup" : "/login", { method: "POST", body, quiet: true });
      SESSION = await api("/session", { quiet: true }); void r; render();
    } catch (ex) { err.textContent = ex.message; }
  } },
    h("div", { class: "brand" }, LOGO(), h("div", {}, h("b", {}, "ShareCellar"), h("small", {}, t("tagline")))),
    h("h2", {}, setupRequired ? t("setup") : t("login")),
    setupRequired ? h("p", { class: "muted" }, t("setup_help")) : null,
    setupRequired ? [h("label", { for: "tok" }, t("token")), tok] : null,
    h("label", { for: "u" }, t("username")), u,
    h("label", { for: "p" }, t("password") + (setupRequired ? " (" + t("pw_min") + ")" : "")), p,
    h("p", {}, h("button", { class: "primary", type: "submit" }, ic("login"), setupRequired ? t("create") : t("signin"))), err);
  document.getElementById("app").replaceChildren(h("div", { class: "login-wrap" }, h("main", { id: "main" }, form)));
  u.focus();
}

// -------------------------------------------------------------- overview
async function viewOverview() {
  const o = await api("/overview");
  const modeText = { "dry-run": t("mode_dry"), copy: t("mode_copy"), live: t("mode_live") }[o.mode];
  const st = o.states.archived || { files: 0, bytes: 0 };
  const nodes = [
    h("h2", {}, t("overview")),
    o.kill_switch ? h("div", { class: "banner bad", role: "alert" }, t("killed")) : null,
    h("div", { class: "banner" + (o.mode === "live" ? " bad" : o.mode === "copy" ? " warn" : "") },
      h("strong", {}, t("mode") + " : " + o.mode.toUpperCase()), " — ", modeText, " ",
      o.mode === "live" ? h("span", { class: "badge " + (o.deletions_confirmed ? "b-ok" : "b-archivable") }, o.deletions_confirmed ? t("confirmed") : t("not_confirmed")) : null),
    h("div", { class: "grid" },
      h("div", { class: "card" }, h("div", { class: "muted" }, t("archived_files")), h("div", { class: "big" }, st.files)),
      h("div", { class: "card" }, h("div", { class: "muted" }, t("freed")), h("div", { class: "big" }, fmtSize(o.freed_bytes))),
      h("div", { class: "card" }, h("div", { class: "muted" }, t("saving")), h("div", { class: "big" }, "$" + o.monthly_saving_usd.toFixed(2))),
      h("div", { class: "card" }, h("div", { class: "muted" }, t("next_run")), h("div", { class: "big" }, o.next_run ? fmtDateTime(o.next_run) : "—"), h("div", { class: "muted" }, "cron " + o.schedule))),
    h("div", { class: "row", style: null },
      h("button", { class: "primary", disabled: o.running, onclick: safe(async () => { await api("/run", { method: "POST" }); toast(t("sync_started")); setTimeout(render, 1500); }) }, ic("play_arrow"), t("run_now")),
      h("button", { disabled: o.running, onclick: safe(async () => { await api("/sync", { method: "POST" }); toast(t("sync_started")); setTimeout(render, 1500); }) }, ic("sync"), t("sync")),
      h("button", { class: o.kill_switch ? "" : "danger", onclick: safe(async () => { await api("/kill", { method: "POST", body: { on: !o.kill_switch } }); render(); }) }, ic(o.kill_switch ? "play_circle" : "stop_circle"), o.kill_switch ? t("kill_off") : t("kill_on")),
      o.running ? h("span", { class: "muted" }, t("running")) : null),
    o.failed ? h("p", { class: "b-bad" }, o.failed + " " + t("failed")) : null,
    h("div", { class: "card" }, h("strong", {}, t("nas_work")),
      h("div", {}, o.nas_edits.modified + " " + t("nas_work_modified"), o.nas_edits.missing ? " · " + o.nas_edits.missing + " " + t("nas_work_missing") : ""),
      h("div", { class: "muted" }, o.nas_edits.mode === "auto" ? t("nas_mode_auto") + " " + o.nas_edits.settle_minutes + " " + t("nas_minutes") : t("nas_mode_manual"))),
    h("h3", {}, t("libraries")),
    h("div", { class: "grid" }, o.libraries.map((l) => {
      const pct = l.quota_total ? Math.min(100, (100 * l.quota_used) / l.quota_total) : 0;
      const bar = h("div", { class: "bar", role: "img", "aria-label": pct.toFixed(1) + " %" }, h("span", {}));
      bar.firstChild.style.width = pct + "%";
      return h("div", { class: "card" }, h("strong", {}, l.name), h("div", { class: "muted" }, l.site.split("/").slice(-1)[0]),
        h("div", {}, l.files + " " + t("files")), l.quota_total ? [bar, h("div", { class: "muted" }, fmtSize(l.quota_used) + " / " + fmtSize(l.quota_total))] : null,
        h("div", { class: "muted" }, t("last_sync") + " : " + (l.last_sync || "—")));
    })),
    h("h3", {}, t("recent_runs")), runsTable(o.runs),
    h("h3", {}, t("jobs")), jobsTable(o.jobs),
  ];
  shell(nodes);
}
function runsTable(runs) {
  if (!runs.length) return h("p", { class: "muted" }, t("none"));
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", t("when"), t("mode"), t("status"), t("candidates"), t("archived"), t("errors"), t("skipped")].map((c) => h("th", {}, c)))),
    h("tbody", {}, runs.map((r) => h("tr", {}, h("td", {}, r.id), h("td", {}, fmtDateTime(r.started_at)), h("td", {}, r.mode), h("td", {}, r.status + (r.note ? " — " + r.note : "")),
      h("td", { class: "num" }, r.candidates), h("td", { class: "num" }, r.archived), h("td", { class: "num" }, r.errors), h("td", { class: "num" }, r.skipped))))));
}
function jobsTable(jobs) {
  if (!jobs.length) return h("p", { class: "muted" }, t("none"));
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, ["#", t("action"), t("when"), t("status"), t("result")].map((c) => h("th", {}, c)))),
    h("tbody", {}, jobs.map((j) => h("tr", {}, h("td", {}, j.id), h("td", {}, j.kind), h("td", {}, fmtDateTime(j.created_at)), h("td", {}, j.state), h("td", {}, j.result || ""))))));
}

// -------------------------------------------------------------- explorer
let MENU = null;
function closeMenu() { if (MENU) { MENU.remove(); MENU = null; } }
document.addEventListener("click", closeMenu);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });

async function viewExplorer() {
  const ov = await api("/overview");
  if (!ov.libraries.length) { shell([h("h2", {}, t("explorer")), h("p", { class: "muted" }, t("explorer_empty")),
    h("button", { class: "primary", onclick: safe(async () => { await api("/sync", { method: "POST" }); toast(t("sync_started")); }) }, ic("sync"), t("sync"))]); return; }
  const libId = Number(sessionStorage.getItem("sc_lib")) || ov.libraries[0].id;
  const sel = h("select", { id: "lib", onchange: (e) => { sessionStorage.setItem("sc_lib", e.target.value); render(); } },
    ov.libraries.map((l) => h("option", { value: l.id, selected: l.id === libId }, l.name + " — " + l.site.split("/").slice(-1)[0])));
  const treeRoot = h("ul", { class: "tree", role: "tree", "aria-label": t("explorer") });
  shell([h("h2", {}, t("explorer")), h("div", { class: "row" }, h("label", { for: "lib", style: null }, t("library")), sel),
    h("div", { class: "tree-head", "aria-hidden": "true" }, h("span", {}, t("name")), h("span", {}, t("modified")), h("span", { class: "num" }, t("size")), h("span", {}, t("status")), h("span", {})),
    treeRoot]);
  await loadChildren(libId, "", treeRoot);
}

async function loadChildren(libId, path, ul) {
  ul.replaceChildren(h("li", { class: "muted" }, t("loading")));
  let data;
  try { data = await api("/tree?library_id=" + libId + "&path=" + encodeURIComponent(path)); } catch (e) { ul.replaceChildren(h("li", { class: "b-bad" }, e.message)); return; }
  ul.replaceChildren();
  if (!data.items.length) ul.append(h("li", { class: "muted", role: "none" }, t("folder_empty")));
  for (const it of data.items) ul.append(treeNode(libId, it));
}

function badge(it) {
  const cls = { active: "b-active", archivable: "b-archivable", pinned: "b-pinned", archived: "b-archived", stub: "b-archived" }[it.status];
  let text = t("s_" + it.status);
  if (it.status === "archivable" && it.due) text += " " + fmtDate(it.due);
  if (it.status === "active" && it.due && !it.folder) text += " → " + fmtDate(it.due);
  return h("span", { class: "badge " + cls }, text);
}

function treeNode(libId, it) {
  const li = h("li", { role: "treeitem", "aria-expanded": it.folder ? "false" : null });
  const childUl = h("ul", { role: "group" });
  childUl.hidden = true;
  const twisty = h("button", { class: "twisty" + (it.folder ? "" : " leaf"), "aria-label": it.name, tabindex: it.folder ? "0" : "-1",
    onclick: async (e) => { e.stopPropagation(); if (!it.folder) return;
      const open = li.getAttribute("aria-expanded") === "true";
      li.setAttribute("aria-expanded", String(!open)); twisty.textContent = open ? "▸" : "▾";
      childUl.hidden = open; if (!open && !childUl.childElementCount) await loadChildren(libId, it.path, childUl); } }, it.folder ? "▸" : "");
  const extra = it.folder && it.old_files ? h("span", { class: "muted" }, " (" + it.old_files + " " + t("old_files") + ", " + fmtSize(it.old_bytes) + ")") : null;
  const rule = it.retention_rule ? h("span", { class: "badge b-pinned" }, it.retention_rule) : null;
  const menuBtn = h("button", { "aria-haspopup": "menu", "aria-label": t("actions") + " : " + it.name, onclick: (e) => { e.stopPropagation(); openMenu(e.currentTarget.getBoundingClientRect().left - 200, e.currentTarget.getBoundingClientRect().bottom, libId, it, li); } }, ic("more_horiz"));
  const row = h("div", { class: "node", oncontextmenu: (e) => { e.preventDefault(); openMenu(e.clientX, e.clientY, libId, it, li); } },
    h("span", { class: "name" }, twisty, it.folder ? "📁 " : "📄 ", h("span", {}, it.name), extra, rule),
    h("span", { class: "muted" }, fmtDate(it.modified)), h("span", { class: "num" }, it.folder ? fmtSize(it.bytes) : fmtSize(it.size)),
    h("span", {}, badge(it), it.status === "pinned" && it.pinned_by !== undefined && it.pinned_by !== it.path ? h("span", { class: "muted" }, " (" + t("pinned_by") + " /" + it.pinned_by + ")") : null),
    menuBtn);
  li.append(row, childUl);
  return li;
}

async function openMenu(x, y, libId, it, li) {
  closeMenu();
  const rules = await api("/rules");
  const own = (kind) => rules.find((r) => r.library_id === libId && r.path === it.path && r.kind === kind);
  const items = [];
  const refresh = async () => { const ul = li.parentElement; const parentPath = it.path.split("/").slice(0, -1).join("/"); await loadChildren(libId, parentPath, ul); };
  if (it.status === "archived" && it.catalog_id)
    items.push([t("restore"), async () => { if (await confirmDialog(t("confirm_restore"))) { await api("/catalog/" + it.catalog_id + "/restore", { method: "POST" }); toast(t("queued")); } }]);
  if (it.folder)
    items.push([t("restore_folder"), async () => {
      const q = { library_id: libId, path: it.path };
      const pre = await api("/restore-folder", { method: "POST", body: q });
      if (!pre.files) { toast(t("restore_folder_none")); return; }
      const body = h("div", {}, h("p", {}, pre.files + " " + t("restore_folder_count") + " — " + fmtSize(pre.bytes)),
        pre.edited_on_nas ? h("p", { class: "muted" }, pre.edited_on_nas + " " + t("restore_folder_edited")) : null,
        SESSION.mode === "dry-run" ? h("p", { class: "muted" }, t("dryrun_note")) : null);
      if (await confirmDialog(t("restore_folder_title") + " : /" + it.path, body)) {
        const r = await api("/restore-folder", { method: "POST", body: { ...q, confirm: true } }); toast(r.queued + " " + t("queued"));
      }
    }]);
  if (own("never")) items.push([t("unpin"), async () => { await api("/rules/" + own("never").id, { method: "DELETE" }); await refresh(); }]);
  else if (it.status === "pinned") items.push([t("pinned_by") + " /" + (it.pinned_by || ""), null]);
  else if (it.status !== "archived") items.push([t("pin"), async () => { await api("/rules", { method: "POST", body: { library_id: libId, path: it.path, kind: "never" } }); await refresh(); }]);
  if (it.folder) items.push([t("retention_custom"), async () => {
    const v = await promptDialog(t("retention_custom"), t("retention_prompt"), (own("retention") || {}).value || "");
    if (v) { await api("/rules", { method: "POST", body: { library_id: libId, path: it.path, kind: "retention", value: v } }); await refresh(); } }]);
  if (own("retention")) items.push([t("delete") + " : " + t("retention"), async () => { await api("/rules/" + own("retention").id, { method: "DELETE" }); await refresh(); }]);
  if (!it.folder && it.status !== "archived" && it.status !== "pinned")
    items.push([t("archive_now"), async () => { if (await confirmDialog(t("confirm_archive") + " " + it.name, h("p", { class: "muted" }, SESSION.mode === "dry-run" ? t("dryrun_note") : ""))) {
      const r = await api("/items/archive", { method: "POST", body: { library_id: libId, item_ids: [it.id] } }); toast(r.dry_run ? t("dryrun_note") : t("queued")); } }]);
  if (it.web_url && !it.folder) items.push([t("open_sp"), () => window.open(it.web_url, "_blank", "noopener")]);
  MENU = h("div", { class: "menu", role: "menu" }, items.map(([label, fn]) => h("button", { role: "menuitem", disabled: !fn, onclick: (e) => { e.stopPropagation(); closeMenu(); if (fn) safe(fn)(); } }, label)));
  MENU.style.left = Math.max(8, Math.min(x, window.innerWidth - 260)) + "px";
  MENU.style.top = Math.max(8, Math.min(y, window.innerHeight - 40 * items.length - 20)) + "px";
  document.body.append(MENU);
  const first = MENU.querySelector("button:not(:disabled)"); if (first) first.focus();
}

// --------------------------------------------------------------- catalog
async function viewCatalog() {
  const q = h("input", { id: "q", type: "search", placeholder: t("search"), value: sessionStorage.getItem("sc_q") || "" });
  const stSel = h("select", { id: "st", "aria-label": t("state") }, ["", "archived", "nas_modified", "stored", "restored", "failed", "skipped"].map((s) => h("option", { value: s }, s === "nas_modified" ? t("only_nas_modified") : s || t("all"))));
  const out = h("div", {});
  let offset = 0;
  const rowActions = (r) => {
    if (r.state === "archived" && r.nas_state === "modified") {
      return h("button", { class: "primary", onclick: safe(async () => {
        if (await confirmDialog(t("confirm_push_nas") + " " + r.name)) { await api("/catalog/" + r.id + "/push-nas", { method: "POST" }); toast(t("queued")); }
      }) }, ic("upload", "sm"), t("push_nas"));
    }
    if (r.state === "archived" && r.nas_state === "missing") return null;
    if (r.state === "archived") {
      return h("button", { onclick: safe(async () => {
        if (await confirmDialog(t("confirm_restore") + " " + r.name)) { await api("/catalog/" + r.id + "/restore", { method: "POST" }); toast(t("queued")); }
      }) }, t("restore"));
    }
    if (r.state === "failed") {
      return h("button", { onclick: safe(async () => { await api("/catalog/" + r.id + "/retry", { method: "POST" }); load(); }) }, ic("refresh", "sm"), t("retry"));
    }
    return null;
  };
  const stateBadge = (s, nas) => nas === "modified" ? h("span", { class: "badge b-archivable" }, t("nas_modified"))
    : nas === "missing" ? h("span", { class: "badge b-bad" }, t("nas_missing"))
    : h("span", { class: "badge " + (s === "failed" ? "b-bad" : s === "archived" ? "b-archived" : "b-active") }, s);
  const catalogRow = (r) => h("tr", {},
    h("td", {}, h("div", {}, r.orig_path), h("div", { class: "muted" }, r.library + (r.error ? " — " + r.error : ""))),
    h("td", { class: "num" }, fmtSize(r.size)), h("td", {}, fmtDate(r.modified)), h("td", {}, stateBadge(r.state, r.nas_state)),
    h("td", {}, fmtDate(r.archived_at)), h("td", {}, rowActions(r)));
  const load = safe(async () => {
    sessionStorage.setItem("sc_q", q.value);
    const d = await api("/catalog?q=" + encodeURIComponent(q.value) + "&state=" + stSel.value + "&offset=" + offset + "&limit=100");
    const head = h("thead", {}, h("tr", {}, [t("path"), t("size"), t("modified"), t("state"), t("when"), ""].map((c) => h("th", {}, c))));
    const table = d.items.length
      ? h("div", { class: "scroll" }, h("table", {}, head, h("tbody", {}, d.items.map(catalogRow))))
      : h("p", { class: "muted" }, t("none"));
    const prev = h("button", { disabled: offset === 0, onclick: () => { offset = Math.max(0, offset - 100); load(); } }, "‹");
    const next = h("button", { disabled: offset + 100 >= d.total, onclick: () => { offset += 100; load(); } }, "›");
    out.replaceChildren(table, h("div", { class: "row spread" }, h("span", { class: "muted" }, d.total + " " + t("files")), h("span", {}, prev, " ", next)));
  });
  q.addEventListener("input", () => { offset = 0; clearTimeout(q._t); q._t = setTimeout(load, 250); });
  stSel.addEventListener("change", () => { offset = 0; load(); });
  shell([h("h2", {}, t("catalog")), h("div", { class: "row" }, h("label", { for: "q", class: "muted", style: null }, t("search")), q, stSel), out]);
  load();
}

// --------------------------------------------------------------- journal
async function viewJournal() {
  const q = h("input", { id: "jq", type: "search", placeholder: t("search") });
  const act = h("select", { id: "ja", "aria-label": t("action") }, [["", t("all_actions")], ["event", t("events")], ["detected", "detected"], ["copied", "copied"], ["verified", "verified"], ["deleted", "deleted"], ["stub_created", "stub_created"], ["restored", "restored"], ["skipped", "skipped"], ["error", "error"]].map(([v, l]) => h("option", { value: v }, l)));
  const out = h("div", {});
  const load = safe(async () => {
    const rows = await api("/journal?limit=300&action=" + act.value + "&q=" + encodeURIComponent(q.value));
    out.replaceChildren(rows.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, [t("when"), t("run"), t("action"), t("path"), t("size"), "ms"].map((c) => h("th", {}, c)))),
      h("tbody", {}, rows.map((r) => h("tr", { class: r.action.startsWith("event:") ? "is-event" : "" }, h("td", {}, fmtDateTime(r.ts)), h("td", {}, r.run ?? ""), h("td", {}, h("span", { class: "badge " + (r.action === "error" || r.action === "event:login_failed" ? "b-bad" : r.action.startsWith("skipped") ? "b-archivable" : r.action.startsWith("event:") ? "b-archived" : "b-ok") }, r.action.replace("event:", ""))),
        h("td", {}, h("div", {}, [r.library, r.path].filter(Boolean).join(" / ")), r.detail ? h("div", { class: "muted" }, r.detail) : null), h("td", { class: "num" }, r.size != null ? fmtSize(r.size) : ""), h("td", { class: "num" }, r.duration_ms ?? ""))))))
      : h("p", { class: "muted" }, t("none")));
  });
  q.addEventListener("input", () => { clearTimeout(q._t); q._t = setTimeout(load, 250); }); act.addEventListener("change", load);
  shell([h("h2", {}, t("journal")), h("p", { class: "muted" }, t("journal_where")), h("div", { class: "row" }, q, act,
    h("a", { class: "btn", href: "/api/journal/download?format=log", download: "sharecellar-journal.log" }, ic("download"), t("download_log") + " (.log)"),
    h("a", { class: "btn", href: "/api/journal/download?format=jsonl", download: "sharecellar-journal.jsonl" }, ic("download"), ".jsonl"),
    h("button", { onclick: safe(async () => { const v = await api("/journal/verify"); toast(v.message + " (" + v.lines + ")", !v.ok); }) }, ic("verified_user"), t("verify"))), out]);
  load();
}

// ----------------------------------------------------------------- rules
async function viewRules() {
  const rules = await api("/rules");
  shell([h("h2", {}, t("rules")),
    h("p", {}, h("button", { onclick: safe(async () => { const y = await api("/rules/export"); const a = h("a", { href: URL.createObjectURL(new Blob([y], { type: "text/yaml" })), download: "sharecellar-rules.yaml" }); document.body.append(a); a.click(); a.remove(); }) }, ic("download"), t("export_yaml"))),
    rules.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, [t("library"), t("path"), t("rule_kind"), t("note"), ""].map((c) => h("th", {}, c)))),
      h("tbody", {}, rules.map((r) => h("tr", {}, h("td", {}, r.library), h("td", {}, "/" + r.path), h("td", {}, r.kind === "never" ? t("never") : t("retention") + " " + r.value), h("td", {}, (r.note || "") + (r.created_by ? " (" + r.created_by + ")" : "")),
        h("td", {}, h("button", { class: "danger", onclick: safe(async () => { await api("/rules/" + r.id, { method: "DELETE" }); render(); }) }, ic("delete", "sm"), t("delete")))))))) : h("p", { class: "muted" }, t("none"))]);
}

// ------------------------------------------------------------------ plan
async function viewPlan() {
  const p = await api("/plan");
  const rows = p.items.length ? h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, [t("library"), t("path"), t("size"), t("modified"), t("retention")].map((c) => h("th", {}, c)))),
    h("tbody", {}, p.items.map((i) => h("tr", {}, h("td", {}, i.library), h("td", {}, i.path), h("td", { class: "num" }, fmtSize(i.size)), h("td", {}, fmtDate(i.modified)), h("td", {}, i.rule)))))) : h("p", { class: "muted" }, t("none"));
  const skipped = Object.entries(p.skipped).map(([k, v]) => h("li", {}, "skipped:" + k + " = " + v));
  const confirmBtn = h("button", { class: "primary", disabled: !p.deletions_allowed || p.confirmed || p.count === 0, onclick: safe(async () => {
    const pw = await promptDialog(t("plan_confirm"), t("plan_confirm_help"), "", "password");
    if (pw) { await api("/confirm-deletions", { method: "POST", body: { plan_id: p.plan_id, password: pw } }); toast(t("confirmed")); render(); } }) }, t("plan_confirm"));
  shell([h("h2", {}, t("plan_title")),
    h("div", { class: "banner" }, h("strong", {}, p.count + " " + t("plan_count")), " — " + p.human + " — id " , h("code", {}, p.plan_id)),
    !p.deletions_allowed ? h("div", { class: "banner warn" }, t("deletions_blocked")) : null,
    h("div", { class: "row" }, confirmBtn,
      p.confirmed ? [h("span", { class: "badge b-ok" }, t("confirmed")), h("button", { onclick: safe(async () => { await api("/revoke-deletions", { method: "POST" }); render(); }) }, ic("lock"), t("revoke"))] : h("span", { class: "badge b-archivable" }, t("not_confirmed"))),
    skipped.length ? [h("h3", {}, t("plan_skipped")), h("ul", {}, skipped)] : null, h("h3", {}, t("plan_title")), rows]);
}

// ------------------------------------------------------------------ boot
const VIEWS = { overview: viewOverview, explorer: viewExplorer, catalog: viewCatalog, journal: viewJournal, rules: viewRules, plan: viewPlan };
async function render() {
  if (!SESSION || !SESSION.authenticated) return loginView(SESSION && SESSION.setup_required);
  closeMenu();
  const v = VIEWS[route()] || viewOverview;
  try { await v(); } catch (e) { if (e.message !== "auth") { shell([h("div", { class: "banner bad", role: "alert" }, t("error") + " : " + e.message)]); } }
  document.getElementById("main")?.focus({ preventScroll: true });
}
async function boot() {
  try { SESSION = await api("/session", { quiet: true }); } catch (e) { SESSION = { authenticated: false }; }
  if (SESSION.language && !localStorage.getItem("sc_lang")) LANG = SESSION.language;
  render();
}
window.addEventListener("hashchange", render);
boot();
