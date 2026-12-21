/* ShareCellar web UI — vanilla JS, no dependencies. Untrusted text (file names) only ever goes
   through textContent / text nodes, never innerHTML. */
"use strict";

const I18N = {
  fr: {
    tagline: "Archivage SharePoint → NAS",
    overview: "Vue d'ensemble", explorer: "Explorateur", catalog: "Catalogue", journal: "Journal", rules: "Règles", plan: "Plan & autorisation", settings: "Paramètres",
    logout: "Déconnexion", login: "Connexion", username: "Identifiant", password: "Mot de passe", signin: "Se connecter",
    setup: "Première configuration", setup_help: "Aucun compte n'existe. Saisissez le jeton affiché dans le journal du conteneur, puis créez le compte administrateur.",
    token: "Jeton de configuration", create: "Créer le compte", pw_min: "12 caractères minimum",
    mode: "Mode", mode_dry: "Simulation : rien n'est copié ni supprimé.", mode_copy: "Pilote : les fichiers sont copiés et vérifiés sur le NAS, SharePoint n'est jamais modifié.",
    mode_live: "Actif : les fichiers vérifiés sont supprimés de SharePoint.",
    archived_files: "Fichiers archivés", freed: "Espace libéré", saving: "Économie estimée / mois", next_run: "Prochain passage",
    run_now: "Lancer maintenant", sync: "Actualiser l'inventaire", kill_on: "Arrêt d'urgence", kill_off: "Lever l'arrêt d'urgence",
    killed: "ARRÊT D'URGENCE ACTIF : plus aucune action ne sera lancée.", running: "Un traitement est en cours…",
    sources: "Sites SharePoint", files: "fichiers", last_sync: "Inventaire", never_synced: "pas encore synchronisé",
    recent_runs: "Derniers passages", jobs: "Actions demandées", status: "Statut", size: "Taille", modified: "Modifié",
    name: "Nom", actions: "Actions", search: "Rechercher", state: "État", all: "Tous", path: "Chemin", library: "Bibliothèque",
    s_active: "actif", s_archivable: "archivable", s_pinned: "épinglé", s_archived: "archivé", s_stub: "raccourci", s_stored: "copié (SharePoint intact)",
    pin: "Ne jamais archiver", unpin: "Retirer l'épinglage", pinned_by: "Épinglé via", retention_custom: "Rétention personnalisée…",
    archive_now: "Archiver maintenant", restore: "Restaurer", open_sp: "Ouvrir dans SharePoint",
    nas_modified: "Modifié sur le NAS", nas_missing: "Introuvable sur le NAS", push_nas: "Remonter la version du NAS",
    confirm_push_nas: "Ce fichier a été modifié sur le NAS. Remonter CETTE version dans SharePoint (elle sera datée de sa dernière modification réelle) ?",
    restore_folder: "Remonter le dossier…", restore_folder_title: "Remonter ce dossier dans SharePoint", restore_folder_none: "Aucun fichier archivé dans ce dossier.",
    restore_folder_count: "fichier(s) archivé(s)", restore_folder_edited: "dont modifié(s) sur le NAS (leur version du NAS sera remontée)",
    nas_work: "Travail sur le NAS", nas_work_modified: "modifié(s) sur le NAS", nas_work_missing: "introuvable(s)",
    nas_mode_manual: "Remontée manuelle", nas_mode_auto: "Remontée automatique après", nas_minutes: "min",
    retention_prompt: "Durée de rétention pour ce dossier (ex. 10y, 18m, 90d)",
    confirm_archive: "Archiver ce fichier maintenant ?", confirm_restore: "Restaurer ce fichier dans SharePoint ?",
    queued: "Action mise en file d'attente.", dryrun_note: "Mode simulation : l'action sera enregistrée mais rien ne sera modifié.",
    cancel: "Annuler", ok: "Valider", close: "Fermer", delete: "Supprimer", save: "Enregistrer", saved: "Enregistré",
    export_yaml: "Exporter en YAML", rule_kind: "Type", never: "Ne jamais archiver", retention: "Rétention", note: "Note",
    rules_help: "Les dossiers épinglés ne sont jamais archivés ; une durée de rétention peut être fixée dossier par dossier.",
    verify: "Vérifier l'intégrité", plan_title: "Plan d'archivage", plan_count: "fichiers à archiver", plan_skipped: "Exclus", plan_confirm: "Autoriser les suppressions",
    plan_confirm_help: "Les suppressions dans SharePoint restent bloquées tant que vous ne les autorisez pas ici, après avoir relu ce plan. Saisissez votre mot de passe pour confirmer.",
    confirmed: "Suppressions autorisées", not_confirmed: "Suppressions non autorisées", revoke: "Révoquer l'autorisation",
    deletions_blocked: "La configuration n'autorise pas les suppressions (mode « live » et safety.allow_deletions requis dans config.yaml).",
    failed: "en échec", retry: "Réessayer", none: "Aucun résultat", loading: "Chargement…", error: "Erreur", action: "Action", result: "Résultat",
    when: "Date", run: "Passage", candidates: "Candidats", archived: "Archivés", errors: "Erreurs", skipped: "Ignorés",
    theme_dark: "Thème sombre", theme_light: "Thème clair", language: "Langue", change_pw: "Mot de passe", current_pw: "Mot de passe actuel", new_pw: "Nouveau mot de passe",
    events: "Événements", all_actions: "Tout", folder_empty: "Dossier vide", old_files: "anciens", sync_started: "Traitement lancé.",
    explorer_empty: "Aucun site synchronisé pour l'instant. Ajoutez un site dans Paramètres, puis actualisez l'inventaire.",
    only_nas_modified: "Modifiés sur le NAS",
    /* journal */
    j_journal: "Journal", j_runs: "Passages", j_files: "Fichiers de logs", journal_where: "Journal permanent, conservé avec l'archive : jamais tourné ni purgé.",
    logs_where: "Dossier des logs sur le NAS", logs_help: "Des fichiers texte lisibles : journal.log (tout ce qui se passe, jour par jour), runs.log (une ligne par passage) et le détail de chaque passage dans le dossier runs.",
    view: "Afficher", download: "Télécharger", file: "Fichier", modified_on: "Modifié le",
    /* paramètres */
    s_sources: "Sites SharePoint", s_general: "Général", s_security: "Sécurité et stockage",
    add_site: "Ajouter un site SharePoint", edit: "Modifier", site_label: "Nom affiché", site_url: "Adresse du site SharePoint",
    site_url_hint: "Par exemple https://contoso.sharepoint.com/sites/Compta", find_site: "Rechercher le site", pick_libs: "Bibliothèques à archiver",
    nas_folder: "Dossier sur le NAS", nas_auto: "Automatique (racine s'il n'y a qu'un site, sinon un dossier au nom du site)", nas_root: "À la racine de l'archive", nas_sub: "Dans un sous-dossier",
    nas_sub_name: "Nom du sous-dossier", lib_folder: "Sous-dossier de la bibliothèque (vide = automatique)", site_retention: "Rétention de ce site", retention_inherit: "Hérite du réglage général",
    exclusions: "Exclusions (une par ligne, ex. **/Modèles/**)", will_land: "Les fichiers seront rangés dans", site_paused: "En pause", site_active: "Actif",
    confirm_remove_site: "Retirer ce site de la configuration ? Aucun fichier n'est supprimé.", remove: "Retirer", paused_help: "Un site en pause n'est ni synchronisé ni archivé.",
    default_retention: "Rétention par défaut", retention_hint: "Durée sans modification avant archivage : 90d, 18m, 5y…", schedule: "Planification", custom: "Personnalisée",
    sch_daily2: "Tous les jours à 2 h", sch_daily23: "Tous les jours à 23 h", sch_sat: "Le samedi à 3 h", sch_mon: "Le lundi à 3 h", cron_hint: "Expression cron, heure du conteneur",
    nas_edits_title: "Fichiers modifiés sur le NAS", nas_edits_help: "Si quelqu'un modifie un fichier archivé, il est repéré. En manuel, on le remonte à la demande ; en automatique, il retourne seul dans SharePoint une fois laissé tranquille.",
    nas_manual: "Manuel (à la demande)", nas_auto_mode: "Automatique", settle: "Remonter après (minutes sans modification)", scan: "Vérifier toutes les (minutes)",
    shortcuts_title: "Raccourcis", unc_prefix: "Chemin réseau de l'archive", unc_hint: "Ce que voient les postes, par exemple \\\\NAS\\archives. Utilisez un nom ou une adresse que les PC savent résoudre.",
    readonly_cfg: "Ces réglages se changent dans config.yaml sur le NAS (volontairement hors de l'interface).",
    cfg_mode: "Mode", cfg_deletions: "Suppressions autorisées (config)", cfg_method: "Méthode de suppression", cfg_root: "Dossier d'archive (conteneur)", cfg_sidecars: "Fiches de description", cfg_logs: "Dossier des logs",
    sidecar_hidden: "Dossier caché .sharecellar", sidecar_beside: "À côté de chaque fichier", yes: "oui", no: "non",
    settings_file: "Réglages enregistrés dans /data/settings.yaml (interface web)", settings_cfg: "Réglages lus dans config.yaml",
    not_editable: "Cette instance n'a pas de fichier de configuration modifiable.",
    step_find: "Trouver le site", step_set: "Régler l'archivage", no_libs: "Aucune bibliothèque de documents trouvée sur ce site.",
  },
  en: {
    tagline: "SharePoint → NAS archiving",
    overview: "Overview", explorer: "Explorer", catalog: "Catalog", journal: "Journal", rules: "Rules", plan: "Plan & authorization", settings: "Settings",
    logout: "Sign out", login: "Sign in", username: "Username", password: "Password", signin: "Sign in",
    setup: "First-time setup", setup_help: "No account exists yet. Enter the token printed in the container log, then create the administrator account.",
    token: "Setup token", create: "Create account", pw_min: "at least 12 characters",
    mode: "Mode", mode_dry: "Simulation: nothing is copied or deleted.", mode_copy: "Pilot: files are copied and verified to the NAS; SharePoint is never modified.",
    mode_live: "Live: verified files are deleted from SharePoint.",
    archived_files: "Archived files", freed: "Space freed", saving: "Estimated saving / month", next_run: "Next run",
    run_now: "Run now", sync: "Refresh inventory", kill_on: "Emergency stop", kill_off: "Lift emergency stop",
    killed: "EMERGENCY STOP ACTIVE: no further action will start.", running: "A task is running…",
    sources: "SharePoint sites", files: "files", last_sync: "Inventory", never_synced: "not synced yet",
    recent_runs: "Recent runs", jobs: "Requested actions", status: "Status", size: "Size", modified: "Modified",
    name: "Name", actions: "Actions", search: "Search", state: "State", all: "All", path: "Path", library: "Library",
    s_active: "active", s_archivable: "archivable", s_pinned: "pinned", s_archived: "archived", s_stub: "shortcut", s_stored: "copied (SharePoint intact)",
    pin: "Never archive", unpin: "Remove pin", pinned_by: "Pinned via", retention_custom: "Custom retention…",
    archive_now: "Archive now", restore: "Restore", open_sp: "Open in SharePoint",
    nas_modified: "Modified on the NAS", nas_missing: "Missing on the NAS", push_nas: "Push the NAS version back",
    confirm_push_nas: "This file was modified on the NAS. Push THIS version back to SharePoint (dated with its real last modification)?",
    restore_folder: "Restore folder…", restore_folder_title: "Bring this folder back to SharePoint", restore_folder_none: "No archived file in this folder.",
    restore_folder_count: "archived file(s)", restore_folder_edited: "of which modified on the NAS (their NAS version will be pushed back)",
    nas_work: "Work done on the NAS", nas_work_modified: "modified on the NAS", nas_work_missing: "missing",
    nas_mode_manual: "Manual push back", nas_mode_auto: "Automatic push back after", nas_minutes: "min",
    retention_prompt: "Retention for this folder (e.g. 10y, 18m, 90d)",
    confirm_archive: "Archive this file now?", confirm_restore: "Restore this file to SharePoint?",
    queued: "Action queued.", dryrun_note: "Simulation mode: the action is recorded but nothing is changed.",
    cancel: "Cancel", ok: "Confirm", close: "Close", delete: "Delete", save: "Save", saved: "Saved",
    export_yaml: "Export as YAML", rule_kind: "Type", never: "Never archive", retention: "Retention", note: "Note",
    rules_help: "Pinned folders are never archived; a retention period can be set folder by folder.",
    verify: "Verify integrity", plan_title: "Archiving plan", plan_count: "files to archive", plan_skipped: "Excluded", plan_confirm: "Authorize deletions",
    plan_confirm_help: "Deletions in SharePoint stay blocked until you authorize them here after reviewing this plan. Enter your password to confirm.",
    confirmed: "Deletions authorized", not_confirmed: "Deletions not authorized", revoke: "Revoke authorization",
    deletions_blocked: "The configuration does not allow deletions (mode 'live' and safety.allow_deletions are required in config.yaml).",
    failed: "failed", retry: "Retry", none: "No result", loading: "Loading…", error: "Error", action: "Action", result: "Result",
    when: "When", run: "Run", candidates: "Candidates", archived: "Archived", errors: "Errors", skipped: "Skipped",
    theme_dark: "Dark theme", theme_light: "Light theme", language: "Language", change_pw: "Password", current_pw: "Current password", new_pw: "New password",
    events: "Events", all_actions: "Everything", folder_empty: "Empty folder", old_files: "old", sync_started: "Task started.",
    explorer_empty: "No site synced yet. Add a site in Settings, then refresh the inventory.",
    only_nas_modified: "Modified on the NAS",
    j_journal: "Journal", j_runs: "Runs", j_files: "Log files", journal_where: "Permanent journal, kept with the archive: never rotated or purged.",
    logs_where: "Logs folder on the NAS", logs_help: "Readable text files: journal.log (everything that happens, day by day), runs.log (one line per run) and each run's detail in the runs folder.",
    view: "View", download: "Download", file: "File", modified_on: "Modified",
    s_sources: "SharePoint sites", s_general: "General", s_security: "Security and storage",
    add_site: "Add a SharePoint site", edit: "Edit", site_label: "Display name", site_url: "SharePoint site address",
    site_url_hint: "For example https://contoso.sharepoint.com/sites/Finance", find_site: "Find the site", pick_libs: "Libraries to archive",
    nas_folder: "Folder on the NAS", nas_auto: "Automatic (root when there is one site, otherwise a folder named after the site)", nas_root: "At the root of the archive", nas_sub: "In a sub-folder",
    nas_sub_name: "Sub-folder name", lib_folder: "Library sub-folder (empty = automatic)", site_retention: "Retention for this site", retention_inherit: "Inherits the general setting",
    exclusions: "Exclusions (one per line, e.g. **/Templates/**)", will_land: "Files will be stored in", site_paused: "Paused", site_active: "Active",
    confirm_remove_site: "Remove this site from the configuration? No file is deleted.", remove: "Remove", paused_help: "A paused site is neither synced nor archived.",
    default_retention: "Default retention", retention_hint: "Time without modification before archiving: 90d, 18m, 5y…", schedule: "Schedule", custom: "Custom",
    sch_daily2: "Every day at 2 am", sch_daily23: "Every day at 11 pm", sch_sat: "Saturdays at 3 am", sch_mon: "Mondays at 3 am", cron_hint: "Cron expression, container time",
    nas_edits_title: "Files modified on the NAS", nas_edits_help: "If someone edits an archived file it is noticed. In manual mode you push it back on request; in automatic mode it goes back to SharePoint by itself once left alone.",
    nas_manual: "Manual (on request)", nas_auto_mode: "Automatic", settle: "Push back after (minutes without change)", scan: "Check every (minutes)",
    shortcuts_title: "Shortcuts", unc_prefix: "Network path of the archive", unc_hint: "What PCs see, for example \\\\NAS\\archives. Use a name or address the PCs can resolve.",
    readonly_cfg: "These settings are changed in config.yaml on the NAS (deliberately outside the web UI).",
    cfg_mode: "Mode", cfg_deletions: "Deletions allowed (config)", cfg_method: "Deletion method", cfg_root: "Archive folder (container)", cfg_sidecars: "Description files", cfg_logs: "Logs folder",
    sidecar_hidden: "Hidden .sharecellar folder", sidecar_beside: "Next to each file", yes: "yes", no: "no",
    settings_file: "Settings saved in /data/settings.yaml (web UI)", settings_cfg: "Settings read from config.yaml",
    not_editable: "This instance has no editable configuration file.",
    step_find: "Find the site", step_set: "Set up archiving", no_libs: "No document library found on this site.",
  },
};
const ACTION_LABEL = {
  fr: { detected: "détecté", copied: "copié", verified: "vérifié", deleted: "supprimé", stub_created: "raccourci créé", restored: "restauré", error: "erreur", nas_modified: "modifié sur le NAS", nas_missing: "absent du NAS" },
  en: { detected: "detected", copied: "copied", verified: "verified", deleted: "deleted", stub_created: "shortcut created", restored: "restored", error: "error", nas_modified: "modified on the NAS", nas_missing: "missing on the NAS" },
};
const EVENT_LABEL = {
  fr: { run_started: "passage démarré", run_finished: "passage terminé", service_started: "service démarré", login: "connexion", login_failed: "connexion refusée", user_created: "compte créé", password_changed: "mot de passe changé", deletions_confirmed: "suppressions autorisées", deletions_revoked: "autorisation retirée", emergency_stop: "arrêt d'urgence", emergency_stop_lifted: "arrêt d'urgence levé", restore_requested: "restauration demandée", rule_set: "règle enregistrée", config_changed: "configuration modifiée" },
  en: { run_started: "run started", run_finished: "run finished", service_started: "service started", login: "sign-in", login_failed: "sign-in refused", user_created: "account created", password_changed: "password changed", deletions_confirmed: "deletions authorized", deletions_revoked: "authorization withdrawn", emergency_stop: "emergency stop", emergency_stop_lifted: "emergency stop lifted", restore_requested: "restore requested", rule_set: "rule saved", config_changed: "configuration changed" },
};

