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
    mode: "Mode", mode_dry: "rien n'est copié ni supprimé.", mode_copy: "les fichiers sont copiés et vérifiés sur le NAS, SharePoint n'est pas modifié.",
    mode_live: "les fichiers vérifiés sont supprimés de SharePoint.",
    archived_files: "Fichiers archivés", freed: "Espace libéré", saving: "Économie estimée / mois", next_run: "Prochain passage",
    run_now: "Lancer maintenant", sync: "Actualiser l'inventaire", kill_on: "Arrêt d'urgence", kill_off: "Lever l'arrêt d'urgence",
    killed: "ARRÊT D'URGENCE ACTIF : plus aucune action ne sera lancée.", running: "Un traitement est en cours…",
    /* alertes */
    al_send_failed: "L'envoi des alertes échoue", al_settings: "Régler les alertes",
    al_what: "Ce qui est envoyé", al_what_help: "Dès qu'un canal est activé, un message part à chaque échec (passage, inventaire, passage interrompu) et avant l'expiration du certificat.",
    al_name: "Nom de cette installation", al_name_hint: "Repris dans l'objet des messages, pour reconnaître le client.",
    al_daily: "Rapport quotidien", al_daily_hint: "Un résumé des dernières 24 heures. S'il n'arrive plus, le NAS ou le conteneur est arrêté.",
    al_time: "Heure d'envoi", al_email: "E-mail (SMTP)", al_email_on: "Envoyer par e-mail", al_host: "Serveur SMTP", al_port: "Port",
    al_security: "Chiffrement", al_none: "Aucun (relais local sans mot de passe)", al_user: "Compte", al_user_hint: "Vide si le serveur n'en demande pas.",
    al_password: "Mot de passe", al_kept: "Enregistré (laisser vide pour le conserver)", al_sender: "Adresse d'expéditeur",
    al_to: "Destinataires", al_to_hint: "Une adresse par ligne, ou séparées par des virgules.",
    al_ntfy: "Notification ntfy", al_ntfy_on: "Envoyer avec ntfy", al_url: "Serveur", al_topic: "Sujet (topic)",
    al_topic_hint: "Sur un serveur public, qui connaît le sujet lit les messages : choisissez-le long et imprévisible.",
    al_token: "Jeton d'accès", al_token_hint: "Seulement si le serveur en demande un.", al_token_drop: "Supprimer le jeton enregistré",
    al_test: "Enregistrer et envoyer un test", al_test_sent: "Message de test envoyé", al_last_error: "Dernier envoi en échec",
    al_secrets: "Le mot de passe et le jeton sont enregistrés sur le NAS et ne sont jamais réaffichés.",
    fail_failed: "en échec", fail_stopped: "arrêté avant la fin", fail_not_started: "Un passage n'a pas pu démarrer", fail_inventory: "La lecture de l'inventaire a échoué",
    fail_last: "Dernier échec", fail_resolved: "un passage a réussi depuis.", fail_see: "Voir les passages",
    cert_expired: "Le certificat d'accès à Microsoft 365 a expiré", cert_expired_help: "Plus rien n'est archivé ni restauré tant qu'il n'est pas renouvelé.",
    cert_expires: "Le certificat d'accès à Microsoft 365 expire", cert_help: "Sans renouvellement, l'archivage s'arrêtera à cette date (docs/entra-setup.md, « Renouveler le certificat »).",
    cert_unreadable: "Certificat d'accès à Microsoft 365 illisible :",
    sources: "Sites SharePoint", files: "fichiers", last_sync: "Inventaire", never_synced: "pas encore synchronisé",
    recent_runs: "Derniers passages", jobs: "Actions demandées", status: "Statut", size: "Taille", modified: "Modifié",
    name: "Nom", actions: "Actions", search: "Rechercher", state: "État", all: "Tous", path: "Chemin", library: "Bibliothèque",
    s_active: "actif", s_archivable: "archivable", s_off: "non archivé", s_on: "activé", s_partial: "en partie", s_archived: "archivé", s_stub: "raccourci", s_stored: "en copie seule (SharePoint intact)",
    choose_on: "Archiver", choose_off: "Ne pas archiver", choose_all: "Tout archiver", choose_none: "Ne rien archiver", retention_custom: "Rétention personnalisée…",
    archive_now: "Archiver maintenant", restore: "Restaurer", open_sp: "Ouvrir dans SharePoint",
    nas_modified: "Modifié sur le NAS", nas_missing: "Introuvable sur le NAS", push_nas: "Remonter la version du NAS",
    confirm_push_nas: "Ce fichier a été modifié sur le NAS. Remonter CETTE version dans SharePoint (elle sera datée de sa dernière modification réelle) ?",
    restore_folder: "Remonter le dossier…", restore_folder_title: "Remonter ce dossier dans SharePoint", restore_folder_none: "Aucun fichier archivé dans ce dossier.",
    restore_folder_count: "fichier(s) archivé(s)", restore_folder_edited: "dont modifié(s) sur le NAS (leur version du NAS sera remontée)",
    nas_work: "Travail sur le NAS", nas_work_modified: "modifié(s) sur le NAS", nas_work_missing: "introuvable(s)",
    nas_mode_manual: "Remontée manuelle", nas_mode_auto: "Remontée automatique après", nas_minutes: "min",
    retention_prompt: "Archiver ce qui n'a pas été modifié depuis",
    confirm_archive: "Archiver ce fichier maintenant ?", confirm_restore: "Restaurer ce fichier dans SharePoint ?",
    queued: "Action mise en file d'attente.", dryrun_note: "Mode simulation : l'action sera enregistrée mais rien ne sera modifié.",
    cancel: "Annuler", ok: "Valider", close: "Fermer", delete: "Supprimer", save: "Enregistrer", saved: "Enregistré",
    export_yaml: "Exporter en YAML", rule_kind: "Type", never: "Ne pas archiver", always: "Archiver", retention: "Rétention", note: "Note",
    rules_help: "Les choix faits dans l'Explorateur (archiver ou non) et les durées de rétention fixées dossier par dossier.",
    verify: "Vérifier l'intégrité", plan_title: "Plan d'archivage", plan_count: "fichiers à archiver", plan_skipped: "Exclus", plan_confirm: "Autoriser les suppressions",
    plan_confirm_help: "Les suppressions dans SharePoint restent bloquées tant que vous ne les autorisez pas ici, après avoir relu ce plan. L'autorisation ne vaut que pour les bibliothèques de ce plan : un site ajouté ensuite, une rétention raccourcie ou quelque chose de coché en plus demande une nouvelle relecture. Saisissez votre mot de passe pour confirmer.",
    confirmed: "Suppressions autorisées", not_confirmed: "Suppressions non autorisées", revoke: "Révoquer l'autorisation",
    deletions_blocked: "Le mode actuel ne supprime rien dans SharePoint. Le mode Réel se choisit dans Paramètres → Mode et sécurité.",
    failed: "en échec", retry: "Réessayer", none: "Aucun résultat", loading: "Chargement…", error: "Erreur", action: "Action", result: "Résultat",
    when: "Date", run: "Passage", candidates: "Candidats", archived: "Archivés", errors: "Erreurs", skipped: "Ignorés",
    change_pw: "Mot de passe", current_pw: "Mot de passe actuel", new_pw: "Nouveau mot de passe",
    events: "Événements", all_actions: "Tout", folder_empty: "Dossier vide", old_files: "anciens", sync_started: "Traitement lancé.",
    explorer_empty: "Aucun site pour l'instant. Ajoutez-en un dans Paramètres : son inventaire se lance tout seul.",
    only_nas_modified: "Modifiés sur le NAS",
    signout: "Se déconnecter", collapse_menu: "Replier le menu", expand_menu: "Déplier le menu", open_menu: "Ouvrir le menu",
    sub_overview: "Vue d'ensemble de l'archivage SharePoint.", sub_catalog: "Tous les fichiers suivis par ShareCellar : retrouver, restaurer.",
    sub_plan: "Ce qui serait archivé au prochain passage.",
    view_tree: "Arborescence", view_old: "Archivables", older_than: "Anciens depuis plus de", age_rule: "Réglage en place",
    age_note: "Affichage seulement : la rétention réglée ne change pas.", old_none: "Aucun fichier à archiver avec ce critère.",
    old_of: "fichier(s)", page_of: "sur", page_prev: "Page précédente", page_next: "Page suivante", more_left: "Afficher la suite", old_outside: "pas encore concerné(s) par la rétention réglée",
    shortcuts_label: "Laisser un raccourci dans SharePoint",
    shortcuts_hint: "Désactivé : rien n'est laissé à la place du fichier. On le retrouve sur le NAS ou dans le Catalogue, d'où on le restaure. Les raccourcis déjà posés restent.",
    site_shortcuts: "Raccourci dans SharePoint", inherit: "Réglage général",
    /* journal */
    j_journal: "Journal", j_runs: "Passages", j_files: "Fichiers de logs", journal_where: "Journal permanent, conservé avec l'archive : jamais tourné ni purgé.",
    logs_where: "Dossier des logs sur le NAS", logs_help: "Des fichiers texte lisibles : journal.log (tout ce qui se passe, jour par jour), runs.log (une ligne par passage) et le détail de chaque passage dans le dossier runs.",
    view: "Afficher", download: "Télécharger", file: "Fichier", modified_on: "Modifié le",
    /* paramètres */
    s_sources: "Sites SharePoint", s_general: "Général", s_security: "Mode et sécurité", s_alerts: "Alertes",
    add_site: "Ajouter un site SharePoint", edit: "Modifier", site_label: "Nom affiché", site_url: "Adresse du site SharePoint",
    site_url_hint: "Par exemple https://contoso.sharepoint.com/sites/Compta", find_site: "Rechercher le site", pick_libs: "Bibliothèques à archiver",
    lib_folder_hint: "Le sous-dossier range cette bibliothèque à part, dans le dossier du site sur le NAS. Il ne change rien à ce qui est archivé.", lib_folder_auto: "vide : aucun", lib_folder_auto_named: "vide :",
    nas_folder: "Dossier sur le NAS", nas_auto: "Dossier au nom du site (automatique)", nas_sub: "Dossier avec un autre nom",
    nas_sub_name: "Nom du dossier", lib_folder: "Sous-dossier sur le NAS", site_retention: "Rétention de ce site", retention_inherit: "Comme le site",
    pick_hint: "Cochez ce qui doit être archivé, décochez ce qui doit rester dans SharePoint. La rétention et les exclusions s'appliquent ensuite à ce qui est coché.",
    pick_library: "Toute la bibliothèque", pick_label: "Archiver", to_archive: "à archiver aujourd'hui", nothing_chosen: "Rien n'est coché : rien ne sera archivé.",
    mixed_title: "Des choix différents à l'intérieur", mixed_text: "élément(s) à l'intérieur ont un autre choix. Votre réponse les remplacera.",
    review_needed: "La suppression de ce que vous venez d'ajouter attend que vous relisiez le plan (Plan & autorisation).",
    choice_all: "Archivage : toute la bibliothèque", choice_all_but: "Archivage : toute la bibliothèque, sauf", choice_some: "Archivage :", choice_none: "Rien de choisi pour l'archivage", choose_in_explorer: "Choisir dans l'Explorateur",
    pick_later: "Ce qui est archivé se choisit ensuite dans l'Explorateur. Un site ajouté ici n'archive rien tant que vous n'avez rien coché.",
    plan_choices: "Choix dans l'Explorateur", bins: "Corbeilles SharePoint", bin1: "Corbeille du site", bin2: "2e niveau",
    bins_hint: "Les vider libère de la place, mais ce qui en sort n'est plus récupérable depuis SharePoint. Le 2e niveau est réservé aux administrateurs du site.",
    exclusions: "Exclusions (une par ligne, ex. **/Modèles/**)", will_land: "Les fichiers seront rangés dans", site_paused: "En pause", site_active: "Actif",
    confirm_remove_site: "Retirer ce site de la configuration ? Aucun fichier n'est supprimé.", remove: "Retirer", paused_help: "Un site en pause n'est ni synchronisé ni archivé.",
    default_retention: "Rétention par défaut", retention_hint: "Durée sans modification avant archivage.", schedule: "Planification", custom: "Personnalisée",
    sch_daily2: "Tous les jours à 2 h", sch_daily23: "Tous les jours à 23 h", sch_sat: "Le samedi à 3 h", sch_mon: "Le lundi à 3 h", cron_hint: "Expression cron, heure du conteneur",
    nas_edits_title: "Fichiers modifiés sur le NAS", nas_edits_help: "Si quelqu'un modifie un fichier archivé, il est repéré. En manuel, on le remonte à la demande ; en automatique, il retourne seul dans SharePoint une fois laissé tranquille.",
    nas_manual: "Manuel (à la demande)", nas_auto_mode: "Automatique", settle: "Délai avant remontée (min)", scan: "Contrôle toutes les (min)",
    shortcuts_title: "Raccourcis", unc_prefix: "Chemin réseau de l'archive", unc_hint: "Ce que voient les postes, par exemple \\\\NAS\\archives. Utilisez un nom ou une adresse que les PC savent résoudre.",
    readonly_cfg: "Fixé à l'installation, dans config.yaml sur le NAS.",
    storage_title: "Stockage", mode_title: "Mode de fonctionnement", mode_change: "Changer de mode", mode_apply: "Appliquer",
    mode_dry_help: "Rien n'est copié ni supprimé. Pour préparer et vérifier.",
    mode_copy_help: "Les fichiers sont copiés et vérifiés sur le NAS. SharePoint n'est pas modifié.",
    mode_live_help: "Les fichiers vérifiés sont supprimés de SharePoint, après relecture du plan. Demande le droit « write » sur chaque site.",
    mode_restore_note: "La restauration d'un fichier archivé écrit dans SharePoint : elle n'est possible qu'en mode Réel.",
    mode_forced: "La simulation est imposée par le conteneur : retirez SHARECELLAR_FORCE_DRY_RUN du fichier compose pour pouvoir changer de mode.",
    method: "Suppression dans SharePoint", method_bin: "Vers la corbeille (récupérable environ 93 jours)", method_perm: "Définitive (libère la place tout de suite)",
    method_hint: "En définitive, la copie du NAS devient la seule : vérifiez qu'elle est sauvegardée.",
    cap: "Suppressions maximum par passage", cap_hint: "Nombre de fichiers que ShareCellar peut supprimer de SharePoint en un passage (en général, la nuit). Une fois atteint, le passage s'arrête et la suite attend le suivant. Commencez à 20, puis augmentez. Réglable en mode Réel : la simulation et la copie ne suppriment rien.",
    live_title: "Passer en mode Réel", live_help: "Des fichiers pourront être supprimés de SharePoint, une fois le plan relu et autorisé. Saisissez votre mot de passe.",
    live_help_perm: "Suppression DÉFINITIVE : rien ne passera par la corbeille SharePoint.",
    syncing_site: "Inventaire du site lancé : il apparaîtra dans l'Explorateur dans quelques instants.",
    old_unchecked: "non cochés", could_be: "fichiers anciens pourraient l'être", old_hidden: "fichier(s) ancien(s) non coché(s) n'apparaissent pas ici.", whole_library: "Toute la bibliothèque",
    cfg_mode: "Mode", cfg_deletions: "Suppressions autorisées (config)", cfg_method: "Méthode de suppression", cfg_root: "Dossier d'archive (conteneur)", cfg_sidecars: "Fiches de description", cfg_logs: "Dossier des logs",
    sidecar_hidden: "Dossier caché .sharecellar", sidecar_beside: "À côté de chaque fichier", yes: "oui", no: "non",
    settings_file: "Réglages enregistrés dans /data/settings.yaml (interface web)", settings_cfg: "Réglages lus dans config.yaml",
    not_editable: "Cette instance n'a pas de fichier de configuration modifiable.",
    step_find: "Trouver le site", step_set: "Régler l'archivage", no_libs: "Aucune bibliothèque de documents trouvée sur ce site.",
    /* connexion Microsoft 365 */
    s_connection: "Connexion", id_missing: "ShareCellar n'est pas encore connecté à Microsoft 365 : rien ne sera archivé.", id_go: "Connecter",
    id_title: "Connexion à Microsoft 365", id_step_cert: "1. Certificat", id_step_entra: "2. Dans Microsoft Entra", id_step_ids: "3. Identifiants",
    id_cert_help: "ShareCellar fabrique sa clé sur le NAS et ne la donne à personne. Seule la partie publique se télécharge.",
    id_generate: "Générer le certificat", id_regenerate: "En générer un autre", id_download: "Télécharger le certificat",
    id_thumbprint: "Empreinte", id_expires: "Expire le", id_days: "jours restants", id_expired: "expiré",
    id_entra_1: "Inscriptions d'applications → Nouvelle inscription (cet annuaire uniquement, sans URI de redirection).",
    id_entra_2: "Certificats et secrets → Certificats → Charger le certificat téléchargé ici.",
    id_entra_3: "Autorisations de l'API → Microsoft Graph → Application → Sites.Selected, puis accorder le consentement administrateur.",
    id_entra_4: "Donner à l'application un accès à chaque site à archiver (voir le guide « Application Entra »). Sans lui, le site reste invisible.",
    id_entra_check: "Entra affiche une empreinte à côté du certificat chargé : elle doit être identique à celle écrite dans le journal du conteneur (docker logs sharecellar).",
    id_script: "Le script New-ShareCellarApp.ps1 sait faire les étapes Entra avec ce certificat : option -CertPath.",
    id_tenant: "ID de l'annuaire (locataire)", id_client: "ID d'application (client)", id_connect: "Tester et activer",
    id_connect_help: "Rien n'est enregistré tant que Microsoft n'a pas accepté. Ensuite, le tenant et l'application ne se changent plus depuis cette page.",
    id_need_cert: "Générez d'abord le certificat (étape 1) et chargez-le dans Entra.",
    id_password_title: "Confirmer avec votre mot de passe", id_password_help: "Ce réglage décide à quel Microsoft 365 ShareCellar se connecte. Votre mot de passe :",
    id_connected: "Connecté", id_from_file: "Réglée dans config.yaml sur le NAS : cette page permet seulement de la tester.",
    id_locked: "Verrouillés. Pour changer d'application ou de tenant : « sharecellar identity reset » sur le NAS, puis redémarrer le conteneur.",
    id_auth: "Authentification", id_auth_certificate: "certificat", id_auth_secret: "secret client",
    id_test: "Tester la connexion", id_done: "ShareCellar est connecté.", id_next_site: "Ajoutez maintenant un premier site dans l'onglet « Sites SharePoint ».",
    id_renew: "Renouveler le certificat", id_renew_help: "Le certificat en place reste utilisé tant que Microsoft n'a pas accepté le nouveau. Ajoutez le nouveau dans Entra à côté de l'ancien.",
    id_renew_start: "Préparer un nouveau certificat", id_renew_apply: "Tester et remplacer", id_renew_drop: "Abandonner", id_renewed: "Certificat remplacé. Vous pouvez retirer l'ancien dans Entra.",
  },
};
const ACTION_LABEL = {
  fr: { detected: "détecté", copied: "copié", verified: "vérifié", deleted: "supprimé", stub_created: "raccourci créé", restored: "restauré", no_stub: "archivé sans raccourci", error: "erreur", nas_modified: "modifié sur le NAS", nas_missing: "absent du NAS" },
};
const EVENT_LABEL = {
  fr: { run_started: "passage démarré", run_finished: "passage terminé", service_started: "service démarré", login: "connexion", login_failed: "connexion refusée", user_created: "compte créé", password_changed: "mot de passe changé", deletions_confirmed: "suppressions autorisées", deletions_revoked: "autorisation retirée", emergency_stop: "arrêt d'urgence", emergency_stop_lifted: "arrêt d'urgence levé", restore_requested: "restauration demandée", rule_set: "règle enregistrée", rule_removed: "règle supprimée", config_changed: "configuration modifiée", mode_changed: "mode changé", identity_certificate: "certificat généré", identity_connected: "connexion Microsoft 365 activée", certificate_renewed: "certificat remplacé" },
};

