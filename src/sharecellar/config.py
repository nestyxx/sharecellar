"""YAML configuration, validated with pydantic, with readable error messages."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from .util import Retention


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
            raise ValueError("auth.type 'certificate' requires cert_path and key_path")
        if self.type == "secret" and not (self.client_secret_file or self.client_secret_env):
            raise ValueError(
                "auth.type 'secret' requires client_secret_file or client_secret_env "
                "(secrets are never read from the YAML itself)"
            )
        return self


class DestinationConfig(_Base):
    root: str = "/archive"
    unc_prefix: str = ""  # shown in shortcuts, e.g. \\NAS\Archives
    max_path_length: int = Field(240, ge=100, le=4000)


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
    type: Literal["url", "txt"] = "url"
    suffix: str = " (archivé).url"

    @field_validator("suffix")
    @classmethod
    def _suffix(cls, v: str) -> str:
        if not v or "/" in v or "\\" in v:
            raise ValueError("stub.suffix must be a non-empty file-name suffix")
        return v


class NasEditsConfig(_Base):
    """What happens when people work directly on an archived file on the NAS."""

    # manual: the file is flagged "modified on the NAS"; someone pushes it back from the web UI.
    # auto:   once the file has been left alone for ``settle_minutes`` it is pushed back to
    #         SharePoint by itself (it is active again, so it belongs in SharePoint).
    mode: Literal["manual", "auto"] = "manual"
    settle_minutes: int = Field(30, ge=1, le=10080)
    scan_minutes: int = Field(15, ge=1, le=1440)


class LibraryConfig(_Base):
    name: str
    retention: str | None = None
    exclude: list[str] = Field(default_factory=list)

    @field_validator("retention")
    @classmethod
    def _v_ret(cls, v: str | None) -> str | None:
        return _check_duration(v)


class SiteConfig(_Base):
    url: str
    libraries: Annotated[list[LibraryConfig], Field(min_length=1)]
    retention: str | None = None

    @field_validator("retention")
    @classmethod
    def _v_ret(cls, v: str | None) -> str | None:
        return _check_duration(v)

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        u = urlparse(v)
        if u.scheme != "https" or not u.netloc or not u.path.strip("/"):
            raise ValueError("site url must look like https://<tenant>.sharepoint.com/sites/<name>")
        return v.rstrip("/")


class WebConfig(_Base):
    enabled: bool = True
    host: str = "0.0.0.0"  # noqa: S104 - container; restricted by allowed_networks
    port: int = Field(8080, ge=1, le=65535)
    language: Literal["fr", "en"] = "fr"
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
    tenant_id: str
    client_id: str
    auth: AuthConfig
    graph_base_url: str = "https://graph.microsoft.com/v1.0"
    authority_host: str = "https://login.microsoftonline.com"
    data_dir: str = "/data"
    journal_dir: str = ""  # default: <destination.root>/_ShareCellar/journal (next to the archive)
    destination: DestinationConfig = Field(default_factory=DestinationConfig)
    defaults: DefaultsConfig = Field(default_factory=DefaultsConfig)
    safety: SafetyConfig = Field(default_factory=SafetyConfig)
    limits: LimitsConfig = Field(default_factory=LimitsConfig)
    stub: StubConfig = Field(default_factory=StubConfig)
    nas_edits: NasEditsConfig = Field(default_factory=NasEditsConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    sites: list[SiteConfig] = Field(default_factory=list)

    # --------------------------------------------------------- derived helpers
    @property
    def journal_path(self) -> str:
        """Where the permanent journal lives: with the archive, so it is backed up and kept with it."""
        if self.journal_dir:
            return self.journal_dir
        if self.destination.root:
            return str(Path(self.destination.root) / "_ShareCellar" / "journal")
        return str(Path(self.data_dir) / "audit")

    @property
    def effective_mode(self) -> str:
        """``dry-run`` unless live mode is requested AND not overridden by the environment."""
        if os.environ.get("SHARECELLAR_FORCE_DRY_RUN", "").lower() in {"1", "true", "yes"}:
            return "dry-run"
        return self.defaults.mode

    @property
    def deletions_allowed(self) -> bool:
        """SharePoint is only ever written to in ``live`` mode with the explicit safety gate."""
        return self.effective_mode == "live" and self.safety.allow_deletions

    @property
    def copies_allowed(self) -> bool:
        """``copy`` = pilot mode: copy + verify to the NAS, never touch SharePoint."""
        return self.effective_mode in {"copy", "live"}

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
        if a.client_secret_file:
            return Path(a.client_secret_file).read_text(encoding="utf-8").strip()
        if a.client_secret_env:
            v = os.environ.get(a.client_secret_env)
            if not v:
                raise ConfigError(f"environment variable {a.client_secret_env} is empty or unset")
            return v
        raise ConfigError("no client secret configured")


def _format_errors(exc: ValidationError, source: str) -> str:
    lines = [f"Invalid configuration in {source}:"]
    for err in exc.errors():
        loc = ".".join(str(p) for p in err["loc"]) or "(root)"
        msg = err["msg"].removeprefix("Value error, ")
        lines.append(f"  - {loc}: {msg}")
    return "\n".join(lines)


def load_config(path: str | os.PathLike[str]) -> AppConfig:
    p = Path(path)
    if not p.is_file():
        raise ConfigError(f"configuration file not found: {p}")
    try:
        raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"{p} is not valid YAML: {exc}") from exc
    if not isinstance(raw, dict):
        raise ConfigError(f"{p}: the top level must be a mapping")
    try:
        return AppConfig.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(_format_errors(exc, str(p))) from exc