let LANG = localStorage.getItem("sc_lang") || "fr";
let SESSION = null;
const t = (k) => (I18N[LANG] && I18N[LANG][k]) || I18N.en[k] || k;
const actionLabel = (a) => (a.startsWith("event:") ? (EVENT_LABEL[LANG][a.slice(6)] || a.slice(6)) : a.startsWith("skipped:") ? (LANG === "fr" ? "ignoré : " : "skipped: ") + a.slice(8) : ACTION_LABEL[LANG][a] || a);

// ---------------------------------------------------------------- helpers
const ic = (name, cls) => h("span", { class: "ms " + (cls || ""), "aria-hidden": "true" }, name);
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
    else if (k === "value") el.value = v;
    else if (v === true) el.setAttribute(k, "");
    else el.setAttribute(k, v);
  }
  for (const kid of kids.flat(Infinity)) {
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
const loc = () => (LANG === "fr" ? "fr-FR" : "en-GB");
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString(loc()) : "");
const fmtDateTime = (s) => (s ? new Date(s).toLocaleString(loc(), { dateStyle: "short", timeStyle: "medium" }) : "");
const fmtShort = (s) => (s ? new Date(s).toLocaleString(loc(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "");
const fmtNum = (n) => Number(n || 0).toLocaleString(loc());
const runDetail = (d) => {
  const m = Object.fromEntries([...(d || "").matchAll(/(\w+)=(\S+)/g)].map((x) => [x[1], x[2]]));
  if (!m.candidates) return d;
  return m.status + " · " + m.candidates + " " + t("candidates").toLowerCase() + " · " + m.archived + " " + t("archived").toLowerCase() + " · " + m.skipped + " " + t("skipped").toLowerCase() + " · " + m.errors + " " + t("errors").toLowerCase();
};
const lastSeg = (u) => String(u || "").replace(/\/+$/, "").split("/").pop();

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
    try { const j = await res.json(); detail = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail); } catch (_) { /* keep statusText */ }
    throw new Error(detail);
  }
  const ct = res.headers.get("content-type") || "";
  return ct.includes("json") ? res.json() : res.text();
}
const safe = (fn) => async (...a) => { try { return await fn(...a); } catch (e) { if (e.message !== "auth") toast(e.message, true); } };