let SESSION = null;
const t = (k) => I18N.fr[k] || k;
const MODE_LABEL = { "dry-run": "Simulation", copy: "Copie", live: "Réel" };
const STATUS_LABEL = { ok: "réussi", done: "terminé", failed: "échec", error: "erreur", stopped: "arrêté", running: "en cours", queued: "en attente" };
const JOB_LABEL = { archive: "archivage", restore: "restauration" };
const modeBadge = (m) => h("span", { class: "mode " + m }, MODE_LABEL[m] || m);
const AGES = ["1y", "2y", "3y", "4y", "5y", "7y", "10y"];
// Liste de durées, partout la même. ``inherit`` ajoute le choix « hériter » (valeur vide).
function ageSelect(attrs, current, inherit) {
  const values = current && !AGES.includes(current) ? [current, ...AGES] : AGES;
  const el = h("select", attrs, inherit ? h("option", { value: "" }, inherit) : null, values.map((v) => h("option", { value: v }, retFr(v))));
  el.value = current || (inherit ? "" : "3y");
  return el;
}
function searchField(attrs) {
  const input = h("input", { type: "search", autocomplete: "off", ...attrs });
  return { input, node: h("div", { class: "search", role: "search" }, ic("search"), input) };
}
// « 5y » → « 5 ans », « 18m » → « 18 mois », « 90d » → « 90 jours » (affichage seulement).
const retFr = (v) => { const m = /^(\d+)\s*([ymd])$/i.exec(v || ""); return m ? m[1] + " " + ({ y: +m[1] > 1 ? "ans" : "an", m: "mois", d: +m[1] > 1 ? "jours" : "jour" })[m[2].toLowerCase()] : (v || "—"); };
const SKIP_FR = { pinned: "écarté de l'archivage", checked_out: "extrait (en cours de modification)", modified_during_archive: "modifié pendant l'archivage", modified_since_detection: "modifié depuis la détection",
  retention_label: "étiquette de rétention", retention_label_unreadable: "étiquette illisible", gone: "disparu de SharePoint", no_longer_eligible: "plus assez ancien", no_remote_hash: "sans empreinte SharePoint",
  outside_selection: "non choisi pour l'archivage", excluded_glob: "exclu par un motif", below_min_size: "trop petit", above_max_size: "trop volumineux", no_modified_date: "sans date de modification", stub: "raccourci ShareCellar", not_a_file: "pas un fichier" };
