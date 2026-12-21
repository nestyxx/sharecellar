# User guide — the ShareCellar web interface

*For people using the interface at the customer's site. Version française : [Guide utilisateur](Guide-Utilisateur).*

## 1. What it does

SharePoint keeps your working documents. Files that **nobody has modified for several years** (3 by default) are moved automatically, overnight, to your company's storage server (the NAS). SharePoint keeps a small **shortcut** with the same name followed by "(archivé)". The interface lets you stay in control: "never archive this folder", find an archived file, put it back in SharePoint.

## 2. Signing in

Open the address your IT provider gave you (e.g. `http://nas-client:8080`) from a computer **on the company network or VPN**. There is **no default account**: ask your administrator to create yours (12+ characters password). The interface is not reachable from the Internet, by design. Top right: language, password change (click your name), sign out.

## 3. Mode banner

**DRY-RUN** (green): simulation, nothing is copied or deleted · **COPY** (orange): files copied and verified to the NAS, SharePoint untouched · **LIVE** (red): verified files are deleted from SharePoint and replaced by a shortcut.

## 4. Explorer

Choose a library and expand folders with ▸. Status: **active** (recently modified; the arrow shows when it becomes archivable) · **archivable** (old enough, will go at the next night run unless excluded) · **pinned** (never archived; inherited by sub-folders) · **archived** (already on the NAS, only the shortcut remains). Folders show how many old files they hold.

## 5. Actions (right-click or ⋯)

**Never archive** (and **Remove pin**) · **Custom retention…** for folders (`10y`, `18m`, `90d`; overrides the default) · **Archive now** for files · **Restore** for archived files (hash-verified, shortcut removed) · **Open in SharePoint**. Actions are queued; results show in *Overview → Requested actions*.

## 6. Finding and opening an archived file

In SharePoint, search the name and double-click `Name (archivé).url`: the file opens from the NAS — **on Windows PCs on the company network/VPN only** (not browser-only, Teams, Mac or phone). In ShareCellar: **Catalog**, search by name or path, **Restore** to put it back. Archived content is no longer found by SharePoint search or Copilot.

## 7. Other pages

**Overview** (archived files, space freed, estimated saving, next run, recent runs) · **Journal** (permanent trace; *Verify integrity* proves it was not altered) · **Rules** (your pins and retentions, YAML export) · **Plan & authorization** (what would be archived; deletions in SharePoint stay blocked until an administrator authorizes them, with a password) · **Emergency stop** (halts everything immediately; lift it to resume).

## 8. Good practice

Pin working folders and anything under a legal retention obligation **before** LIVE mode. Do not rename or move the `(archivé).url` shortcuts. For a failed file: Catalog → filter *failed* → **Retry**, or contact your IT provider with the run number.