// ---- dialogs
function openDialog(title, bodyNodes, { wide = false, buttons = [] } = {}) {
  return new Promise((resolve) => {
    const dlg = h("dialog", { class: wide ? "wide" : "", "aria-labelledby": "dlg-title" });
    const row = h("div", { class: "actions" }, buttons.map((b) => h("button", { type: "button", class: b.primary ? "primary" : (b.danger ? "danger" : ""), id: b.id || null,
      onclick: async () => { if (b.onclick) { const keep = await b.onclick(dlg); if (keep === false) return; } dlg.close(b.value); } }, b.icon ? ic(b.icon, "sm") : null, b.label)));
    const form = h("form", { method: "dialog" }, h("h2", { id: "dlg-title" }, title), ...bodyNodes, row);
    form.addEventListener("submit", (e) => { e.preventDefault(); const p = buttons.find((b) => b.primary); if (p) row.querySelector(".primary").click(); });
    dlg.append(form);
    dlg.addEventListener("close", () => { const v = dlg.returnValue; dlg.remove(); resolve(v); });
    document.body.append(dlg);
    dlg.showModal();
    const first = dlg.querySelector("input:not([type=checkbox])"); if (first) first.focus();
  });
}
const confirmDialog = async (msg, extra, label) => (await openDialog(t("action"), [h("p", {}, msg), extra || null],
  { buttons: [{ label: t("cancel"), value: "no", icon: "close" }, { label: label || t("ok"), value: "yes", primary: true, icon: "check" }] })) === "yes";
async function promptDialog(title, label, value = "", type = "text") {
  const input = h("input", { type, value, id: "dlg-input", autocomplete: "off", required: true });
  const r = await openDialog(title, [h("div", { class: "field" }, h("label", { for: "dlg-input" }, label), input)],
    { buttons: [{ label: t("cancel"), value: "", icon: "close" }, { label: t("ok"), value: "ok", primary: true, icon: "check" }] });
  return r === "ok" ? input.value : null;
}

// ----------------------------------------------------------------- shell
const NAV = [["overview", "dashboard"], ["explorer", "folder_open"], ["catalog", "inventory_2"], ["journal", "history"], ["rules", "push_pin"], ["plan", "fact_check"], null, ["settings", "settings"]];
const ROUTES = NAV.filter(Boolean).map((r) => r[0]);
const route = () => (location.hash.replace("#/", "") || "overview").split("?")[0];
let BADGES = {};

function shell(module, content) {
  const cur = route();
  const root = document.getElementById("app");
  const dark = document.documentElement.dataset.theme === "dark";
  root.replaceChildren(h("div", { class: "layout" },
    h("aside", { id: "sidebar" },
      h("div", { class: "brand" }, LOGO(), h("div", {}, h("b", {}, "ShareCellar"), h("small", {}, t("tagline") + " · v" + SESSION.version))),
      h("nav", { "aria-label": "Main" }, NAV.map((n) => !n ? h("div", { class: "nav-sep" }) :
        h("a", { class: "sidebar-link m-" + n[0], href: "#/" + n[0], "aria-current": n[0] === cur ? "page" : null }, ic(n[1]), h("span", { class: "lbl" }, t(n[0])),
          BADGES[n[0]] ? h("span", { class: "pastille" }, BADGES[n[0]]) : null))),
      h("div", { class: "sidebar-foot" },
        h("div", { class: "row" }, h("span", { class: "mode " + SESSION.mode, title: t("mode") }, SESSION.mode.toUpperCase())),
        h("button", { class: "sidebar-link", onclick: () => { applyTheme(dark ? "light" : "dark"); render(); } }, ic(dark ? "light_mode" : "dark_mode"), h("span", { class: "lbl" }, dark ? t("theme_light") : t("theme_dark"))),
        h("select", { id: "lang", "aria-label": t("language"), onchange: (e) => { LANG = e.target.value; localStorage.setItem("sc_lang", LANG); render(); } },
          h("option", { value: "fr", selected: LANG === "fr" }, "Français"), h("option", { value: "en", selected: LANG === "en" }, "English")),
        h("button", { class: "sidebar-link", onclick: safe(changePassword), title: t("change_pw") }, h("span", { class: "avatar" }, SESSION.user.slice(0, 2)), h("span", { class: "lbl" }, SESSION.user)),
        h("button", { class: "sidebar-link", onclick: safe(async () => { await api("/logout", { method: "POST" }); SESSION = null; await boot(); }) }, ic("logout"), h("span", { class: "lbl" }, t("logout"))))),
    h("main", { id: "main", tabindex: "-1", class: "m-" + module }, content)));
  document.documentElement.lang = LANG;
}
const pageHead = (title, sub, ...actions) => h("div", { class: "page-head" }, h("div", {}, h("h1", { class: "titre-separateur" }, title), sub ? h("p", { class: "muted" }, sub) : null), h("div", { class: "row" }, actions));
const callout = (kind, icon, ...kids) => h("div", { class: "callout " + (kind || ""), role: kind === "bad" ? "alert" : null }, ic(icon), h("div", {}, kids));
const tabBar = (tabs, current, onPick) => h("div", { class: "tab-bar", role: "tablist" }, tabs.map(([id, label, count]) =>
  h("button", { class: "tab-item" + (id === current ? " active" : ""), role: "tab", "aria-selected": String(id === current), onclick: () => onPick(id) }, label, count ? h("span", { class: "pastille-onglet" }, count) : null)));
const tableOf = (heads, rows, numCols = []) => h("div", { class: "table-wrap scroll" }, h("table", { class: "tableau" },
  h("thead", {}, h("tr", {}, heads.map((c, i) => h("th", { class: numCols.includes(i) ? "num" : "" }, c)))), h("tbody", {}, rows)));