const skipLabel = (k) => SKIP_FR[k] || k;
const STATE_LABEL = { detected: "détecté", downloading: "en cours de copie", verified: "vérifié", stored: "en copie seule (SharePoint intact)", deleted: "supprimé, raccourci à poser",
  archived: "archivé", restored: "restauré", skipped: "ignoré", failed: "en échec" };
const actionLabel = (a) => (a.startsWith("event:") ? (EVENT_LABEL.fr[a.slice(6)] || a.slice(6)) : a.startsWith("skipped:") ? "ignoré : " + skipLabel(a.slice(8)) : ACTION_LABEL.fr[a] || a);

// ---------------------------------------------------------------- helpers
const ic = (name, cls) => h("span", { class: "ms " + (cls || ""), "aria-hidden": "true" }, name);
const LOGO_BODY = "M865.5,1074.3c-199,13.3-398.1,13.3-597.1,0c-112-7.5-201.3-96.7-208.8-208.8c-13.3-199-13.3-398.1,0-597.1c7.5-112,96.7-201.3,208.8-208.8c199-13.3,398.1-13.3,597.1,0c112,7.5,201.3,96.7,208.8,208.8c13.3,199,13.3,398.1,0,597.1C1066.8,977.5,977.5,1066.8,865.5,1074.3z";
// Logo : le carré arrondi des applications Arobase, avec trois cercles qui évoquent SharePoint.
const LOGO = () => {
  const ns = "http://www.w3.org/2000/svg", svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 1133.9 1133.9"); svg.setAttribute("aria-hidden", "true");
  const shape = (tag, attrs) => { const el = document.createElementNS(ns, tag); for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v); svg.append(el); };
  shape("path", { d: LOGO_BODY, fill: "#0B6E8F" });
  for (const [cx, cy, r, fill] of [[478, 420, 236, "#8FD0E3"], [700, 610, 196, "#C8EAF3"], [478, 752, 158, "#FFFFFF"]])
    shape("circle", { cx, cy, r, fill, stroke: "#0B6E8F", "stroke-width": 34 });
  return svg;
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
  const u = ["o", "Ko", "Mo", "Go", "To"]; let i = 0, v = Number(n);
  while (v >= 1024 && i < u.length - 1) { v /= 1024; i++; }
  const digits = i === 0 ? 0 : 1;
  return v.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits }) + "\u00a0" + u[i];
};
const loc = () => "fr-FR";
const fmtDate = (s) => (s ? new Date(s).toLocaleDateString(loc()) : "");
const fmtDateTime = (s) => (s ? new Date(s).toLocaleString(loc(), { dateStyle: "short", timeStyle: "medium" }) : "");
const fmtShort = (s) => (s ? new Date(s).toLocaleString(loc(), { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" }) : "");
const fmtNum = (n) => Number(n || 0).toLocaleString(loc());
const fmtCount = (n) => fmtNum(n) + (Number(n) > 1 ? " fichiers" : " fichier");
const runDetail = (d) => {
  const m = Object.fromEntries([...(d || "").matchAll(/(\w+)=(\S+)/g)].map((x) => [x[1], x[2]]));
  if (!m.candidates) return d;
  return (STATUS_LABEL[m.status] || m.status) + " · " + m.candidates + " " + t("candidates").toLowerCase() + " · " + m.archived + " " + t("archived").toLowerCase() + " · " + m.skipped + " " + t("skipped").toLowerCase() + " · " + m.errors + " " + t("errors").toLowerCase();
};
const lastSeg = (u) => String(u || "").replace(/\/+$/, "").split("/").pop();

function toast(msg, bad) {
  const box = document.getElementById("toast");
  const n = h("div", { class: bad ? "bad" : "" }, msg);
  box.append(n);
  setTimeout(() => n.remove(), 6000);
}
const PAGE = 100;
let WAITING = 0;
// Une barre en haut de l'écran dès qu'une réponse tarde : sinon la page semble figée.
function waiting(delta) {
  WAITING += delta;
  if (WAITING === 1 && delta > 0) setTimeout(() => { if (WAITING) document.body.classList.add("busy"); }, 250);
  if (!WAITING) document.body.classList.remove("busy");
}
async function api(path, opts = {}) {
  const headers = { Accept: "application/json" };
  if (opts.body !== undefined) headers["Content-Type"] = "application/json";
  if (SESSION && SESSION.csrf) headers["X-CSRF-Token"] = SESSION.csrf;
  waiting(1);
  let res;
  try {
    res = await fetch("/api" + path, {
      method: opts.method || "GET", headers, credentials: "same-origin",
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } finally { waiting(-1); }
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
const NAV = [["overview", "dashboard"], ["explorer", "folder_open"], ["catalog", "inventory_2"], ["journal", "history"], ["rules", "push_pin"], ["plan", "fact_check"]];
const ROUTES = [...NAV.map((r) => r[0]), "settings"];
const route = () => (location.hash.replace("#/", "") || "overview").split("?")[0];
let BADGES = {};

// « 1–100 sur 22 620 » et les flèches ; sans total (journal), on sait seulement s'il y a une suite.
function pager(offset, shown, total, more, go) {
  const arrow = (label, icon, off, to) => h("button", { class: "icon", disabled: off, "aria-label": label, title: label, onclick: () => go(to) }, ic(icon));
  const range = shown ? fmtNum(offset + 1) + "–" + fmtNum(offset + shown) : "";
  return h("div", { class: "pager" },
    h("span", { class: "muted small" }, total === null ? range : range + " " + t("page_of") + " " + fmtNum(total)),
    offset > 0 || more ? h("span", { class: "row" }, arrow(t("page_prev"), "chevron_left", offset === 0, Math.max(0, offset - PAGE)), arrow(t("page_next"), "chevron_right", !more, offset + PAGE)) : null);
}

function shell(module, content) {
  const cur = route();
  if (module !== (ROUTES.includes(cur) ? cur : "overview")) return; // réponse arrivée après un changement de page
  const root = document.getElementById("app");
  const missing = SESSION.configured === false && module !== "settings"
    ? callout("warn", "link_off", t("id_missing"), " ", h("button", { onclick: goConnect }, t("id_go"))) : null;
  const small = localStorage.getItem("sc_menu") === "reduit";
  const link = ([id, icon]) => h("a", { class: "sidebar-link m-" + id, href: "#/" + id, "aria-current": id === cur ? "page" : null, title: small ? t(id) : null },
    ic(icon), h("span", { class: "lbl" }, t(id)), BADGES[id] ? h("span", { class: "pastille" }, BADGES[id]) : null);
  const logout = safe(async () => { await api("/logout", { method: "POST" }); SESSION = null; await boot(); });
  const aside = h("aside", { id: "sidebar", class: small ? "reduit" : "" },
    h("div", { class: "brand" }, LOGO(), h("b", {}, "ShareCellar")),
    h("nav", { class: "main-nav", "aria-label": "Navigation principale" }, NAV.map(link)),
    h("div", { class: "mode-line" }, modeBadge(SESSION.mode)),
    h("nav", { class: "nav-foot" }, link(["settings", "settings"]),
      h("button", { class: "sidebar-link menu-toggle", title: small ? t("expand_menu") : t("collapse_menu"), onclick: () => { localStorage.setItem("sc_menu", small ? "" : "reduit"); render(); } },
        ic(small ? "left_panel_open" : "left_panel_close"), h("span", { class: "lbl" }, t("collapse_menu"))),
      h("button", { class: "sidebar-link only-reduit", title: t("signout"), "aria-label": t("signout"), onclick: logout }, ic("logout"))),
    h("div", { class: "account" },
      h("span", { class: "avatar", title: SESSION.user }, SESSION.user.slice(0, 2)),
      h("div", { class: "lbl" }, h("button", { class: "account-name", title: t("change_pw"), onclick: safe(changePassword) }, SESSION.user),
        h("button", { class: "account-out", onclick: logout }, t("signout")))));
  const topbar = h("div", { class: "topbar" }, h("button", { class: "icon", "aria-label": t("open_menu"), onclick: () => aside.classList.add("ouvert") }, ic("menu", "lg")), "ShareCellar");
  root.replaceChildren(h("div", { class: "layout" }, aside,
    h("div", { class: "backdrop", onclick: () => aside.classList.remove("ouvert") }),
    h("main", { id: "main", tabindex: "-1", class: "m-" + module }, h("div", { class: "content" }, topbar, missing, content, pageFoot()))));
}
// Pied de page commun aux applications Arobase : mentions, version, outils.
const pageFoot = () => h("footer", { class: "page-foot" },
  h("p", {}, "© " + new Date().getFullYear() + " Arobase SAS · Licence Apache 2.0", h("span", { class: "sep" }, "·"),
    h("a", { href: "https://github.com/nestyxx/sharecellar", target: "_blank", rel: "noopener", title: "Code source" }, "ShareCellar v" + SESSION.version)),
  h("p", {}, "Interface conçue avec ", h("a", { href: "https://www.anthropic.com/claude", target: "_blank", rel: "noopener" }, "Claude"), " (Anthropic) et ",
    h("a", { href: "https://fonts.google.com", target: "_blank", rel: "noopener" }, "Google Fonts"), "."));
const pageHead = (title, sub, ...actions) => h("div", { class: "page-head" }, h("div", {}, h("h1", { class: "titre-separateur" }, title), h("p", {}, sub)), h("div", { class: "row" }, actions));
const sectionTitle = (text) => h("h3", { class: "section titre-separateur" }, text);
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
      SESSION = await api("/session", { quiet: true });
      if (SESSION.configured === false) goConnect(); else render();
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
    pageHead(t("overview"), t("sub_overview"),
      h("button", { class: "primary", disabled: o.running, onclick: safe(async () => { await api("/run", { method: "POST" }); busy(); }) }, ic("play_arrow", "sm"), t("run_now")),
      h("button", { disabled: o.running, onclick: safe(async () => { await api("/sync", { method: "POST" }); busy(); }) }, ic("sync", "sm"), t("sync")),
      h("button", { class: o.kill_switch ? "" : "danger", onclick: safe(async () => { await api("/kill", { method: "POST", body: { on: !o.kill_switch } }); render(); }) }, ic(o.kill_switch ? "play_circle" : "stop_circle", "sm"), o.kill_switch ? t("kill_off") : t("kill_on"))),
    o.kill_switch ? callout("bad", "emergency_home", t("killed")) : null,
    certCallout(o.certificate),
    notifyCallout(o.notify_errors),
    failureCallout(o.last_failure),
    callout(o.mode === "live" ? "bad" : o.mode === "copy" ? "warn" : "", o.mode === "live" ? "bolt" : o.mode === "copy" ? "content_copy" : "science",
      h("strong", {}, t("mode") + " " + MODE_LABEL[o.mode].toLowerCase()), " — ", modeText, " ",
      o.mode === "live" ? h("span", { class: "badge " + (o.deletions_confirmed ? "b-ok" : "b-archivable") }, o.deletions_confirmed ? t("confirmed") : t("not_confirmed")) : null,
      " ", h("a", { href: "#/settings", onclick: () => sessionStorage.setItem("sc_settings_tab", "security") }, t("mode_change")),
      o.running ? h("div", { class: "muted" }, t("running")) : null),
    h("div", { class: "grid" },
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("inventory_2", "sm"), t("archived_files")), h("div", { class: "val" }, fmtNum(st.files)), (o.states.stored || {}).files ? h("div", { class: "sub" }, fmtNum(o.states.stored.files) + " " + t("s_stored")) : null),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("cloud_done", "sm"), t("freed")), h("div", { class: "val" }, fmtSize(o.freed_bytes)), h("div", { class: "sub" }, "≈ " + o.monthly_saving_usd.toFixed(2).replace(".", ",") + " $ / mois")),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("schedule", "sm"), t("next_run")), h("div", { class: "val" }, o.next_run ? fmtShort(o.next_run) : "—"), h("div", { class: "sub" }, scheduleLabel(o.schedule))),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, ic("edit_document", "sm"), t("nas_work")), h("div", { class: "val" }, fmtNum(nasMod)),
        h("div", { class: "sub" }, t("nas_work_modified") + (o.nas_edits.missing ? " · " + o.nas_edits.missing + " " + t("nas_work_missing") : "") + " · " + (o.nas_edits.mode === "auto" ? t("nas_mode_auto") + " " + o.nas_edits.settle_minutes + " " + t("nas_minutes") : t("nas_mode_manual"))))),
    o.failed ? h("div", { style: null }, callout("bad", "error", o.failed + " " + t("failed"), " ", h("a", { href: "#/catalog" }, t("catalog")))) : null,
    sectionTitle(t("sources")),
    sitesMap.size ? h("div", { class: "stack" }, [...sitesMap.values()].map((s) => h("div", { class: "card site" },
      h("div", { class: "site-head" }, ic("language", "lg"), h("div", { class: "grow" }, h("h3", {}, s.label), h("div", { class: "url" }, s.url)),
        s.enabled ? null : h("span", { class: "badge b-archivable" }, t("site_paused"))),
      s.libs.map((l) => {
        const pct = l.quota_total ? Math.min(100, (100 * l.quota_used) / l.quota_total) : 0;
        const bar = h("div", { class: "bar", role: "img", "aria-label": pct.toFixed(1) + " %" }, h("span", {})); bar.firstChild.style.width = Math.max(pct, 0.5) + "%";
        return h("div", { class: "lib", style: null },
          h("div", {}, h("div", { class: "name" }, ic("folder_open", "sm"), l.name), h("div", { class: "muted small" }, fmtCount(l.files)), choiceLine(l)),
          h("div", {}, h("div", { class: "route" }, ic("arrow_forward", "sm"), unc(o, l.path || "/")), l.quota_total ? [bar, h("div", { class: "muted small" }, fmtSize(l.quota_used) + " / " + fmtSize(l.quota_total))] : null),
          h("div", { class: "small" }, h("div", { class: "muted" }, t("retention")), h("strong", {}, retFr(l.retention))),
          h("div", { class: "small" }, h("div", { class: "muted" }, t("archived")), h("strong", {}, fmtNum(l.archived_files)), h("span", { class: "muted" }, " · " + fmtSize(l.archived_bytes))));
      }),
      binsRow(s.url),
      h("div", { class: "site-head small muted" }, ic("sync", "sm"), l0(s).last_sync ? t("last_sync") + " : " + fmtDateTime(l0(s).last_sync) : t("never_synced"))))) :
      callout("", "info", t("explorer_empty"), " ", h("a", { href: "#/settings" }, t("settings"))),
    sectionTitle(t("recent_runs")), runsTable(o.runs),
    o.jobs.length ? [sectionTitle(t("jobs")), jobsTable(o.jobs)] : null,
  ]);
}
// Un certificat qui expire ou un passage de nuit en échec ne doivent pas passer inaperçus.
function certCallout(c) {
  if (!c || !c.warn) return null;
  if (!c.readable) return callout("bad", "gpp_bad", h("strong", {}, t("cert_unreadable")), " " + c.path);
  if (c.expired) return callout("bad", "gpp_bad", h("strong", {}, t("cert_expired") + " le " + fmtDate(c.expires) + "."), " " + t("cert_expired_help"));
  const days = c.days_left < 1 ? "aujourd'hui" : "dans " + c.days_left + (c.days_left > 1 ? " jours" : " jour");
  return callout("warn", "schedule", h("strong", {}, t("cert_expires") + " " + days + " (le " + fmtDate(c.expires) + ")."), " " + t("cert_help"));
}
function failureCallout(f) {
  if (!f) return null;
  const when = fmtDateTime(f.at);
  const title = (f.run_id ? "Passage " + f.run_id + " " + t("fail_" + f.kind) : t("fail_" + f.kind)) + " (" + when + ")";
  const see = f.run_id ? h("a", { href: "#/journal", onclick: () => sessionStorage.setItem("sc_journal_tab", "runs") }, t("fail_see")) : null;
  if (f.resolved) return h("p", { class: "muted small" }, t("fail_last") + " : " + title + " ; " + t("fail_resolved") + " ", see);
  return callout(f.kind === "stopped" ? "warn" : "bad", f.kind === "stopped" ? "pause_circle" : "error",
    h("strong", {}, title), " ", see, f.message ? h("div", { class: "small" }, f.message) : null);
}
// Une alerte qui ne part pas serait un silence de plus.
function notifyCallout(errors) {
  const failed = Object.entries(errors || {});
  if (!failed.length) return null;
  return callout("bad", "notifications_off", h("strong", {}, t("al_send_failed")), " ",
    h("a", { href: "#/settings", onclick: () => sessionStorage.setItem("sc_settings_tab", "alerts") }, t("al_settings")),
    failed.map(([c, e]) => h("div", { class: "small" }, (c === "email" ? "E-mail" : "ntfy") + " : " + e.message)));
}
// Ce qui a été choisi pour une bibliothèque, en une ligne.
const names = (list) => list.slice(0, 3).map((f) => "/" + f).join(", ") + (list.length > 3 ? " …" : "");
function choiceText(c) {
  if (c.all) return c.off.length ? t("choice_all_but") + " " + names(c.off) : t("choice_all");
  return c.on.length ? t("choice_some") + " " + names(c.on) + (c.off.length ? " (sauf " + names(c.off) + ")" : "") : t("choice_none");
}
function choiceLine(l) {
  if (!l.choice) return null;
  return h("div", { class: "small choice" }, ic("checklist", "sm"), h("span", {}, choiceText(l.choice), " · ",
    h("a", { href: "#/explorer", onclick: () => sessionStorage.setItem("sc_lib", l.id) }, t("choose_in_explorer"))));
}
// Les deux corbeilles d'un site : de simples liens, chacun y agit avec ses propres droits SharePoint.
function binsRow(siteUrl) {
  const link = (page, label, icon) => h("a", { class: "btn", href: siteUrl.replace(/\/+$/, "") + "/_layouts/15/" + page, target: "_blank", rel: "noopener noreferrer" }, ic(icon, "sm"), label);
  return h("div", { class: "bins" }, h("div", { class: "row" }, h("strong", { class: "small" }, t("bins")),
    link("RecycleBin.aspx", t("bin1"), "delete"), link("AdminRecycleBin.aspx?view=5", t("bin2"), "delete_forever")),
    h("div", { class: "muted small" }, t("bins_hint")));
}
const scheduleLabel = (cron) => { const known = SCHEDULES.find(([v]) => v === cron); return known ? t(known[1]) : "cron " + cron; };
const l0 = (s) => s.libs.reduce((a, b) => ((a.last_sync || "") >= (b.last_sync || "") ? a : b), s.libs[0]);
const statusBadge = (s) => h("span", { class: "badge " + ({ ok: "b-ok", done: "b-ok", failed: "b-bad", stopped: "b-archivable", running: "b-archived", queued: "b-active" }[s] || "b-active") }, STATUS_LABEL[s] || s);
function runsTable(runs) {
  if (!runs.length) return h("p", { class: "muted" }, t("none"));
  return tableOf(["#", t("when"), t("mode"), t("status"), t("candidates"), t("archived"), t("skipped"), t("errors")],
    runs.map((r) => h("tr", {}, h("td", {}, r.id), h("td", {}, fmtDateTime(r.started_at)), h("td", {}, modeBadge(r.mode)), h("td", {}, statusBadge(r.status), r.note ? h("div", { class: "muted small" }, r.note) : null),
      h("td", { class: "num" }, fmtNum(r.candidates)), h("td", { class: "num" }, fmtNum(r.archived)), h("td", { class: "num" }, fmtNum(r.skipped)), h("td", { class: "num" }, fmtNum(r.errors)))), [4, 5, 6, 7]);
}
function jobsTable(jobs) {
  return tableOf(["#", t("action"), t("when"), t("status"), t("result")], jobs.map((j) => h("tr", {}, h("td", {}, j.id), h("td", {}, JOB_LABEL[j.kind] || j.kind), h("td", {}, fmtDateTime(j.created_at)), h("td", {}, statusBadge(j.state)), h("td", { class: "muted" }, j.result || ""))));
}

