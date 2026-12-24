"""YAML configuration, validated with pydantic, with readable error messages."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import unquote, urlparse

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .util import Retention, folder_name


class ConfigError(Exception):
    """Raised with a human-friendly message when the configuration is invalid."""


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _check_duration(v: str | None) -> str | None:
    if v is None:
        return v
    Retention.parse(v)
    return str(v).strip().lower()


class AuthConfig(_Base):
    type: Literal["certificate", "secret"] = "certificate"
    cert_path: str | None = None  # public certificate (PEM)
    key_path: str | None = None  # private key (PEM)
    client_secret_file: str | None = None  # preferred over an inline secret
    client_secret_env: str | None = None  # name of an environment variable

    @model_validator(mode="after")
    def _check(self) -> AuthConfig:
        if self.type == "certificate" and not (self.cert_path and self.key_path):
            raise ValueError("auth.type « certificate » exige cert_path et key_path")
        if self.type == "secret" and not (self.client_secret_file or self.client_secret_env):
            raise ValueError(
                "auth.type « secret » exige client_secret_file ou client_secret_env "
                "(les secrets ne sont jamais lus dans le YAML lui-même)"
            )
        return self


RESERVED_TOP = {"logs", ".sharecellar"}  # folders ShareCellar owns at the root of the archive
# A site's default library goes straight into the site folder; any other one gets its own sub-folder.
DEFAULT_LIBRARIES = {"documents", "documents partagés", "shared documents"}


class DestinationConfig(_Base):
    root: str = "/archive"
    unc_prefix: str = ""  # shown in shortcuts, e.g. \\NAS\Archives
    max_path_length: int = Field(240, ge=100, le=4000)
    # Where each file's small description (origin, hash, versions, permissions) is kept:
    #   hidden: in <root>/.sharecellar/metadata/, so the archive tree is exactly the SharePoint tree;
    #   beside: next to each file as <name>.scmeta.json (self-describing when a folder is copied away).
    sidecars: Literal["hidden", "beside"] = "hidden"


class DefaultsConfig(_Base):
    retention: str = "3y"
    mode: Literal["dry-run", "copy", "live"] = "dry-run"
    max_deletions_per_run: int = Field(200, ge=0)
    schedule: str = "0 2 * * *"
    min_size_bytes: int = Field(0, ge=0)
    max_file_size_gb: int = Field(250, ge=1)

    @field_validator("retention")
    @classmethod
    def _v_ret(cls, v: str | None) -> str | None:
        return _check_duration(v)


class SafetyConfig(_Base):
    kill_switch_file: str = "/data/STOP"
    error_rate_threshold: float = Field(0.2, gt=0, le=1)
    error_rate_min_samples: int = Field(10, ge=1)
    # "permanent": POST permanentDelete (frees quota immediately).
    # "recycle_bin": plain DELETE (recoverable ~93 days, still counts against quota).
    deletion_method: Literal["permanent", "recycle_bin"] = "recycle_bin"
    # What to do when a Purview retention label cannot be read for a candidate.
    on_label_unreadable: Literal["skip", "ignore"] = "skip"
    # Extra gate: live deletions are refused unless this is explicitly true.
    allow_deletions: bool = False


class LimitsConfig(_Base):
    download_chunk_mb: int = Field(16, ge=1, le=256)
    max_retries: int = Field(6, ge=0, le=20)
    request_timeout_s: int = Field(120, ge=5)


class StubConfig(_Base):
    # false: nothing is left in SharePoint; archived files are found on the NAS or in the web UI.
    enabled: bool = True
    type: Literal["url", "txt"] = "url"
    suffix: str = " (archivé).url"

    @field_validator("suffix")
    @classmethod
    def _suffix(cls, v: str) -> str:
        if not v or "/" in v or "\\" in v:
            raise ValueError("stub.suffix doit être un suffixe de nom de fichier non vide")
        return v


class NasEditsConfig(_Base):
    """What happens when people work directly on an archived file on the NAS."""

    # manual: the file is flagged "modified on the NAS"; someone pushes it back from the web UI.
    # auto:   once the file has been left alone for ``settle_minutes`` it is pushed back to
    #         SharePoint by itself (it is active again, so it belongs in SharePoint).
    mode: Literal["manual", "auto"] = "manual"
    settle_minutes: int = Field(30, ge=1, le=10080)
    scan_minutes: int = Field(15, ge=1, le=1440)


def _check_folder(v: str | None) -> str | None:
    """A folder on the NAS, relative to ``destination.root``: no drive, no '..', no odd characters."""
    if v is None:
        return None
    parts = [p.strip() for p in str(v).replace("\\", "/").split("/") if p.strip()]
    for p in parts:
        if p in {".", ".."} or any(c in p for c in '<>:"|?*') or p.endswith("."):
            raise ValueError(f"nom de dossier invalide : {p!r}")
    if parts and parts[0].lower() in RESERVED_TOP:
        raise ValueError(f"{parts[0]!r} est réservé par ShareCellar (journaux, fichiers internes)")
    return "/".join(parts)


def within(path: str, folders: list[str]) -> bool:
    """True when ``path`` is one of ``folders`` or lies inside one (SharePoint ignores case)."""
    p = path.strip("/").casefold()
    return any(p == f or p.startswith(f + "/") for f in (x.casefold() for x in folders))


class LibraryConfig(_Base):
    name: str
    retention: str | None = None
    exclude: list[str] = Field(default_factory=list)
    # Folder (under the site's folder) receiving this library. Default: the site folder itself for the
    # default library ("Documents"), a sub-folder named after the library for any other one. The path
    # depends only on this library, never on how many are configured.
    folder: str | None = None
    # Only these SharePoint folders are archived (empty: the whole library). A limit, never an
    # addition: retention, pins and exclusions still apply inside them.
    only: list[str] = Field(default_factory=list)
    opt_in: bool = False  # true: nothing is archived until chosen (web explorer, or ``only``)

    @field_validator("folder")
    @classmethod
    def _v_folder(cls, v: str | None) -> str | None:
        return _check_folder(v)

    @field_validator("only")
    @classmethod
    def _v_only(cls, v: list[str]) -> list[str]:
        paths = (str(x).replace("\\", "/").split("/") for x in v)
        cleaned = ("/".join(p.strip() for p in parts if p.strip()) for parts in paths)
        return [x for x in dict.fromkeys(cleaned) if x]

    @field_validator("retention")
    @classmethod
    def _v_ret(cls, v: str | None) -> str | None:
        return _check_duration(v)


class SiteConfig(_Base):
    url: str
    libraries: Annotated[list[LibraryConfig], Field(min_length=1)]
    retention: str | None = None
    label: str | None = None  # display name in the UI (default: the site's own name)
    enabled: bool = True  # false: kept in the config but neither synced nor archived
    # Folder of this site on the NAS (under destination.root). Always a folder of its own: by default
    # the last part of the site address (/sites/Compta -> "Compta"). An empty value means default.
    folder: str | None = None
    shortcuts: bool | None = None  # leave a shortcut in SharePoint (default: stub.enabled)

    @field_validator("folder")
    @classmethod
    def _v_folder(cls, v: str | None) -> str | None:
        return _check_folder(v) or None

    @field_validator("retention")
    @classmethod
    def _v_ret(cls, v: str | None) -> str | None:
        return _check_duration(v)

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        u = urlparse(v)
        if u.scheme != "https" or not u.netloc or not u.path.strip("/"):
            raise ValueError(
                "l'adresse du site doit ressembler à https://<société>.sharepoint.com/sites/<nom>"
            )
        return v.rstrip("/")


class WebConfig(_Base):
    enabled: bool = True
    host: str = "0.0.0.0"  # noqa: S104 - container; restricted by allowed_networks
    port: int = Field(8080, ge=1, le=65535)
    language: str = (
        "fr"  # obsolète : l'interface et les journaux sont uniquement en français (ignoré)
    )
    session_hours: int = Field(12, ge=1, le=720)
    # Requests from outside these networks get a 403 (LAN only by default).
    allowed_networks: list[str] = Field(
        default_factory=lambda: [
            "127.0.0.0/8",
            "10.0.0.0/8",
            "172.16.0.0/12",
            "192.168.0.0/16",
            "::1/128",
            "fc00::/7",
            "fe80::/10",
        ]
    )
    secure_cookies: bool = False  # set true when served over HTTPS


class AppConfig(_Base):
    # All three, or none: with none, the connection is set up from the web assistant (identity.py).
    tenant_id: str | None = None
    client_id: str | None = None
    auth: AuthConfig | None = None
    graph_base_url: str = "https://graph.microsoft.com/v1.0"
    authority_host: str = "https://login.microsoftonline.com"
    data_dir: str = "/data"
    journal_dir: str = ""  # default: <destination.root>/logs (next to the archive)
    destination: DestinationConfig = Field(default_factory=DestinationConfig)
    defaults: DefaultsConfig = Field(default_factory=DefaultsConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    stub: StubConfig = Field(default_factory=StubConfig)
    nas_edits: NasEditsConfig = Field(default_factory=NasEditsConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    sites: list[SiteConfig] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_identity(self) -> AppConfig:
        given = [self.tenant_id, self.client_id, self.auth]
        if any(given) and not all(given):
            raise ValueError(
                "tenant_id, client_id et auth vont ensemble : donnez les trois, ou aucun des trois "
                "(la connexion se règle alors dans l'interface web)"
            )
        return self

    @property
    def configured(self) -> bool:
        """True once the connection to Microsoft 365 is known."""
        return self.auth is not None

    @model_validator(mode="after")
    def _check_layout(self) -> AppConfig:
        """Two libraries must never be merged into the same NAS folder."""
        seen: list[tuple[tuple[str, ...], int, str, str]] = []
        for i, site in enumerate(self.sites):
            for lib in site.libraries:
                parts = tuple(p.lower() for p in self.archive_parts(site, lib))
                seen.append((parts, i, lib.name.lower(), f"{site.url} / {lib.name}"))
        for n, (a, site_a, lib_a, na) in enumerate(seen):
            for b, site_b, lib_b, nb in seen[n + 1 :]:
                if a != b and site_a == site_b:
                    outer, inner_lib = (a, lib_a) if len(a) < len(b) else (b, lib_b)
                    other = b if outer == a else a
                    # "Documents" holding the sub-folders of the site's other libraries is the normal layout
                    if other[: len(outer)] == outer and inner_lib in DEFAULT_LIBRARIES:
                        continue
                if a[: len(b)] == b or b[: len(a)] == a:
                    raise ValueError(
                        f"{na} et {nb} seraient écrits dans le même dossier du NAS (/{'/'.join(a)}) ; "
                        "donnez à chaque site/bibliothèque son propre « folder »"
                    )
        return self

    # --------------------------------------------------------- derived helpers
    def archive_parts(self, site: SiteConfig, lib: LibraryConfig) -> list[str]:
        """Folder (relative to destination.root) that receives this library's files.

        Every site has its own folder, and the path never depends on how many sites or libraries are
        configured: adding one later never changes where the others write.
        """
        if site.folder:
            base = [p for p in site.folder.split("/") if p]
        else:
            name = folder_name(unquote(site.url.rstrip("/").rsplit("/", 1)[-1]))
            base = [f"{name} (SharePoint)" if name.lower() in RESERVED_TOP else name]
        if lib.folder is not None:
            sub = [p for p in lib.folder.split("/") if p]
        elif lib.name.lower() in DEFAULT_LIBRARIES:
            sub = []
        else:
            sub = [folder_name(lib.name)]
        return [*base, *sub]

    @property
    def journal_path(self) -> str:
        """Where the permanent journal lives: with the archive, so it is backed up and kept with it."""
        if self.journal_dir:
            return self.journal_dir
        if self.destination.root:
            return str(Path(self.destination.root) / "logs")
        return str(Path(self.data_dir) / "audit")

    @property
    def effective_mode(self) -> str:
        """``dry-run`` unless live mode is requested AND not overridden by the environment."""
        return "dry-run" if self.forced_dry_run else self.defaults.mode

    @property
    def forced_dry_run(self) -> bool:
        """The container imposes dry-run: nothing chosen elsewhere can lift it."""
        return os.environ.get("SHARECELLAR_FORCE_DRY_RUN", "").lower() in {"1", "true", "yes"}

    @property
    def deletions_allowed(self) -> bool:
        """SharePoint is only ever written to in ``live`` mode with the explicit safety gate."""
        return self.effective_mode == "live" and self.safety.allow_deletions

    @property
    def copies_allowed(self) -> bool:
        """``copy`` = pilot mode: copy + verify to the NAS, never touch SharePoint."""
        return self.effective_mode in {"copy", "live"}

    def shortcuts_for(self, site: SiteConfig) -> bool:
        return self.stub.enabled if site.shortcuts is None else site.shortcuts

    def retention_for(self, site: SiteConfig, library: LibraryConfig) -> Retention:
        return Retention.parse(library.retention or site.retention or self.defaults.retention)

    def find_library(self, site_url: str, library: str) -> tuple[SiteConfig, LibraryConfig] | None:
        for s in self.sites:
            if s.url.rstrip("/").lower() == site_url.rstrip("/").lower():
                for lib in s.libraries:
                    if lib.name.lower() == library.lower():
                        return s, lib
        return None

    def read_client_secret(self) -> str:
        a = self.auth
        if a is None:
            raise ConfigError("aucun secret client configuré")
        if a.client_secret_file:
            return Path(a.client_secret_file).read_text(encoding="utf-8").strip()
        if a.client_secret_env:
            v = os.environ.get(a.client_secret_env)
            if not v:
                raise ConfigError(
                    f"la variable d'environnement {a.client_secret_env} est vide ou absente"
                )
            return v
        raise ConfigError("aucun secret client configuré")


def _format_errors(exc: ValidationError, source: str) -> str:
    lines = [f"Configuration invalide ({source}) :"]
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "(racine)"
        msg = err["msg"].removeprefix("Value error, ")
        lines.append(f"  - {loc}: {msg}")
    return "\n".join(lines)


SETTINGS_FILE = "settings.yaml"
# What the web UI may manage (mode and deletion gates included, behind the password). Everything else
# (tenant, certificate, paths, web access) stays in config.yaml, mounted read-only on the NAS; a
# config.yaml without any connection lets the assistant set one up, once (identity.py).
# SHARECELLAR_FORCE_DRY_RUN and the kill switch file override whatever is chosen here.
MANAGED_KEYS: dict[str, set[str] | None] = {
    "sites": None,  # the whole list
    "defaults": {"retention", "schedule", "mode", "max_deletions_per_run"},
    "safety": {"allow_deletions", "deletion_method"},
    "nas_edits": {"mode", "settle_minutes", "scan_minutes"},
    "destination": {"unc_prefix"},
    "stub": {"enabled"},
}


def settings_path(data_dir: str | os.PathLike[str]) -> Path:
    return Path(data_dir) / SETTINGS_FILE


def read_settings(data_dir: str | os.PathLike[str]) -> dict:
    p = settings_path(data_dir)
    if not p.is_file():
        return {}
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{p} n'est pas un YAML valide : {exc}") from exc
    return raw if isinstance(raw, dict) else {}


def merge_settings(base: dict, overlay: dict) -> dict:
    """``base`` (config.yaml) overlaid with the web-managed settings (only the managed keys)."""
    out = {k: (dict(v) if isinstance(v, dict) else v) for k, v in base.items()}
    for key, allowed in MANAGED_KEYS.items():
        if key not in overlay:
            continue
        if allowed is None:
            out[key] = overlay[key]
        elif isinstance(overlay[key], dict):
            section = dict(out.get(key) or {})
            section.update({k: v for k, v in overlay[key].items() if k in allowed})
            out[key] = section
    return out


def effective_raw(base: dict, overlay: dict) -> dict:
    """What the application really runs on: config.yaml, then the web settings, then the connection
    set up from the web when config.yaml names none."""
    from .identity import with_stored_identity

    return with_stored_identity(merge_settings(base, overlay))


def write_settings(data_dir: str | os.PathLike[str], settings: dict) -> None:
    p = settings_path(data_dir)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.with_name(p.name + ".bak").write_bytes(p.read_bytes())
    header = (
        "# Réglages gérés depuis l'interface web (page Paramètres). Ils complètent config.yaml :\n"
        "# les sites, la rétention et le mode d'ici remplacent ceux de config.yaml. Peut être édité à la main.\n"
    )
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(
        header + yaml.safe_dump(settings, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    os.replace(tmp, p)


def load_raw(path: str | os.PathLike[str]) -> dict:
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"fichier de configuration introuvable : {p}")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{p} n'est pas un YAML valide : {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{p} : le premier niveau doit être une liste de clés")
    return raw


def build_config(raw: dict, source: str) -> AppConfig:
    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(_format_errors(exc, source)) from exc


def load_config(path: str | os.PathLike[str]) -> AppConfig:
    raw = load_raw(path)
    overlay = read_settings(raw.get("data_dir") or "/data")
    return build_config(effective_raw(raw, overlay), str(path))