async function changePassword() {
  const cur = h("input", { type: "password", id: "cp-cur", autocomplete: "current-password", required: true });
  const nw = h("input", { type: "password", id: "cp-new", autocomplete: "new-password", required: true });
  const r = await openDialog(t("change_pw"), [h("div", { class: "field" }, h("label", { for: "cp-cur" }, t("current_pw")), cur), h("div", { class: "field" }, h("label", { for: "cp-new" }, t("new_pw") + " (" + t("pw_min") + ")"), nw)],
    { buttons: [{ label: t("cancel"), value: "", icon: "close" }, { label: t("ok"), value: "ok", primary: true, icon: "check" }] });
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
      await api(setupRequired ? "/setup" : "/login", { method: "POST", body, quiet: true });
      SESSION = await api("/session", { quiet: true }); render();
    } catch (ex) { err.textContent = ex.message; }
  } },
    h("div", { class: "brand" }, LOGO(), h("div", {}, h("b", {}, "ShareCellar"), h("small", {}, t("tagline")))),
    h("h2", {}, setupRequired ? t("setup") : t("login")),
    setupRequired ? h("p", { class: "muted" }, t("setup_help")) : null,
    setupRequired ? h("div", { class: "field" }, h("label", { for: "tok" }, t("token")), tok) : null,
    h("div", { class: "field" }, h("label", { for: "u" }, t("username")), u),
    h("div", { class: "field" }, h("label", { for: "p" }, t("password") + (setupRequired ? " (" + t("pw_min") + ")" : "")), p),
    h("button", { class: "primary", type: "submit" }, ic("login", "sm"), setupRequired ? t("create") : t("signin")), err);
  document.getElementById("app").replaceChildren(h("div", { class: "login-wrap" }, h("main", { id: "main" }, form)));
  u.focus();
}

// -------------------------------------------------------------- overview
const unc = (o, path) => (o.unc_prefix ? o.unc_prefix.replace(/[\\/]+$/, "") + (path && path !== "/" ? path.replace(/\//g, "\\") : "") : path);
async function viewOverview() {
  const o = await api("/overview");
  const modeText = { "dry-run": t("mode_dry"), copy: t("mode_copy"), live: t("mode_live") }[o.mode];
  const st = o.states.archived || { files: 0, bytes: 0 };
  const nasMod = o.nas_edits.modified;
  const sitesMap = new Map();
  for (const l of o.libraries) { if (!sitesMap.has(l.site)) sitesMap.set(l.site, { label: l.site_label, url: l.site, enabled: l.enabled, libs: [] }); sitesMap.get(l.site).libs.push(l); }
  const busy = () => { toast(t("sync_started")); setTimeout(render, 1500); };
  BADGES = { catalog: nasMod ? String(nasMod) : "" };
  shell("overview", [
    pageHead(t("overview"), null,
      h("button", { class: "primary", disabled: o.running, onclick: safe(async () => { await api("/run", { method: "POST" }); busy(); }) }, ic("play_arrow", "sm"), t("run_now")),
      h("button", { disabled: o.running, onclick: safe(async () => { await api("/sync", { method: "POST" }); busy(); }) }, ic("sync", "sm"), t("sync")),
      h("button", { class: o.kill_switch ? "" : "danger", onclick: safe(async () => { await api("/kill", { method: "POST", body: { on: !o.kill_switch } }); render(); }) }, ic(o.kill_switch ? "play_circle" : "stop_circle", "sm"), o.kill_switch ? t("kill_off") : t("kill_on"))),
    o.kill_switch ? callout("bad", "emergency_home", t("killed")) : null,
    callout(o.mode === "live" ? "bad" : o.mode === "copy" ? "warn" : "", o.mode === "live" ? "bolt" : o.mode === "copy" ? "content_copy" : "science",
      h("strong", {}, t("mode") + " " + o.mode.toUpperCase()), " — ", modeText, " ",
      o.mode === "live" ? h("span", { class: "badge " + (o.deletions_confirmed ? "b-ok" : "b-archivable") }, o.deletions_confirmed ? t("confirmed") : t("not_confirmed")) : null,
      o.running ? h("div", { class: "muted" }, t("running")) : null),
    h("div", { class: "grid" },
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("inventory_2", "sm"), t("archived_files")), h("div", { class: "val" }, fmtNum(st.files)), (o.states.stored || {}).files ? h("div", { class: "sub" }, fmtNum(o.states.stored.files) + " " + t("s_stored")) : null),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("cloud_done", "sm"), t("freed")), h("div", { class: "val" }, fmtSize(o.freed_bytes)), h("div", { class: "sub" }, "≈ $" + o.monthly_saving_usd.toFixed(2) + " / " + (LANG === "fr" ? "mois" : "month"))),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("schedule", "sm"), t("next_run")), h("div", { class: "val" }, o.next_run ? fmtShort(o.next_run) : "—"), h("div", { class: "sub" }, "cron " + o.schedule)),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("edit_document", "sm"), t("nas_work")), h("div", { class: "val" }, fmtNum(nasMod)),
        h("div", { class: "sub" }, t("nas_work_modified") + (o.nas_edits.missing ? " · " + o.nas_edits.missing + " " + t("nas_work_missing") : "") + " · " + (o.nas_edits.mode === "auto" ? t("nas_mode_auto") + " " + o.nas_edits.settle_minutes + " " + t("nas_minutes") : t("nas_mode_manual"))))),
    o.failed ? h("div", { style: null }, callout("bad", "error", o.failed + " " + t("failed"), " ", h("a", { href: "#/catalog" }, t("catalog")))) : null,
    h("h3", {}, t("sources")),
    sitesMap.size ? h("div", { class: "stack" }, [...sitesMap.values()].map((s) => h("div", { class: "card site" },
      h("div", { class: "site-head" }, ic("language", "lg"), h("div", { class: "grow" }, h("h3", {}, s.label), h("div", { class: "url" }, s.url)),
        s.enabled ? null : h("span", { class: "badge b-archivable" }, t("site_paused"))),
      s.libs.map((l) => {
        const pct = l.quota_total ? Math.min(100, (100 * l.quota_used) / l.quota_total) : 0;
        const bar = h("div", { class: "bar", role: "img", "aria-label": pct.toFixed(1) + " %" }, h("span", {})); bar.firstChild.style.width = Math.max(pct, 0.5) + "%";
        return h("div", { class: "lib", style: null },
          h("div", {}, h("div", { class: "name" }, ic("folder_open", "sm"), l.name), h("div", { class: "muted small" }, fmtNum(l.files) + " " + t("files"))),
          h("div", {}, h("div", { class: "route" }, ic("arrow_forward", "sm"), unc(o, l.path || "/")), l.quota_total ? [bar, h("div", { class: "muted small" }, fmtSize(l.quota_used) + " / " + fmtSize(l.quota_total))] : null),
          h("div", { class: "small" }, h("div", { class: "muted" }, t("retention")), h("strong", {}, l.retention || "—")),
          h("div", { class: "small" }, h("div", { class: "muted" }, t("archived")), h("strong", {}, fmtNum(l.archived_files)), h("span", { class: "muted" }, " · " + fmtSize(l.archived_bytes))));
      }),
      h("div", { class: "site-head small muted" }, ic("sync", "sm"), l0(s).last_sync ? t("last_sync") + " : " + fmtDateTime(l0(s).last_sync) : t("never_synced"))))) :
      callout("", "info", t("explorer_empty"), " ", h("a", { href: "#/settings" }, t("settings"))),
    h("h3", {}, t("recent_runs")), runsTable(o.runs),
    o.jobs.length ? [h("h3", {}, t("jobs")), jobsTable(o.jobs)] : null,
  ]);
}
const l0 = (s) => s.libs.reduce((a, b) => ((a.last_sync || "") >= (b.last_sync || "") ? a : b), s.libs[0]);
const statusBadge = (s) => h("span", { class: "badge " + ({ ok: "b-ok", done: "b-ok", failed: "b-bad", stopped: "b-archivable", running: "b-archived", queued: "b-active" }[s] || "b-active") }, s);
function runsTable(runs) {
  if (!runs.length) return h("p", { class: "muted" }, t("none"));
  return tableOf(["#", t("when"), t("mode"), t("status"), t("candidates"), t("archived"), t("skipped"), t("errors")],
    runs.map((r) => h("tr", {}, h("td", {}, r.id), h("td", {}, fmtDateTime(r.started_at)), h("td", {}, h("span", { class: "mode " + r.mode }, r.mode)), h("td", {}, statusBadge(r.status), r.note ? h("div", { class: "muted small" }, r.note) : null),
      h("td", { class: "num" }, fmtNum(r.candidates)), h("td", { class: "num" }, fmtNum(r.archived)), h("td", { class: "num" }, fmtNum(r.skipped)), h("td", { class: "num" }, fmtNum(r.errors)))), [4, 5, 6, 7]);
}
function jobsTable(jobs) {
  return tableOf(["#", t("action"), t("when"), t("status"), t("result")], jobs.map((j) => h("tr", {}, h("td", {}, j.id), h("td", {}, j.kind), h("td", {}, fmtDateTime(j.created_at)), h("td", {}, statusBadge(j.state)), h("td", { class: "muted" }, j.result || ""))));
}

// -------------------------------------------------------------- explorer
let MENU = null;
function closeMenu() { if (MENU) { MENU.remove(); MENU = null; } }
document.addEventListener("click", closeMenu);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });

async function viewExplorer() {
  const ov = await api("/overview");
  if (!ov.libraries.length) { shell("explorer", [pageHead(t("explorer")), callout("", "info", t("explorer_empty"), " ", h("a", { href: "#/settings" }, t("settings")))]); return; }
  const libId = Number(sessionStorage.getItem("sc_lib")) || ov.libraries[0].id;
  const pick = (id) => { sessionStorage.setItem("sc_lib", id); render(); };
  const cur = ov.libraries.find((l) => l.id === libId) || ov.libraries[0];
  const treeRoot = h("ul", { class: "tree", role: "tree", "aria-label": t("explorer") });
  shell("explorer", [pageHead(t("explorer"), cur.site_label + " › " + cur.name + (cur.path ? "  ·  " + unc(ov, cur.path) : "")),
    ov.libraries.length > 1 ? h("div", { class: "toolbar" }, tabBar(ov.libraries.map((l) => [String(l.id), l.site_label + " / " + l.name]), String(cur.id), pick)) : null,
    h("div", { class: "tree-card" },
      h("div", { class: "tree-head", "aria-hidden": "true" }, h("span", {}, t("name")), h("span", {}, t("modified")), h("span", { class: "num" }, t("size")), h("span", {}, t("status")), h("span", {})),
      treeRoot)]);
  await loadChildren(cur.id, "", treeRoot);
}
async function loadChildren(libId, path, ul) {
  ul.replaceChildren(h("li", { class: "muted", style: null }, h("div", { class: "node" }, t("loading"))));
  let data;
  try { data = await api("/tree?library_id=" + libId + "&path=" + encodeURIComponent(path)); } catch (e) { ul.replaceChildren(h("li", { class: "b-bad" }, e.message)); return; }
  ul.replaceChildren();
  if (!data.items.length) ul.append(h("li", { class: "muted", role: "none" }, h("div", { class: "node" }, t("folder_empty"))));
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
  const arrow = h("span", { class: "ms sm", "aria-hidden": "true" }, it.folder ? "chevron_right" : "");
  const twisty = h("button", { class: "twisty" + (it.folder ? "" : " leaf"), "aria-label": it.name, tabindex: it.folder ? "0" : "-1",
    onclick: async (e) => { e.stopPropagation(); if (!it.folder) return;
      const open = li.getAttribute("aria-expanded") === "true";
      li.setAttribute("aria-expanded", String(!open)); arrow.textContent = open ? "chevron_right" : "expand_more";
      childUl.hidden = open; if (!open && !childUl.childElementCount) await loadChildren(libId, it.path, childUl); } }, arrow);
  const extra = it.folder && it.old_files ? h("span", { class: "muted small" }, " " + it.old_files + " " + t("old_files") + " · " + fmtSize(it.old_bytes)) : null;
  const rule = it.retention_rule ? h("span", { class: "badge b-pinned" }, it.retention_rule) : null;
  const menuBtn = h("button", { class: "icon", "aria-haspopup": "menu", "aria-label": t("actions") + " : " + it.name, onclick: (e) => { e.stopPropagation(); const r = e.currentTarget.getBoundingClientRect(); openMenu(r.left - 240, r.bottom, libId, it, li); } }, ic("more_horiz"));
  const row = h("div", { class: "node", oncontextmenu: (e) => { e.preventDefault(); openMenu(e.clientX, e.clientY, libId, it, li); } },
    h("span", { class: "name" }, twisty, ic(it.folder ? "folder" : "description", it.folder ? "folder-ic" : ""), h("span", {}, it.name), extra, rule),
    h("span", { class: "muted" }, fmtDate(it.modified)), h("span", { class: "num" }, it.folder ? fmtSize(it.bytes) : fmtSize(it.size)),
    h("span", {}, badge(it), it.status === "pinned" && it.pinned_by !== undefined && it.pinned_by !== it.path ? h("span", { class: "muted small" }, " (/" + it.pinned_by + ")") : null),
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
    items.push([t("restore"), "settings_backup_restore", async () => { if (await confirmDialog(t("confirm_restore"))) { await api("/catalog/" + it.catalog_id + "/restore", { method: "POST" }); toast(t("queued")); } }]);
  if (it.folder)
    items.push([t("restore_folder"), "unarchive", async () => {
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
  if (own("never")) items.push([t("unpin"), "push_pin", async () => { await api("/rules/" + own("never").id, { method: "DELETE" }); await refresh(); }]);
  else if (it.status === "pinned") items.push([t("pinned_by") + " /" + (it.pinned_by || ""), "push_pin", null]);
  else if (it.status !== "archived") items.push([t("pin"), "push_pin", async () => { await api("/rules", { method: "POST", body: { library_id: libId, path: it.path, kind: "never" } }); await refresh(); }]);
  if (it.folder) items.push([t("retention_custom"), "timer", async () => {
    const v = await promptDialog(t("retention_custom"), t("retention_prompt"), (own("retention") || {}).value || "");
    if (v) { await api("/rules", { method: "POST", body: { library_id: libId, path: it.path, kind: "retention", value: v } }); await refresh(); } }]);
  if (own("retention")) items.push([t("delete") + " : " + t("retention"), "timer_off", async () => { await api("/rules/" + own("retention").id, { method: "DELETE" }); await refresh(); }]);
  if (!it.folder && it.status !== "archived" && it.status !== "pinned")
    items.push([t("archive_now"), "archive", async () => { if (await confirmDialog(t("confirm_archive") + " " + it.name, h("p", { class: "muted" }, SESSION.mode === "dry-run" ? t("dryrun_note") : ""))) {
      const r = await api("/items/archive", { method: "POST", body: { library_id: libId, item_ids: [it.id] } }); toast(r.dry_run ? t("dryrun_note") : t("queued")); } }]);
  if (it.web_url && !it.folder) items.push([t("open_sp"), "open_in_new", () => window.open(it.web_url, "_blank", "noopener")]);
  MENU = h("div", { class: "menu", role: "menu" }, items.map(([label, icon, fn]) => h("button", { role: "menuitem", disabled: !fn, onclick: (e) => { e.stopPropagation(); closeMenu(); if (fn) safe(fn)(); } }, ic(icon, "sm"), label)));
  MENU.style.left = Math.max(8, Math.min(x, window.innerWidth - 270)) + "px";
  MENU.style.top = Math.max(8, Math.min(y, window.innerHeight - 40 * items.length - 20)) + "px";
  document.body.append(MENU);
  const first = MENU.querySelector("button:not(:disabled)"); if (first) first.focus();
}

// --------------------------------------------------------------- catalog
async function viewCatalog() {
  const q = h("input", { id: "q", type: "search", placeholder: t("search"), value: sessionStorage.getItem("sc_q") || "", "aria-label": t("search") });
  let state = sessionStorage.getItem("sc_cat_state") || "";
  const tabs = [["", t("all")], ["archived", t("s_archived")], ["nas_modified", t("only_nas_modified")], ["stored", t("s_stored")], ["failed", t("failed")], ["skipped", t("skipped")]];
  const out = h("div", {});
  const tabsHost = h("div", {});
  let offset = 0;
  const rowActions = (r) => {
    if (r.state === "archived" && r.nas_state === "modified")
      return h("button", { class: "primary", onclick: safe(async () => { if (await confirmDialog(t("confirm_push_nas") + " " + r.name)) { await api("/catalog/" + r.id + "/push-nas", { method: "POST" }); toast(t("queued")); } }) }, ic("upload", "sm"), t("push_nas"));
    if (r.state === "archived" && r.nas_state === "missing") return null;
    if (r.state === "archived")
      return h("button", { onclick: safe(async () => { if (await confirmDialog(t("confirm_restore") + " " + r.name)) { await api("/catalog/" + r.id + "/restore", { method: "POST" }); toast(t("queued")); } }) }, ic("settings_backup_restore", "sm"), t("restore"));
    if (r.state === "failed") return h("button", { onclick: safe(async () => { await api("/catalog/" + r.id + "/retry", { method: "POST" }); load(); }) }, ic("refresh", "sm"), t("retry"));
    return null;
  };
  const stateBadge = (s, nas) => nas === "modified" ? h("span", { class: "badge b-archivable" }, t("nas_modified"))
    : nas === "missing" ? h("span", { class: "badge b-bad" }, t("nas_missing"))
    : h("span", { class: "badge " + (s === "failed" ? "b-bad" : s === "archived" ? "b-archived" : "b-active") }, s === "archived" ? t("s_archived") : s === "stored" ? t("s_stored") : s);
  const pathCell = (p) => { const i = p.lastIndexOf("/"); return h("div", { class: "pathcell" }, i >= 0 ? h("span", { class: "dir" }, p.slice(0, i + 1)) : null, h("strong", {}, p.slice(i + 1))); };
  const catalogRow = (r) => h("tr", {}, h("td", {}, pathCell(r.orig_path), h("div", { class: "muted small" }, r.library + (r.error ? " — " + r.error : ""))),
    h("td", { class: "num" }, fmtSize(r.size)), h("td", {}, fmtDate(r.modified)), h("td", {}, stateBadge(r.state, r.nas_state)), h("td", {}, fmtDate(r.archived_at)), h("td", { class: "num" }, rowActions(r)));
  const drawTabs = () => tabsHost.replaceChildren(tabBar(tabs, state, (id) => { state = id; sessionStorage.setItem("sc_cat_state", id); offset = 0; drawTabs(); load(); }));
  const load = safe(async () => {
    sessionStorage.setItem("sc_q", q.value);
    const d = await api("/catalog?q=" + encodeURIComponent(q.value) + "&state=" + state + "&offset=" + offset + "&limit=100");
    const prev = h("button", { disabled: offset === 0, "aria-label": "‹", onclick: () => { offset = Math.max(0, offset - 100); load(); } }, ic("chevron_left", "sm"));
    const next = h("button", { disabled: offset + 100 >= d.total, "aria-label": "›", onclick: () => { offset += 100; load(); } }, ic("chevron_right", "sm"));
    out.replaceChildren(d.items.length ? tableOf([t("path"), t("size"), t("modified"), t("state"), t("archived"), ""], d.items.map(catalogRow), [1]) : h("p", { class: "muted" }, t("none")),
      h("div", { class: "row spread", style: null }, h("span", { class: "muted small" }, fmtNum(d.total) + " " + t("files")), h("span", { class: "row" }, prev, next)));
  });
  q.addEventListener("input", () => { offset = 0; clearTimeout(q._t); q._t = setTimeout(load, 250); });
  shell("catalog", [pageHead(t("catalog")), h("div", { class: "toolbar" }, tabsHost, h("span", { class: "grow" }), q), out]);
  drawTabs(); load();
}

// --------------------------------------------------------------- journal
async function viewJournal() {
  let tab = sessionStorage.getItem("sc_journal_tab") || "journal";
  const body = h("div", {});
  const draw = () => {
    sessionStorage.setItem("sc_journal_tab", tab);
    tabsHost.replaceChildren(tabBar([["journal", t("j_journal")], ["runs", t("j_runs")], ["files", t("j_files")]], tab, (id) => { tab = id; draw(); }));
    ({ journal: drawJournal, runs: drawRuns, files: drawFiles })[tab](body);
  };
  const tabsHost = h("div", {});
  shell("journal", [pageHead(t("journal"), t("journal_where")), h("div", { class: "toolbar" }, tabsHost), body]);
  draw();
}
function drawJournal(host) {
  const q = h("input", { type: "search", placeholder: t("search"), "aria-label": t("search") });
  const act = h("select", { "aria-label": t("action") }, [["", t("all_actions")], ["event", t("events")], ["detected", actionLabel("detected")], ["copied", actionLabel("copied")], ["verified", actionLabel("verified")], ["deleted", actionLabel("deleted")], ["stub_created", actionLabel("stub_created")], ["restored", actionLabel("restored")], ["skipped", t("skipped")], ["error", actionLabel("error")]].map(([v, l]) => h("option", { value: v }, l)));
  const out = h("div", {});
  const kind = (a) => (a === "error" || a === "event:login_failed" || a === "nas_missing" ? "b-bad" : a.startsWith("skipped") || a === "nas_modified" ? "b-archivable" : a.startsWith("event:") ? "b-archived" : "b-ok");
  const load = safe(async () => {
    const rows = await api("/journal?limit=300&action=" + act.value + "&q=" + encodeURIComponent(q.value));
    out.replaceChildren(rows.length ? tableOf([t("when"), t("run"), t("action"), t("path"), t("size")], rows.map((r) => h("tr", { class: r.action.startsWith("event:") ? "is-event" : "" },
      h("td", {}, fmtDateTime(r.ts)), h("td", {}, r.run != null ? "#" + r.run : ""), h("td", {}, h("span", { class: "badge " + kind(r.action) }, actionLabel(r.action))),
      h("td", {}, h("div", { class: "pathcell" }, r.path || ""), r.detail ? h("div", { class: "muted small" }, r.action === "event:run_finished" ? runDetail(r.detail) : r.detail) : null), h("td", { class: "num" }, r.size != null ? fmtSize(r.size) : ""))), [4]) : h("p", { class: "muted" }, t("none")));
  });
  q.addEventListener("input", () => { clearTimeout(q._t); q._t = setTimeout(load, 250); }); act.addEventListener("change", load);
  host.replaceChildren(h("div", { class: "toolbar" }, q, act, h("span", { class: "grow" }),
    h("button", { onclick: safe(async () => { const v = await api("/journal/verify"); toast(v.message + " (" + fmtNum(v.lines) + ")", !v.ok); }) }, ic("verified_user", "sm"), t("verify"))), out);
  load();
}
async function drawRuns(host) {
  host.replaceChildren(h("p", { class: "muted" }, t("loading")));
  const runs = await safe(() => api("/runs"))();
  host.replaceChildren(runs && runs.length ? runsTable(runs) : h("p", { class: "muted" }, t("none")));
}
async function drawFiles(host) {
  host.replaceChildren(h("p", { class: "muted" }, t("loading")));
  const [lg, ov] = await Promise.all([safe(() => api("/logs"))(), safe(() => api("/overview"))()]);
  if (!lg) return;
  const where = ov && ov.unc_prefix ? ov.unc_prefix.replace(/[\\/]+$/, "") + "\\logs" : lg.dir;
  const viewFile = safe(async (f) => {
    const txt = await api("/logs/file?view=true&name=" + encodeURIComponent(f.name));
    await openDialog(f.name, [h("pre", { class: "logview" }, txt || "—")], { wide: true, buttons: [{ label: t("close"), value: "x", icon: "close" }] });
  });
  host.replaceChildren(
    callout("", "folder_open", h("div", {}, h("strong", {}, t("logs_where") + " : "), h("code", {}, where)), h("div", { class: "muted small" }, t("logs_help"))),
    tableOf([t("file"), t("size"), t("modified_on"), ""], lg.files.map((f) => h("tr", {},
      h("td", {}, ic(f.name.endsWith(".jsonl") ? "data_object" : "description", "sm"), " ", h("span", { class: "mono" }, f.name)), h("td", { class: "num" }, fmtSize(f.size)), h("td", {}, fmtDateTime(f.modified * 1000)),
      h("td", { class: "num" }, f.name.endsWith(".jsonl") ? null : h("button", { onclick: () => viewFile(f) }, ic("visibility", "sm"), t("view")), " ",
        h("a", { class: "btn", href: "/api/logs/file?name=" + encodeURIComponent(f.name), download: f.name.split("/").pop() }, ic("download", "sm"), t("download"))))), [1]));
}

// ----------------------------------------------------------------- rules
async function viewRules() {
  const rules = await api("/rules");
  shell("rules", [pageHead(t("rules"), t("rules_help"),
    h("button", { onclick: safe(async () => { const y = await api("/rules/export"); const a = h("a", { href: URL.createObjectURL(new Blob([y], { type: "text/yaml" })), download: "sharecellar-rules.yaml" }); document.body.append(a); a.click(); a.remove(); }) }, ic("download", "sm"), t("export_yaml"))),
    rules.length ? tableOf([t("library"), t("path"), t("rule_kind"), t("note"), ""], rules.map((r) => h("tr", {}, h("td", {}, r.library), h("td", {}, h("span", { class: "pill-code" }, "/" + r.path)),
      h("td", {}, r.kind === "never" ? h("span", { class: "badge b-pinned" }, t("never")) : h("span", { class: "badge b-archivable" }, t("retention") + " " + r.value)), h("td", { class: "muted" }, (r.note || "") + (r.created_by ? " (" + r.created_by + ")" : "")),
      h("td", { class: "num" }, h("button", { class: "danger", onclick: safe(async () => { await api("/rules/" + r.id, { method: "DELETE" }); render(); }) }, ic("delete", "sm"), t("delete")))))) : h("p", { class: "muted" }, t("none"))]);
}

// ------------------------------------------------------------------ plan
async function viewPlan() {
  const p = await api("/plan");
  const rows = p.items.length ? tableOf([t("library"), t("path"), t("size"), t("modified"), t("retention")], p.items.map((i) => h("tr", {}, h("td", {}, i.library), h("td", {}, h("div", { class: "pathcell" }, i.path)), h("td", { class: "num" }, fmtSize(i.size)), h("td", {}, fmtDate(i.modified)), h("td", { class: "muted" }, i.rule))), [2]) : h("p", { class: "muted" }, t("none"));
  const confirmBtn = h("button", { class: "primary", disabled: !p.deletions_allowed || p.confirmed || p.count === 0, onclick: safe(async () => {
    const pw = await promptDialog(t("plan_confirm"), t("plan_confirm_help"), "", "password");
    if (pw) { await api("/confirm-deletions", { method: "POST", body: { plan_id: p.plan_id, password: pw } }); toast(t("confirmed")); render(); } }) }, ic("lock_open", "sm"), t("plan_confirm"));
  shell("plan", [pageHead(t("plan_title"), null, confirmBtn, p.confirmed ? h("button", { onclick: safe(async () => { await api("/revoke-deletions", { method: "POST" }); render(); }) }, ic("lock", "sm"), t("revoke")) : null),
    h("div", { class: "grid" },
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, t("plan_count")), h("div", { class: "val" }, fmtNum(p.count)), h("div", { class: "sub" }, p.human)),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, "ID"), h("div", { class: "val mono" }, p.plan_id.slice(0, 10)), h("div", { class: "sub" }, p.confirmed ? t("confirmed") : t("not_confirmed")))),
    !p.deletions_allowed ? h("div", { class: "stack" }, callout("warn", "lock", t("deletions_blocked"))) : null,
    Object.keys(p.skipped).length ? [h("h3", {}, t("plan_skipped")), h("div", { class: "row" }, Object.entries(p.skipped).map(([k, v]) => h("span", { class: "card kpi", style: null }, h("span", { class: "muted" }, k + " "), h("strong", {}, v))))] : null,
    h("h3", {}, t("plan_title")), rows]);
}