// -------------------------------------------------------------- explorer
let MENU = null;
function closeMenu() { if (MENU) { MENU.remove(); MENU = null; } }
document.addEventListener("click", closeMenu);
document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeMenu(); });

async function viewExplorer() {
  const ov = await api("/overview");
  ov.libraries = ov.libraries.filter((l) => l.configured); // une bibliothèque retirée des réglages n'a plus d'arborescence
  if (!ov.libraries.length) { shell("explorer", [pageHead(t("explorer"), t("sub_overview")), callout("", "info", t("explorer_empty"), " ", h("a", { href: "#/settings" }, t("settings")))]); return; }
  const libId = Number(sessionStorage.getItem("sc_lib")) || ov.libraries[0].id;
  const pick = (id) => { sessionStorage.setItem("sc_lib", id); render(); };
  const cur = ov.libraries.find((l) => l.id === libId) || ov.libraries[0];
  const view = sessionStorage.getItem("sc_view") || "tree";
  const years = Number(sessionStorage.getItem("sc_years")) || 0;
  const age = h("select", { id: "age" }, [[0, t("age_rule") + " (" + retFr(cur.retention) + ")"], ...[1, 2, 3, 4, 5].map((n) => [n, retFr(n + "y")])].map(([v, l]) => h("option", { value: String(v) }, l)));
  age.value = String(years);
  age.addEventListener("change", () => { sessionStorage.setItem("sc_years", age.value); render(); });
  const body = h("div", {});
  shell("explorer", [pageHead(t("explorer"), cur.site_label + " › " + cur.name + (cur.path ? "  ·  " + unc(ov, cur.path) : "")),
    ov.libraries.length > 1 ? h("div", { class: "toolbar" }, tabBar(ov.libraries.map((l) => [String(l.id), l.site_label + " / " + l.name]), String(cur.id), pick)) : null,
    h("div", { class: "toolbar" }, tabBar([["tree", t("view_tree")], ["old", t("view_old")]], view, (v) => { sessionStorage.setItem("sc_view", v); render(); }),
      h("div", { class: "age-filter", title: t("age_note") }, ic("history", "sm"), h("label", { for: "age" }, t("older_than")), age)),
    body]);
  if (view === "old") { await drawOld(cur.id, years, body); return; }
  // Après un choix, tout est redessiné à part puis remplacé : les dossiers ouverts le restent.
  const draw = async () => {
    const treeRoot = h("ul", { class: "tree", role: "tree", "aria-label": t("explorer") });
    const data = await loadChildren(cur.id, "", treeRoot, SHOWN.get(cur.id + "|") || 0);
    body.replaceChildren(h("p", { class: "muted" }, t("pick_hint")), h("div", { class: "table-wrap" },
      data ? libraryRow(cur, data) : null,
      h("div", { class: "tree-head", "aria-hidden": "true" }, h("span", {}, t("name")), h("span", {}, t("modified")), h("span", { class: "num" }, t("size")), h("span", {}, t("status")), h("span", {})),
      treeRoot));
  };
  redrawTree = draw;
  await draw();
}
let redrawTree = async () => {};
const OPEN = new Set();    // dossiers dépliés (« bibliothèque|chemin »)
const SHOWN = new Map();   // nombre d'éléments affichés par dossier, au-delà de la première page
function pickBox(libId, item, refresh, label) {
  const box = h("input", { type: "checkbox", class: "pick", "aria-label": t("pick_label") + " : " + label,
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); safe(toggleChoice)(libId, item, refresh); } });
  box.checked = item.selected && !item.mixed;
  box.indeterminate = item.mixed > 0;
  return box;
}
async function choose(libId, item, archive, refresh) {
  const d = await api("/selection", { method: "POST", body: { library_id: libId, path: item.path, archive } });
  if (d.needs_review) toast(t("review_needed"));
  await refresh();
}
async function toggleChoice(libId, item, refresh) {
  if (!item.mixed) return choose(libId, item, !item.selected, refresh);
  const answer = await openDialog(t("mixed_title"), [h("p", {}, item.mixed + " " + t("mixed_text"))],
    { buttons: [{ label: t("cancel"), value: "", icon: "close" }, { label: t("choose_none"), value: "off" }, { label: t("choose_all"), value: "on", primary: true, icon: "check" }] });
  if (answer) await choose(libId, item, answer === "on", refresh);
}
// Première ligne de l'arborescence : la bibliothèque entière, et ce que le choix donne.
function libraryRow(lib, data) {
  const root = { path: "", selected: data.selected, mixed: data.mixed };
  const chosen = data.to_archive, left = data.unchosen;
  const nothing = !data.selected && !data.mixed;
  const text = nothing ? t("nothing_chosen") + (left && left.files ? " " + fmtNum(left.files) + " " + t("could_be") + " (" + fmtSize(left.bytes) + ")." : "")
    : chosen ? fmtCount(chosen.files) + " " + t("to_archive") + " · " + fmtSize(chosen.bytes) + (left && left.files ? " · " + fmtNum(left.files) + " " + t("old_files") + " " + t("old_unchecked") : "") : "";
  return h("div", { class: "tree-root" },
    h("label", { class: "check" }, pickBox(lib.id, root, () => redrawTree(), lib.name), h("strong", {}, t("pick_library") + " « " + lib.name + " »")),
    h("span", { class: "muted small" }, text));
}
// Liste à plat des fichiers archivables (ou plus anciens que l'âge choisi).
async function drawOld(libId, years, host, offset = 0) {
  if (!host.childElementCount) host.replaceChildren(h("p", { class: "muted" }, t("loading")));
  const d = await api("/old?library_id=" + libId + "&years=" + years + "&offset=" + offset + "&limit=" + PAGE);
  const redraw = () => drawOld(libId, years, host, offset);
  if (!d.items.length && offset) return drawOld(libId, years, host, 0);
  const hidden = d.unchosen ? h("p", { class: "muted" }, fmtNum(d.unchosen) + " " + t("old_hidden")) : null;
  if (!d.items.length) { host.replaceChildren(h("p", { class: "muted" }, t("old_none")), hidden || ""); return; }
  const go = safe(async (to) => { await drawOld(libId, years, host, to); host.scrollIntoView({ block: "nearest" }); });
  const outside = d.total - d.eligible;
  host.replaceChildren(
    h("p", { class: "muted" }, fmtNum(d.total) + " " + t("old_of") + " · " + fmtSize(d.bytes)
      + (outside ? " · " + fmtNum(outside) + " " + t("old_outside") : "")),
    hidden || "",
    tableOf([t("path"), t("modified"), t("size"), t("status"), ""], d.items.map((it) => {
      const i = it.path.lastIndexOf("/");
      const more = h("button", { class: "icon", "aria-haspopup": "menu", "aria-label": t("actions") + " : " + it.name,
        onclick: (e) => { e.stopPropagation(); const r = e.currentTarget.getBoundingClientRect(); openMenu(r.left - 240, r.bottom, libId, it, redraw); } }, ic("more_horiz"));
      return h("tr", { oncontextmenu: (e) => { e.preventDefault(); openMenu(e.clientX, e.clientY, libId, it, redraw); } },
        h("td", {}, h("div", { class: "pathcell" }, i >= 0 ? h("span", { class: "dir" }, it.path.slice(0, i + 1)) : null, h("strong", {}, it.name))),
        h("td", {}, fmtDate(it.modified)), h("td", { class: "num" }, fmtSize(it.size)), h("td", {}, badge(it)), h("td", { class: "num" }, more));
    }), [2]),
    pager(offset, d.items.length, d.total, offset + d.items.length < d.total, go));
}
const treeUrl = (libId, path, offset, limit) => "/tree?library_id=" + libId + "&path=" + encodeURIComponent(path)
  + "&years=" + (Number(sessionStorage.getItem("sc_years")) || 0) + "&offset=" + offset + "&limit=" + limit;