// -------------------------------------------------------------- settings
const SCHEDULES = [["0 2 * * *", "sch_daily2"], ["0 23 * * *", "sch_daily23"], ["0 3 * * 6", "sch_sat"], ["0 3 * * 1", "sch_mon"]];
async function viewSettings() {
  const S = await api("/settings");
  let tab = sessionStorage.getItem("sc_settings_tab") || "sources";
  const body = h("div", {});
  const tabsHost = h("div", {});
  const draw = () => {
    sessionStorage.setItem("sc_settings_tab", tab);
    tabsHost.replaceChildren(tabBar([["sources", t("s_sources"), String(S.sites.length)], ["general", t("s_general")], ["security", t("s_security")]], tab, (id) => { tab = id; draw(); }));
    ({ sources: () => settingsSources(S, body), general: () => settingsGeneral(S, body), security: () => settingsSecurity(S, body) })[tab]();
  };
  shell("settings", [pageHead(t("settings"), S.source === "web" ? t("settings_file") : t("settings_cfg"),
    tab === "sources" && S.editable ? h("button", { class: "primary", id: "add-site", onclick: safe(() => siteDialog(S, null)) }, ic("add", "sm"), t("add_site")) : null),
    S.editable ? null : callout("warn", "lock", t("not_editable")), h("div", { class: "toolbar" }, tabsHost), body]);
  draw();
}
function settingsSources(S, host) {
  host.replaceChildren(S.sites.length ? h("div", { class: "stack" }, S.sites.map((s) => h("div", { class: "card site" },
    h("div", { class: "site-head" }, ic("language", "lg"),
      h("div", { class: "grow" }, h("h3", {}, s.name), h("div", { class: "url" }, s.url)),
      h("label", { class: "switch", title: s.enabled ? t("site_active") : t("site_paused") }, h("input", { type: "checkbox", checked: s.enabled, disabled: !S.editable, "aria-label": t("site_active") + " " + s.name,
        onchange: safe(async (e) => { await api("/settings/sites", { method: "PUT", body: siteBody(s, { enabled: e.target.checked }) }); render(); }) }), h("span", {})),
      h("span", { class: "muted small" }, s.enabled ? t("site_active") : t("site_paused")),
      h("button", { disabled: !S.editable, onclick: safe(() => siteDialog(S, s)) }, ic("edit", "sm"), t("edit")),
      h("button", { class: "icon danger", disabled: !S.editable, title: t("remove"), "aria-label": t("remove") + " " + s.name, onclick: safe(async () => {
        if (await confirmDialog(t("confirm_remove_site"), h("p", { class: "muted" }, s.name), t("remove"))) { await api("/settings/sites?url=" + encodeURIComponent(s.url), { method: "DELETE" }); toast(t("saved")); render(); } }) }, ic("delete"))),
    s.libraries.map((l) => h("div", { class: "lib" },
      h("div", {}, h("div", { class: "name" }, ic("folder_open", "sm"), l.name), h("div", { class: "muted small" }, l.files != null ? fmtNum(l.files) + " " + t("files") : t("never_synced"))),
      h("div", { class: "route" }, ic("arrow_forward", "sm"), unc(S, l.path)),
      h("div", { class: "small" }, h("div", { class: "muted" }, t("retention")), h("strong", {}, l.effective_retention)),
      h("div", { class: "small" }, h("div", { class: "muted" }, t("archived")), h("strong", {}, fmtNum(l.archived || 0))))))))
    : callout("", "info", t("explorer_empty")));
}
const siteBody = (s, over = {}) => ({ url: s.url, label: s.label || null, enabled: s.enabled, folder: s.folder, retention: s.retention,
  libraries: s.libraries.map((l) => ({ name: l.name, retention: l.retention, exclude: l.exclude || [], folder: l.folder })), ...over });