const childCount = (ul) => ul.querySelectorAll(":scope > li[role=treeitem]").length;
async function loadChildren(libId, path, ul, want = 0) {
  ul.replaceChildren(h("li", { class: "muted", style: null }, h("div", { class: "node" }, t("loading"))));
  let data;
  try { data = await api(treeUrl(libId, path, 0, Math.min(2000, Math.max(PAGE, want)))); } catch (e) { ul.replaceChildren(h("li", { class: "b-bad" }, e.message)); return null; }
  ul.replaceChildren();
  if (!data.items.length) ul.append(h("li", { class: "muted", role: "none" }, h("div", { class: "node" }, t("folder_empty"))));
  const nodes = data.items.map((it) => treeNode(libId, it));
  ul.append(...nodes);
  moreRow(libId, path, ul, data.total);
  await Promise.all(nodes.map((n) => n.ready));
  return data;
}
// Ligne « Afficher la suite » en bas d'un dossier qui a plus d'éléments que ceux affichés.
function moreRow(libId, path, ul, total) {
  const shown = childCount(ul);
  if (shown >= total) return;
  const row = h("li", { role: "none" });
  const btn = h("button", { onclick: safe(async () => {
    btn.disabled = true;
    const d = await api(treeUrl(libId, path, shown, PAGE));
    row.remove();
    for (const it of d.items) ul.append(treeNode(libId, it));
    SHOWN.set(libId + "|" + path, childCount(ul));
    if (d.items.length) moreRow(libId, path, ul, d.total);
  }) }, ic("expand_more", "sm"), t("more_left"));
  row.append(h("div", { class: "node-more" }, btn, h("span", { class: "muted small" }, fmtNum(shown) + " " + t("page_of") + " " + fmtNum(total))));
  ul.append(row);
}
function badge(it) {
  if (it.folder && it.status !== "archived") {
    const state = it.mixed ? "partial" : it.status === "off" ? "off" : "on";
    return h("span", { class: "badge " + { partial: "b-archivable", off: "b-pinned", on: "b-archived" }[state] }, t("s_" + state));
  }
  const cls = { active: "b-active", archivable: "b-archivable", off: "b-pinned", archived: "b-archived", stub: "b-archived" }[it.status];
  let text = t("s_" + it.status);
  if (it.status === "active" && it.due) text += " → " + fmtDate(it.due);
  return h("span", { class: "badge " + cls }, text);
}
function treeNode(libId, it) {
  const key = libId + "|" + it.path;
  const li = h("li", { role: "treeitem", "aria-expanded": it.folder ? "false" : null });
  const childUl = h("ul", { role: "group" });
  childUl.hidden = true;
  const arrow = h("span", { class: "ms sm", "aria-hidden": "true" }, it.folder ? "chevron_right" : "");
  const show = async (open) => {
    li.setAttribute("aria-expanded", String(open)); arrow.textContent = open ? "expand_more" : "chevron_right";
    childUl.hidden = !open;
    if (open) OPEN.add(key); else OPEN.delete(key);
    if (open && !childUl.childElementCount) await loadChildren(libId, it.path, childUl, SHOWN.get(key) || 0);
  };
  const twisty = h("button", { class: "twisty" + (it.folder ? "" : " leaf"), "aria-label": it.name, tabindex: it.folder ? "0" : "-1",
    onclick: async (e) => { e.stopPropagation(); if (it.folder) await show(li.getAttribute("aria-expanded") !== "true"); } }, arrow);
  const olds = (n) => fmtNum(n) + " " + (n > 1 ? t("old_files") : "ancien");
  const extra = it.folder ? [it.old_files ? h("span", { class: "old-pill" }, olds(it.old_files) + " · " + fmtSize(it.old_bytes)) : null,
    it.unchosen_files ? h("span", { class: "old-pill out" }, olds(it.unchosen_files) + " " + (it.unchosen_files > 1 ? t("old_unchecked") : "non coché") + " · " + fmtSize(it.unchosen_bytes)) : null] : null;
  const rule = it.retention_rule ? h("span", { class: "badge b-pinned" }, retFr(it.retention_rule)) : null;
  const refresh = () => redrawTree();
  // ce qui est déjà sur le NAS ne se choisit plus : on le restaure
  const box = it.status === "archived" || it.status === "stub" ? h("span", { class: "pick-none" }) : pickBox(libId, it, refresh, it.name);
  const menuBtn = h("button", { class: "icon", "aria-haspopup": "menu", "aria-label": t("actions") + " : " + it.name, onclick: (e) => { e.stopPropagation(); const r = e.currentTarget.getBoundingClientRect(); openMenu(r.left - 240, r.bottom, libId, it, refresh); } }, ic("more_horiz"));
  const row = h("div", { class: "node", oncontextmenu: (e) => { e.preventDefault(); openMenu(e.clientX, e.clientY, libId, it, refresh); } },
    h("span", { class: "name" }, twisty, box, ic(it.folder ? "folder" : "description", it.folder ? "folder-ic" : ""), h("span", { class: "label" }, h("span", {}, it.name), extra, rule)),
    h("span", { class: "muted" }, fmtDate(it.modified)), h("span", { class: "num" }, it.folder ? fmtSize(it.bytes) : fmtSize(it.size)),
    h("span", {}, badge(it)),
    menuBtn);
  li.append(row, childUl);
  li.ready = it.folder && OPEN.has(key) ? show(true) : null;
  return li;
}
async function openMenu(x, y, libId, it, refresh) {
  closeMenu();
  const rules = await api("/rules");
  const own = (kind) => rules.find((r) => r.library_id === libId && r.path === it.path && r.kind === kind);
  const items = [];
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
  if (it.status !== "archived" && it.status !== "stub") {
    const on = () => choose(libId, it, true, refresh), off = () => choose(libId, it, false, refresh);
    if (it.mixed) items.push([t("choose_all"), "check_box", on], [t("choose_none"), "check_box_outline_blank", off]);
    else if (it.status === "off") items.push([t("choose_on"), "check_box", on]);
    else items.push([t("choose_off"), "check_box_outline_blank", off]);
  }
  if (it.folder) items.push([t("retention_custom"), "timer", async () => {
    const sel = ageSelect({ id: "dlg-age" }, (own("retention") || {}).value || "5y");
    const r = await openDialog(t("retention_custom"), [h("div", { class: "field" }, h("label", { for: "dlg-age" }, t("retention_prompt")), sel)],
      { buttons: [{ label: t("cancel"), value: "", icon: "close" }, { label: t("ok"), value: "ok", primary: true, icon: "check" }] });
    if (r === "ok") { await api("/rules", { method: "POST", body: { library_id: libId, path: it.path, kind: "retention", value: sel.value } }); await refresh(); } }]);
  if (own("retention")) items.push(["Retirer la rétention personnalisée", "timer_off", async () => { await api("/rules/" + own("retention").id, { method: "DELETE" }); await refresh(); }]);
  if (!it.folder && it.status !== "archived" && it.status !== "off")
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
  const search = searchField({ id: "q", placeholder: t("search"), value: sessionStorage.getItem("sc_q") || "", "aria-label": t("search") });
  const q = search.input;
  let state = sessionStorage.getItem("sc_cat_state") || "";
  const tabs = [["", t("all")], ["archived", "Archivés"], ["nas_modified", t("only_nas_modified")], ["stored", "Copie seule"], ["failed", "En échec"], ["skipped", t("skipped")]];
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
    : h("span", { class: "badge " + (s === "failed" ? "b-bad" : s === "archived" ? "b-archived" : "b-active") }, STATE_LABEL[s] || s);
  const pathCell = (p) => { const i = p.lastIndexOf("/"); return h("div", { class: "pathcell" }, i >= 0 ? h("span", { class: "dir" }, p.slice(0, i + 1)) : null, h("strong", {}, p.slice(i + 1))); };
  const catalogRow = (r) => h("tr", {}, h("td", {}, pathCell(r.orig_path), h("div", { class: "muted small" }, r.library + (r.error ? " — " + skipLabel(r.error) : ""))),
    h("td", { class: "num" }, fmtSize(r.size)), h("td", {}, fmtDate(r.modified)), h("td", {}, stateBadge(r.state, r.nas_state)), h("td", {}, fmtDate(r.archived_at)), h("td", { class: "num" }, rowActions(r)));
  const drawTabs = () => tabsHost.replaceChildren(tabBar(tabs, state, (id) => { state = id; sessionStorage.setItem("sc_cat_state", id); offset = 0; drawTabs(); load(); }));
  const load = safe(async () => {
    sessionStorage.setItem("sc_q", q.value);
    const d = await api("/catalog?q=" + encodeURIComponent(q.value) + "&state=" + state + "&offset=" + offset + "&limit=" + PAGE);
    out.replaceChildren(d.items.length ? tableOf([t("path"), t("size"), t("modified"), t("state"), "Archivé le", ""], d.items.map(catalogRow), [1]) : h("p", { class: "muted" }, t("none")),
      pager(offset, d.items.length, d.total, offset + d.items.length < d.total, (to) => { offset = to; load(); }));
  });
  q.addEventListener("input", () => { offset = 0; clearTimeout(q._t); q._t = setTimeout(load, 250); });
  shell("catalog", [pageHead(t("catalog"), t("sub_catalog")), h("div", { class: "toolbar" }, tabsHost, search.node), out]);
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
  const search = searchField({ placeholder: t("search"), "aria-label": t("search") });
  const q = search.input;
  const act = h("select", { "aria-label": t("action") }, [["", t("all_actions")], ["event", t("events")], ["detected", actionLabel("detected")], ["copied", actionLabel("copied")], ["verified", actionLabel("verified")], ["deleted", actionLabel("deleted")], ["stub_created", actionLabel("stub_created")], ["restored", actionLabel("restored")], ["no_stub", actionLabel("no_stub")], ["skipped", t("skipped")], ["error", actionLabel("error")]].map(([v, l]) => h("option", { value: v }, l)));
  const out = h("div", {});
  const kind = (a) => (a === "error" || a === "event:login_failed" || a === "nas_missing" ? "b-bad" : a.startsWith("skipped") || a === "nas_modified" ? "b-archivable" : a.startsWith("event:") ? "b-archived" : "b-ok");
  let offset = 0;
  const load = safe(async () => {
    // une ligne de plus que la page : elle dit s'il y a une suite
    const found = await api("/journal?limit=" + (PAGE + 1) + "&offset=" + offset + "&action=" + act.value + "&q=" + encodeURIComponent(q.value));
    const rows = found.slice(0, PAGE);
    out.replaceChildren(rows.length ? tableOf([t("when"), t("run"), t("action"), t("path"), t("size")], rows.map((r) => h("tr", { class: r.action.startsWith("event:") ? "is-event" : "" },
      h("td", {}, fmtDateTime(r.ts)), h("td", {}, r.run != null ? "#" + r.run : ""), h("td", {}, h("span", { class: "badge " + kind(r.action) }, actionLabel(r.action))),
      h("td", {}, h("div", { class: "pathcell" }, r.path || ""), r.detail ? h("div", { class: "muted small" }, r.action === "event:run_finished" ? runDetail(r.detail) : r.detail) : null), h("td", { class: "num" }, r.size != null ? fmtSize(r.size) : ""))), [4]) : h("p", { class: "muted" }, t("none")),
      pager(offset, rows.length, null, found.length > PAGE, (to) => { offset = to; load(); }));
  });
  const restart = () => { offset = 0; load(); };
  q.addEventListener("input", () => { clearTimeout(q._t); q._t = setTimeout(restart, 250); }); act.addEventListener("change", restart);
  host.replaceChildren(h("div", { class: "toolbar" }, h("div", { class: "row" }, search.node, act),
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
    rules.length ? tableOf([t("library"), t("path"), t("rule_kind"), t("note"), ""], rules.map((r) => h("tr", {}, h("td", {}, lastSeg(r.site_url) + " / " + r.library), h("td", {}, r.path ? h("span", { class: "pill-code" }, "/" + r.path) : t("whole_library")),
      h("td", {}, r.kind === "never" ? h("span", { class: "badge b-pinned" }, t("never")) : r.kind === "always" ? h("span", { class: "badge b-archived" }, t("always")) : h("span", { class: "badge b-archivable" }, t("retention") + " " + retFr(r.value))), h("td", { class: "muted" }, (r.note || "") + (r.created_by ? " (" + r.created_by + ")" : "")),
      h("td", { class: "num" }, h("button", { class: "danger", onclick: safe(async () => { await api("/rules/" + r.id, { method: "DELETE" }); render(); }) }, ic("delete", "sm"), t("delete")))))) : h("p", { class: "muted" }, t("none"))]);
}