async function siteDialog(S, existing) {
  const body = h("div", {});
  const state = { url: existing ? existing.url : "https://" + (S.tenant_host || "contoso.sharepoint.com") + "/sites/", libs: existing ? existing.libraries.map((l) => l.name) : [], found: null };
  let doneFn = null;
  const urlIn = h("input", { id: "su", value: state.url, autocomplete: "off", disabled: !!existing, placeholder: "https://…sharepoint.com/sites/…" });
  const errBox = h("div", { class: "preview bad", hidden: true, role: "alert" });
  const stepper = (n) => h("div", { class: "steps", "aria-hidden": "true" }, h("span", { class: "on" }), h("span", { class: n > 1 ? "on" : "" }));

  const drawFind = () => {
    body.replaceChildren(stepper(1), h("div", { class: "field" }, h("label", { for: "su" }, t("site_url")), urlIn, h("div", { class: "hint" }, t("site_url_hint"))), errBox);
    setButtons([{ label: t("cancel"), value: "", icon: "close" }, { label: t("find_site"), id: "find", primary: true, icon: "search", onclick: async () => {
      errBox.hidden = true;
      try { state.found = await api("/settings/discover", { method: "POST", body: { url: urlIn.value } }); } catch (e) { errBox.textContent = e.message; errBox.hidden = false; return false; }
      drawSet(); return false; } }]);
  };
  const drawSet = () => {
    const f = state.found, cur = existing;
    const libNames = f ? f.libraries.map((l) => l.name) : cur.libraries.map((l) => l.name);
    if (!libNames.length) { errBox.textContent = t("no_libs"); errBox.hidden = false; drawFind(); return; }
    const have = Object.fromEntries((cur ? cur.libraries : []).map((l) => [l.name, l]));
    const label = h("input", { id: "sl", value: (cur && cur.label) || (f && f.name) || "", autocomplete: "off" });
    const folderMode = h("select", { id: "sfm" }, [["auto", t("nas_auto")], ["root", t("nas_root")], ["sub", t("nas_sub")]].map(([v, l]) => h("option", { value: v }, l)));
    const folderName = h("input", { id: "sfn", autocomplete: "off", placeholder: "…", value: cur && cur.folder ? cur.folder : "" });
    if (cur) folderMode.value = cur.folder === null || cur.folder === undefined ? "auto" : cur.folder === "" ? "root" : "sub";
    const subField = h("div", { class: "field" }, h("label", { for: "sfn" }, t("nas_sub_name")), folderName);
    const siteRet = h("input", { id: "sr", value: (cur && cur.retention) || "", placeholder: t("retention_inherit"), autocomplete: "off" });
    const libRows = libNames.map((n) => {
      const h0 = have[n];
      const on = h("input", { type: "checkbox", checked: cur ? !!h0 : libNames.length === 1, "aria-label": n });
      const ret = h("input", { value: (h0 && h0.retention) || "", placeholder: t("retention_inherit"), autocomplete: "off", "aria-label": t("retention") + " " + n });
      const fol = h("input", { value: (h0 && h0.folder) || "", autocomplete: "off", "aria-label": t("lib_folder") + " " + n });
      const exc = h("textarea", { rows: "2", "aria-label": t("exclusions") + " " + n }, (h0 && h0.exclude ? h0.exclude : []).join("\n"));
      const opts = h("div", { class: "opts" }, h("div", { class: "field" }, h("label", {}, t("retention")), ret), h("div", { class: "field" }, h("label", {}, t("lib_folder")), fol), h("div", { class: "field", style: null }, h("label", {}, t("exclusions")), exc));
      opts.hidden = !on.checked;
      on.addEventListener("change", () => { opts.hidden = !on.checked; refreshPreview(); });
      return { n, on, ret, fol, exc, node: h("div", { class: "libpick" }, h("div", { class: "row" }, h("label", { class: "check" }, on, ic("folder_open", "sm"), h("strong", {}, n))), opts) };
    });
    const previewBox = h("div", { class: "preview" });
    const collect = () => ({
      url: state.found ? state.found.url : existing.url, label: label.value.trim() || null, enabled: existing ? existing.enabled : true,
      folder: folderMode.value === "auto" ? null : folderMode.value === "root" ? "" : folderName.value.trim(), retention: siteRet.value.trim() || null,
      libraries: libRows.filter((r) => r.on.checked).map((r) => ({ name: r.n, retention: r.ret.value.trim() || null, folder: r.fol.value.trim() || null, exclude: r.exc.value.split("\n").map((x) => x.trim()).filter(Boolean) })),
    });
    let timer = null;
    const refreshPreview = () => {
      subField.hidden = folderMode.value !== "sub";
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const b = collect();
        if (!b.libraries.length) { previewBox.className = "preview"; previewBox.textContent = t("pick_libs"); return; }
        try {
          const r = await api("/settings/preview", { method: "POST", body: b });
          previewBox.className = "preview" + (r.ok ? "" : " bad");
          previewBox.replaceChildren(...(r.ok ? [h("strong", {}, t("will_land")), ...r.paths.map((p) => h("div", { class: "route" }, ic("arrow_forward", "sm"), (r.paths.length > 1 ? p.library + "  →  " : "") + unc(S, p.path)))] : [r.error]));
        } catch (e) { previewBox.className = "preview bad"; previewBox.textContent = e.message; }
      }, 200);
    };
    for (const el of [label, folderMode, folderName, siteRet]) el.addEventListener("input", refreshPreview);
    body.replaceChildren(stepper(2),
      h("div", { class: "field" }, h("label", { for: "sl" }, t("site_label")), label, h("div", { class: "hint" }, (f ? f.url : existing.url))),
      h("h3", {}, t("pick_libs")), ...libRows.map((r) => r.node),
      h("h3", {}, t("nas_folder")), h("div", { class: "field" }, folderMode), subField,
      h("div", { class: "field" }, h("label", { for: "sr" }, t("site_retention")), siteRet, h("div", { class: "hint" }, t("retention_hint"))), previewBox);
    refreshPreview();
    setButtons([{ label: t("cancel"), value: "", icon: "close" }, { label: t("save"), id: "save-site", primary: true, icon: "check", onclick: async () => {
      const b = collect();
      if (!b.libraries.length) { toast(t("pick_libs"), true); return false; }
      try { await api("/settings/sites", { method: existing ? "PUT" : "POST", body: b }); toast(t("saved")); } catch (e) { toast(e.message, true); return false; }
      return true; } }]);
  };
  let actionsHost = null;
  const setButtons = (bs) => { actionsHost.replaceChildren(...bs.map((b) => h("button", { type: "button", class: b.primary ? "primary" : "", id: b.id || null, onclick: async () => {
    if (b.onclick) { const keep = await b.onclick(); if (keep === false) return; } dlgRef.close(b.value || "ok"); } }, b.icon ? ic(b.icon, "sm") : null, b.label))); };
  const dlgRef = h("dialog", { class: "wide", "aria-labelledby": "dlg-title" });
  actionsHost = h("div", { class: "actions" });
  const form = h("form", { method: "dialog" }, h("h2", { id: "dlg-title" }, existing ? t("edit") + " — " + existing.name : t("add_site")), body, actionsHost);
  form.addEventListener("submit", (e) => { e.preventDefault(); const p = actionsHost.querySelector(".primary"); if (p) p.click(); });
  dlgRef.append(form);
  document.body.append(dlgRef);
  dlgRef.addEventListener("close", () => { const saved = dlgRef.returnValue === "ok"; dlgRef.remove(); if (saved) render(); });
  if (existing) { try { state.found = await api("/settings/discover", { method: "POST", body: { url: existing.url } }); } catch (_) { state.found = null; } state.found = state.found ? { ...state.found, libraries: state.found.libraries.concat(existing.libraries.filter((l) => !state.found.libraries.some((x) => x.name === l.name)).map((l) => ({ name: l.name }))) } : null; }
  dlgRef.showModal();
  if (existing) drawSet(); else drawFind();
  void doneFn;
}
function settingsGeneral(S, host) {
  const ret = h("input", { id: "gr", value: S.defaults.retention, autocomplete: "off", disabled: !S.editable });
  const sched = h("select", { id: "gs", disabled: !S.editable }, [...SCHEDULES.map(([v, k]) => h("option", { value: v }, t(k) + " (" + v + ")")), h("option", { value: "custom" }, t("custom"))]);
  const cron = h("input", { id: "gc", value: S.defaults.schedule, autocomplete: "off", class: "mono", disabled: !S.editable });
  sched.value = SCHEDULES.some(([v]) => v === S.defaults.schedule) ? S.defaults.schedule : "custom";
  const cronField = h("div", { class: "field" }, h("label", { for: "gc" }, t("cron_hint")), cron);
  const syncCron = () => { cronField.hidden = sched.value !== "custom"; if (sched.value !== "custom") cron.value = sched.value; };
  sched.addEventListener("change", syncCron); syncCron();
  const nasMode = h("select", { id: "gn", disabled: !S.editable }, [["manual", t("nas_manual")], ["auto", t("nas_auto_mode")]].map(([v, l]) => h("option", { value: v }, l)));
  nasMode.value = S.nas_edits.mode;
  const settle = h("input", { id: "gse", type: "number", min: "1", value: S.nas_edits.settle_minutes, disabled: !S.editable });
  const scan = h("input", { id: "gsc", type: "number", min: "1", value: S.nas_edits.scan_minutes, disabled: !S.editable });
  const uncIn = h("input", { id: "gu", value: S.unc_prefix, autocomplete: "off", class: "mono", placeholder: "\\\\NAS\\archives", disabled: !S.editable });
  const save = safe(async () => {
    await api("/settings/general", { method: "PUT", body: { retention: ret.value.trim(), schedule: sched.value === "custom" ? cron.value.trim() : sched.value, nas_mode: nasMode.value, settle_minutes: Number(settle.value), scan_minutes: Number(scan.value), unc_prefix: uncIn.value.trim() } });
    toast(t("saved")); render();
  });
  host.replaceChildren(h("div", { class: "grid wide" },
    h("div", { class: "card card-accent" }, h("h3", {}, ic("timer", "sm"), " " + t("default_retention") + " / " + t("schedule")),
      h("div", { class: "field" }, h("label", { for: "gr" }, t("default_retention")), ret, h("div", { class: "hint" }, t("retention_hint"))),
      h("div", { class: "field" }, h("label", { for: "gs" }, t("schedule")), sched), cronField),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("edit_document", "sm"), " " + t("nas_edits_title")), h("p", { class: "muted small" }, t("nas_edits_help")),
      h("div", { class: "field" }, nasMode), h("div", { class: "field-row" }, h("div", { class: "field" }, h("label", { for: "gse" }, t("settle")), settle), h("div", { class: "field" }, h("label", { for: "gsc" }, t("scan")), scan))),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("link", "sm"), " " + t("shortcuts_title")), h("div", { class: "field" }, h("label", { for: "gu" }, t("unc_prefix")), uncIn, h("div", { class: "hint" }, t("unc_hint"))))),
    S.editable ? h("p", {}, h("button", { class: "primary", id: "save-general", onclick: save }, ic("check", "sm"), t("save"))) : null);
}
function settingsSecurity(S, host) {
  const modeLbl = h("span", { class: "mode " + S.mode }, S.mode.toUpperCase());
  host.replaceChildren(callout("", "lock", t("readonly_cfg")),
    h("div", { class: "card card-accent" }, h("dl", { class: "facts" },
      h("dt", {}, t("cfg_mode")), h("dd", {}, modeLbl),
      h("dt", {}, t("cfg_deletions")), h("dd", {}, S.safety.allow_deletions ? t("yes") : t("no")),
      h("dt", {}, t("cfg_method")), h("dd", {}, S.safety.deletion_method),
      h("dt", {}, t("cfg_root")), h("dd", {}, h("code", {}, S.archive_root)),
      h("dt", {}, t("cfg_sidecars")), h("dd", {}, S.sidecars === "hidden" ? t("sidecar_hidden") : t("sidecar_beside")),
      h("dt", {}, t("cfg_logs")), h("dd", {}, h("code", {}, S.logs_dir)))));
}

// ------------------------------------------------------------------ boot
const VIEWS = { overview: viewOverview, explorer: viewExplorer, catalog: viewCatalog, journal: viewJournal, rules: viewRules, plan: viewPlan, settings: viewSettings };
async function render() {
  if (!SESSION || !SESSION.authenticated) return loginView(SESSION && SESSION.setup_required);
  closeMenu();
  const r = ROUTES.includes(route()) ? route() : "overview";
  try { await VIEWS[r](); } catch (e) { if (e.message !== "auth") { shell(r, [callout("bad", "error", t("error") + " : " + e.message)]); } }
  document.getElementById("main")?.focus({ preventScroll: true });
}
async function boot() {
  try { SESSION = await api("/session", { quiet: true }); } catch (e) { SESSION = { authenticated: false }; }
  if (SESSION.language && !localStorage.getItem("sc_lang")) LANG = SESSION.language;
  render();
}
window.addEventListener("hashchange", render);
boot();