// ------------------------------------------------------------------ plan
async function viewPlan() {
  const p = await api("/plan?limit=" + PAGE);
  const limited = p.choices.filter((c) => !c.all || c.off.length); // là où tout n'est pas pris
  const rows = h("div", {});
  const drawRows = (d) => rows.replaceChildren(d.items.length ? tableOf([t("library"), t("path"), t("size"), t("modified"), t("retention")], d.items.map((i) => h("tr", {}, h("td", {}, i.library), h("td", {}, h("div", { class: "pathcell" }, i.path)), h("td", { class: "num" }, fmtSize(i.size)), h("td", {}, fmtDate(i.modified)), h("td", { class: "muted" }, i.rule))), [2]) : h("p", { class: "muted" }, t("none")),
    pager(d.offset, d.items.length, d.count, d.offset + d.items.length < d.count, safe(async (to) => { drawRows(await api("/plan?limit=" + PAGE + "&offset=" + to)); rows.scrollIntoView({ block: "nearest" }); })));
  drawRows(p);
  const confirmBtn = h("button", { class: "primary", disabled: !p.deletions_allowed || p.confirmed || p.count === 0, onclick: safe(async () => {
    const pw = await promptDialog(t("plan_confirm"), t("plan_confirm_help"), "", "password");
    if (pw) { await api("/confirm-deletions", { method: "POST", body: { plan_id: p.plan_id, password: pw } }); toast(t("confirmed")); render(); } }) }, ic("lock_open", "sm"), t("plan_confirm"));
  shell("plan", [pageHead(t("plan_title"), t("sub_plan"), confirmBtn, p.confirmed ? h("button", { onclick: safe(async () => { await api("/revoke-deletions", { method: "POST" }); render(); }) }, ic("lock", "sm"), t("revoke")) : null),
    !p.deletions_allowed ? callout("warn", "lock", t("deletions_blocked")) : null,
    limited.length ? callout("", "checklist", t("plan_choices") + " — " + limited.map((c) => c.library + " : " + choiceText(c).replace(/^Archivage : /, "")).join(" ; ")) : null,
    h("div", { class: "grid" },
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, "Fichiers à archiver"), h("div", { class: "val" }, fmtNum(p.count)), h("div", { class: "sub" }, p.human)),
      h("div", { class: "card card-accent kpi" }, h("div", { class: "lbl" }, "Référence du plan"), h("div", { class: "val mono" }, p.plan_id.slice(0, 10)), h("div", { class: "sub" }, p.confirmed ? t("confirmed") : t("not_confirmed")))),
    Object.keys(p.skipped).length ? [sectionTitle(t("plan_skipped")), tableOf([t("status"), t("files")], Object.entries(p.skipped).map(([k, v]) => h("tr", {}, h("td", {}, skipLabel(k)), h("td", { class: "num" }, fmtNum(v)))), [1])] : null,
    sectionTitle("Fichiers concernés"), rows]);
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
    tabsHost.replaceChildren(tabBar([["sources", t("s_sources"), String(S.sites.length)], ["general", t("s_general")], ["security", t("s_security")], ["connection", t("s_connection")], ["alerts", t("s_alerts")]], tab, (id) => { tab = id; draw(); }));
    ({ sources: () => settingsSources(S, body), general: () => settingsGeneral(S, body), security: () => settingsSecurity(S, body),
       connection: () => { body.replaceChildren(); safe(settingsConnection)(S, body); }, alerts: safe(() => settingsAlerts(body)) })[tab]();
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
      h("div", {}, h("div", { class: "name" }, ic("folder_open", "sm"), l.name), h("div", { class: "muted small" }, l.files != null ? fmtCount(l.files) : t("never_synced"))),
      h("div", { class: "route" }, ic("arrow_forward", "sm"), unc(S, l.path)),
      h("div", { class: "small" }, h("div", { class: "muted" }, t("retention")), h("strong", {}, retFr(l.effective_retention))),
      h("div", { class: "small" }, h("div", { class: "muted" }, t("archived")), h("strong", {}, fmtNum(l.archived || 0))))))))
    : callout("", "info", t("explorer_empty")));
}
const siteBody = (s, over = {}) => ({ url: s.url, label: s.label || null, enabled: s.enabled, folder: s.folder, retention: s.retention, shortcuts: s.shortcuts,
  libraries: s.libraries.map((l) => ({ name: l.name, retention: l.retention, exclude: l.exclude || [], folder: l.folder, only: l.only || [], opt_in: !!l.opt_in })), ...over });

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
    const folderMode = h("select", { id: "sfm" }, [["auto", t("nas_auto")], ["sub", t("nas_sub")]].map(([v, l]) => h("option", { value: v }, l)));
    const folderName = h("input", { id: "sfn", autocomplete: "off", placeholder: "…", value: cur && cur.folder ? cur.folder : "" });
    if (cur) folderMode.value = cur.folder ? "sub" : "auto";
    const subField = h("div", { class: "field" }, h("label", { for: "sfn" }, t("nas_sub_name")), folderName);
    const inherited = t("inherit") + " (" + retFr(S.defaults.retention) + ")";
    const siteRet = ageSelect({ id: "sr" }, (cur && cur.retention) || "", inherited);
    const siteShort = h("select", { id: "ss" }, [["", t("inherit") + " (" + (S.defaults.shortcuts ? t("yes") : t("no")) + ")"], ["yes", t("yes")], ["no", t("no")]].map(([v, l]) => h("option", { value: v }, l)));
    siteShort.value = !cur || cur.shortcuts === null || cur.shortcuts === undefined ? "" : cur.shortcuts ? "yes" : "no";
    const libRows = libNames.map((n) => {
      const h0 = have[n];
      const on = h("input", { type: "checkbox", checked: cur ? !!h0 : libNames.length === 1, "aria-label": n });
      const ret = ageSelect({ "aria-label": t("retention") + " " + n }, (h0 && h0.retention) || "", t("retention_inherit"));
      const main = ["documents", "documents partagés", "shared documents"].includes(n.toLowerCase());
      const fol = h("input", { value: (h0 && h0.folder) || "", autocomplete: "off", "aria-label": t("lib_folder") + " " + n, placeholder: main ? t("lib_folder_auto") : t("lib_folder_auto_named") + " " + n });
      const exc = h("textarea", { rows: "2", "aria-label": t("exclusions") + " " + n }, (h0 && h0.exclude ? h0.exclude : []).join("\n"));
      const opts = h("div", { class: "opts" }, h("div", { class: "field" }, h("label", {}, t("retention")), ret), h("div", { class: "field" }, h("label", {}, t("lib_folder")), fol),
        h("p", { class: "hint full" }, t("lib_folder_hint")), h("div", { class: "field full" }, h("label", {}, t("exclusions")), exc));
      for (const el of [ret, fol, exc]) el.addEventListener("input", () => refreshPreview());
      opts.hidden = !on.checked;
      on.addEventListener("change", () => { opts.hidden = !on.checked; refreshPreview(); });
      return { n, on, ret, fol, exc, h0, node: h("div", { class: "libpick" }, h("div", { class: "row" }, h("label", { class: "check" }, on, ic("folder_open", "sm"), h("strong", {}, n))), opts) };
    });
    const previewBox = h("div", { class: "preview" });
    const lines = (area) => area.value.split("\n").map((x) => x.trim()).filter(Boolean);
    const collect = () => ({
      url: state.found ? state.found.url : existing.url, label: label.value.trim() || null, enabled: existing ? existing.enabled : true,
      folder: folderMode.value === "auto" ? null : folderName.value.trim() || null, retention: siteRet.value || null,
      shortcuts: siteShort.value === "" ? null : siteShort.value === "yes",
      libraries: libRows.filter((r) => r.on.checked).map((r) => ({ name: r.n, retention: r.ret.value || null, folder: r.fol.value.trim() || null, exclude: lines(r.exc),
        only: (r.h0 && r.h0.only) || [], opt_in: r.h0 ? !!r.h0.opt_in : true })),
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
      h("div", { class: "field" }, h("label", { for: "sfm" }, t("nas_folder")), folderMode), subField,
      h("div", { class: "field" }, h("label", { for: "sr" }, t("site_retention")), siteRet, h("div", { class: "hint" }, t("retention_hint"))),
      h("div", { class: "field" }, h("label", { for: "ss" }, t("site_shortcuts")), siteShort, h("div", { class: "hint" }, t("shortcuts_hint"))),
      h("h3", {}, t("pick_libs")), h("p", { class: "muted small" }, t("pick_later")), ...libRows.map((r) => r.node), previewBox);
    refreshPreview();
    setButtons([{ label: t("cancel"), value: "", icon: "close" }, { label: t("save"), id: "save-site", primary: true, icon: "check", onclick: async () => {
      const b = collect();
      if (!b.libraries.length) { toast(t("pick_libs"), true); return false; }
      try { const r = await api("/settings/sites", { method: existing ? "PUT" : "POST", body: b }); toast(t("saved")); if (r.syncing) toast(t("syncing_site")); } catch (e) { toast(e.message, true); return false; }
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
  const ret = ageSelect({ id: "gr", disabled: !S.editable }, S.defaults.retention);
  const short = h("input", { type: "checkbox", id: "gsh", checked: S.defaults.shortcuts, disabled: !S.editable });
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
    await api("/settings/general", { method: "PUT", body: { retention: ret.value, shortcuts: short.checked, schedule: sched.value === "custom" ? cron.value.trim() : sched.value, nas_mode: nasMode.value, settle_minutes: Number(settle.value), scan_minutes: Number(scan.value), unc_prefix: uncIn.value.trim() } });
    toast(t("saved")); render();
  });
  host.replaceChildren(h("div", { class: "grid wide" },
    h("div", { class: "card card-accent" }, h("h3", {}, ic("timer", "sm"), t("default_retention") + " / " + t("schedule")),
      h("div", { class: "field" }, h("label", { for: "gr" }, t("default_retention")), ret, h("div", { class: "hint" }, t("retention_hint"))),
      h("div", { class: "field" }, h("label", { for: "gs" }, t("schedule")), sched), cronField),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("edit_document", "sm"), t("nas_edits_title")), h("p", { class: "muted small" }, t("nas_edits_help")),
      h("div", { class: "field" }, nasMode), h("div", { class: "field-row" }, h("div", { class: "field" }, h("label", { for: "gse" }, t("settle")), settle), h("div", { class: "field" }, h("label", { for: "gsc" }, t("scan")), scan))),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("link", "sm"), t("shortcuts_title")),
      h("div", { class: "field" }, h("div", { class: "switch-line" }, h("label", { class: "switch" }, short, h("span", {})), h("b", {}, t("shortcuts_label"))), h("div", { class: "hint" }, t("shortcuts_hint"))),
      h("div", { class: "field" }, h("label", { for: "gu" }, t("unc_prefix")), uncIn, h("div", { class: "hint" }, t("unc_hint"))))),
    S.editable ? h("p", { class: "after-grid" }, h("button", { class: "primary", id: "save-general", onclick: save }, ic("check", "sm"), t("save"))) : null);
}
function settingsSecurity(S, host) {
  const forced = S.forced_dry_run;
  const choice = (value, label, help) => {
    const input = h("input", { type: "radio", name: "mode", value, id: "m-" + value, checked: S.mode === value, disabled: !S.editable || (forced && value !== "dry-run") });
    return { input, node: h("label", { class: "mode-choice", for: "m-" + value }, input, h("span", {}, h("strong", {}, label), h("span", { class: "muted small" }, help))) };
  };
  const choices = [choice("dry-run", MODE_LABEL["dry-run"], t("mode_dry_help")), choice("copy", MODE_LABEL.copy, t("mode_copy_help")), choice("live", MODE_LABEL.live, t("mode_live_help"))];
  const method = h("select", { id: "md", disabled: !S.editable }, [["recycle_bin", t("method_bin")], ["permanent", t("method_perm")]].map(([v, l]) => h("option", { value: v }, l)));
  method.value = S.safety.deletion_method;
  const cap = h("input", { id: "mc", type: "number", min: "1", value: S.max_deletions_per_run });
  const methodField = h("div", { class: "field" }, h("label", { for: "md" }, t("method")), method, h("div", { class: "hint" }, t("method_hint")));
  const live = h("div", { class: "live-opts" }, methodField,
    h("div", { class: "field" }, h("label", { for: "mc" }, t("cap")), cap, h("div", { class: "hint" }, t("cap_hint"))));
  const picked = () => choices.find((c) => c.input.checked).input.value;
  // The cap stays visible whatever the mode, so it can be understood before going live.
  const sync = () => {
    const isLive = picked() === "live";
    methodField.hidden = !isLive;
    cap.disabled = !S.editable || !isLive;
    if (!isLive) cap.value = S.max_deletions_per_run;
    else if (!(Number(cap.value) > 0)) cap.value = 20;
  };
  for (const c of choices) c.input.addEventListener("change", sync);
  sync();
  const apply = safe(async () => {
    const mode = picked();
    const body = { mode, deletion_method: method.value, max_deletions_per_run: mode === "live" ? Number(cap.value) : S.max_deletions_per_run };
    if (mode === "live") {
      body.password = await promptDialog(t("live_title"), t("live_help") + (method.value === "permanent" ? " " + t("live_help_perm") : ""), "", "password");
      if (!body.password) return;
    }
    await api("/settings/mode", { method: "PUT", body });
    SESSION = await api("/session"); toast(t("saved")); render();
  });
  host.replaceChildren(h("div", { class: "grid wide" },
    h("div", { class: "card card-accent" }, h("h3", {}, ic("tune", "sm"), t("mode_title")),
      forced ? callout("warn", "lock", t("mode_forced")) : null,
      choices.map((c) => c.node), live, h("p", { class: "muted small" }, t("mode_restore_note")),
      h("p", { class: "after-grid" }, h("button", { class: "primary", id: "save-mode", disabled: !S.editable, onclick: apply }, ic("check", "sm"), t("mode_apply")))),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("lock", "sm"), t("storage_title")), h("p", { class: "muted small" }, t("readonly_cfg")), h("dl", { class: "facts" },
      h("dt", {}, t("cfg_root")), h("dd", {}, h("code", {}, S.archive_root)),
      h("dt", {}, t("cfg_sidecars")), h("dd", {}, S.sidecars === "hidden" ? t("sidecar_hidden") : t("sidecar_beside")),
      h("dt", {}, t("cfg_logs")), h("dd", {}, h("code", {}, S.logs_dir))))));
}

async function settingsAlerts(host) {
  host.replaceChildren();
  const N = await api("/notifications");
  if (sessionStorage.getItem("sc_settings_tab") !== "alerts") return; // onglet changé entre-temps
  const field = (id, label, input, hint) => h("div", { class: "field" }, h("label", { for: id }, label), input, hint ? h("div", { class: "hint" }, hint) : null);
  const input = (id, value, attrs) => h("input", { id, value, autocomplete: "off", ...attrs });
  const toggle = (id, checked, label, hint) => {
    const box = h("input", { type: "checkbox", id, checked, "aria-label": label });
    return { box, node: h("div", { class: "field" }, h("div", { class: "switch-line" }, h("label", { class: "switch" }, box, h("span", {})), h("b", {}, label)), hint ? h("div", { class: "hint" }, hint) : null) };
  };
  const daily = toggle("al-daily", N.daily_report, t("al_daily"), t("al_daily_hint"));
  const name = input("al-name", N.name, { maxlength: "60" });
  const time = input("al-time", N.report_time, { type: "time" });
  const E = N.email, F = N.ntfy;
  const mailOn = toggle("al-mail", E.enabled, t("al_email_on"));
  const host_ = input("al-host", E.host, { class: "mono", placeholder: "smtp.example.com" });
  const port = input("al-port", E.port, { type: "number", min: "1", max: "65535" });
  const sec = h("select", { id: "al-sec" }, [["starttls", "STARTTLS"], ["ssl", "SSL/TLS"], ["none", t("al_none")]].map(([v, l]) => h("option", { value: v }, l)));
  sec.value = E.security;
  sec.addEventListener("change", () => { if (["25", "465", "587"].includes(port.value)) port.value = { starttls: "587", ssl: "465", none: "25" }[sec.value]; });
  const user = input("al-user", E.username);
  const pw = input("al-pw", "", { type: "password", autocomplete: "new-password", placeholder: E.password_set ? t("al_kept") : "" });
  const from = input("al-from", E.sender, { type: "email" });
  const to = h("textarea", { id: "al-to", rows: "2" }, E.recipients.join("\n"));
  const ntfyOn = toggle("al-ntfy", F.enabled, t("al_ntfy_on"));
  const url = input("al-url", F.url, { class: "mono" });
  const topic = input("al-topic", F.topic, { class: "mono", maxlength: "64" });
  const token = input("al-token", "", { type: "password", autocomplete: "new-password", placeholder: F.token_set ? t("al_kept") : "" });
  const drop = h("input", { type: "checkbox", id: "al-drop" });
  const store = () => api("/notifications", { method: "PUT", body: {
    name: name.value.trim(), daily_report: daily.box.checked, report_time: time.value || "07:00",
    email: { enabled: mailOn.box.checked, host: host_.value.trim(), port: Number(port.value), security: sec.value, username: user.value.trim(),
      password: pw.value || null, sender: from.value.trim(), recipients: to.value.split(/[\s,;]+/).filter(Boolean) },
    ntfy: { enabled: ntfyOn.box.checked, url: url.value.trim(), topic: topic.value.trim(), token: drop.checked ? "" : (token.value || null) },
  } });
  const save = safe(async () => { await store(); toast(t("saved")); render(); });
  // Le test porte sur ce qui est à l'écran : on enregistre d'abord.
  const test = (channel) => safe(async () => {
    await store();
    try { await api("/notifications/test", { method: "POST", body: { channel } }); toast(t("al_test_sent")); }
    finally { await settingsAlerts(host); }
  });
  const failed = (c) => (N.errors[c] ? callout("bad", "error", h("strong", {}, t("al_last_error") + " (" + fmtDateTime(N.errors[c].at) + ")"), h("div", { class: "small" }, N.errors[c].message)) : null);
  const testButton = (c) => h("p", { class: "after-grid" }, h("button", { id: "test-" + c, onclick: test(c) }, ic("send", "sm"), t("al_test")));
  host.replaceChildren(h("div", { class: "grid wide" },
    h("div", { class: "card card-accent" }, h("h3", {}, ic("notifications", "sm"), t("al_what")), h("p", { class: "muted small" }, t("al_what_help")),
      daily.node, field("al-time", t("al_time"), time), field("al-name", t("al_name"), name, t("al_name_hint"))),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("mail", "sm"), t("al_email")), failed("email"), mailOn.node,
      h("div", { class: "field-row" }, field("al-host", t("al_host"), host_), field("al-port", t("al_port"), port)),
      field("al-sec", t("al_security"), sec), field("al-user", t("al_user"), user, t("al_user_hint")), field("al-pw", t("al_password"), pw),
      field("al-from", t("al_sender"), from), field("al-to", t("al_to"), to, t("al_to_hint")), testButton("email")),
    h("div", { class: "card card-accent" }, h("h3", {}, ic("phone_iphone", "sm"), t("al_ntfy")), failed("ntfy"), ntfyOn.node,
      field("al-url", t("al_url"), url), field("al-topic", t("al_topic"), topic, t("al_topic_hint")), field("al-token", t("al_token"), token, t("al_token_hint")),
      F.token_set ? h("label", { class: "check" }, drop, h("span", {}, t("al_token_drop"))) : null, testButton("ntfy"))),
    h("p", { class: "muted small" }, t("al_secrets")),
    h("p", { class: "after-grid" }, h("button", { class: "primary", id: "save-alerts", onclick: save }, ic("check", "sm"), t("save"))));
}

// ------------------------------------------------------------ connexion Microsoft 365
function goConnect() {
  sessionStorage.setItem("sc_settings_tab", "connection");
  if (route() === "settings") render(); else location.hash = "#/settings";
}
let ID_CHECKS = null; // résultat du dernier test, affiché jusqu'au suivant
const ID_DRAFT = { tenant: "", client: "" };
const CHECK_ICON = { ok: "check_circle", warn: "warning", fail: "error", info: "info" };
const checkList = (checks) => h("ul", { class: "checks", role: "status" }, checks.map((c) => h("li", { class: c.level }, ic(CHECK_ICON[c.level], "sm"), h("span", {}, c.text))));
const certFacts = (c) => [h("dt", {}, t("id_thumbprint")), h("dd", {}, h("code", {}, c.thumbprint)),
  h("dt", {}, t("id_expires")), h("dd", {}, fmtDate(c.expires) + " (" + (c.days_left < 0 ? t("id_expired") : c.days_left + " " + t("id_days")) + ")")];
const downloadCert = () => h("a", { class: "btn", href: "/api/identity/certificate.cer", download: "sharecellar.cer" }, ic("download", "sm"), t("id_download"));
const idCard = (title, ...kids) => h("div", { class: "card card-accent" }, h("h3", {}, title), ...kids);
const entraCheck = () => callout("", "verified_user", t("id_entra_check"));

async function settingsConnection(S, host) {
  const I = await api("/identity");
  if (sessionStorage.getItem("sc_settings_tab") !== "connection") return; // onglet changé entre-temps
  const redraw = () => safe(settingsConnection)(S, host);
  // Toute écriture redemande le mot de passe ; false si la personne renonce.
  const confirmed = async (path, extra = {}) => {
    const password = await promptDialog(t("id_password_title"), t("id_password_help"), "", "password");
    if (!password) return false;
    return api("/identity/" + path, { method: "POST", body: { password, ...extra } });
  };
  const generate = safe(async () => { if (await confirmed("certificate")) redraw(); });
  const activated = async (r, message) => {
    ID_CHECKS = r.checks; SESSION = await api("/session"); toast(t(message)); render();
  };
  const test = safe(async () => { ID_CHECKS = (await api("/identity/test", { method: "POST" })).checks; redraw(); });
  const facts = (...extra) => h("dl", { class: "facts" },
    h("dt", {}, t("id_tenant")), h("dd", {}, h("code", {}, I.tenant_id)),
    h("dt", {}, t("id_client")), h("dd", {}, h("code", {}, I.client_id)),
    I.certificate ? certFacts(I.certificate) : [h("dt", {}, t("id_auth")), h("dd", {}, t("id_auth_" + I.auth_type))], ...extra);
  const connectedCard = (note) => idCard(t("id_title"),
    callout("ok", "check_circle", h("strong", {}, t("id_connected")), S.sites.length ? null : " " + t("id_next_site")),
    facts(), h("p", { class: "muted small" }, note),
    h("p", { class: "after-grid" }, h("button", { id: "id-test", onclick: test }, ic("network_check", "sm"), t("id_test"))),
    ID_CHECKS ? checkList(ID_CHECKS) : null);

  if (I.source === "config") return host.replaceChildren(h("div", { class: "stack" }, connectedCard(t("id_from_file"))));

  if (I.configured) {
    const apply = safe(async () => { const r = await confirmed("renew"); if (r) await activated(r, "id_renewed"); });
    const drop = safe(async () => { await api("/identity/certificate", { method: "DELETE" }); redraw(); });
    const renewal = I.pending
      ? [h("dl", { class: "facts" }, certFacts(I.pending)), entraCheck(),
         h("div", { class: "row" }, downloadCert(), h("button", { class: "primary", id: "id-renew", onclick: apply }, ic("check", "sm"), t("id_renew_apply")),
           h("button", { onclick: drop }, ic("close", "sm"), t("id_renew_drop")))]
      : [h("button", { id: "id-renew-start", onclick: generate }, ic("autorenew", "sm"), t("id_renew_start"))];
    return host.replaceChildren(h("div", { class: "stack" }, connectedCard(t("id_locked")),
      idCard(t("id_renew"), h("p", { class: "muted small" }, t("id_renew_help")), ...renewal)));
  }

  const input = (id, key) => h("input", { id, class: "mono", autocomplete: "off", spellcheck: "false", value: ID_DRAFT[key], placeholder: "00000000-0000-0000-0000-000000000000",
    oninput: (e) => { ID_DRAFT[key] = e.target.value; } });
  const tenant = input("id-tenant", "tenant"), client = input("id-client", "client");
  const error = h("div", { role: "alert" });
  const connect = async () => {
    error.replaceChildren();
    try {
      const r = await confirmed("connect", { tenant_id: tenant.value.trim(), client_id: client.value.trim() });
      if (r) await activated(r, "id_done");
    } catch (e) { if (e.message !== "auth") error.replaceChildren(callout("bad", "error", e.message)); }
  };
  host.replaceChildren(h("div", { class: "stack" },
    idCard(t("id_step_cert"), h("p", { class: "muted small" }, t("id_cert_help")),
      I.pending ? [h("dl", { class: "facts" }, certFacts(I.pending)),
        h("div", { class: "row after-grid" }, downloadCert(), h("button", { onclick: generate }, ic("autorenew", "sm"), t("id_regenerate")))]
        : h("button", { class: "primary", id: "id-generate", onclick: generate }, ic("key", "sm"), t("id_generate"))),
    idCard(t("id_step_entra"), h("ol", { class: "howto" }, ["id_entra_1", "id_entra_2", "id_entra_3", "id_entra_4"].map((k) => h("li", {}, t(k)))),
      entraCheck(), h("p", { class: "muted small" }, t("id_script"))),
    idCard(t("id_step_ids"),
      h("div", { class: "field" }, h("label", { for: "id-tenant" }, t("id_tenant")), tenant),
      h("div", { class: "field" }, h("label", { for: "id-client" }, t("id_client")), client),
      h("p", { class: "muted small" }, I.pending ? t("id_connect_help") : t("id_need_cert")), error,
      h("button", { class: "primary", id: "id-connect", disabled: !I.pending, onclick: connect }, ic("link", "sm"), t("id_connect")))));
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
  render();
}
window.addEventListener("hashchange", render);
boot();
