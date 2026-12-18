from datetime import datetime
from decimal import Decimal
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid")


def location(uri: str) -> tuple[str, str]:
    parts = urlsplit(uri)
    key = parts.path.removeprefix("/")
    if (
        parts.scheme not in {"s3", "s3a", "s3n"}
        or not parts.netloc or not key or parts.query or parts.fragment
        or any(char in parts.netloc for char in ":@")
    ):
        raise ValueError("Expected an explicit S3 bucket and key")
    return parts.netloc, key


def canonical_uri(uri: str) -> str:
    bucket, key = location(uri)
    return f"s3://{bucket}/{key}"


class Scope(Model):
    bucket: str = Field(pattern=r"^[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]$")
    prefix: str = Field(min_length=1, max_length=900)

    @field_validator("prefix")
    @classmethod
    def normalize_prefix(cls, value: str) -> str:
        if value.startswith("/") or any(c in value for c in "\r\n*?"):
            raise ValueError("Use a literal non-root bucket prefix")
        return value.rstrip("/") + "/"


class Version(Model):
    key: str = Field(min_length=1, max_length=1024)
    version: str = Field(min_length=1, max_length=1024)
    bytes: int = Field(ge=0, le=5 * 1024**4)
    latest: bool
    marker: bool = False
    storage_class: str = Field(default="STANDARD", max_length=64)
    modified: datetime


class Inventory(Model):
    scope: Scope
    versions: list[Version] = Field(max_length=200_000)
    coverage: Literal["complete", "permission_denied", "incomplete"] = "incomplete"
    captured_at: datetime
    versioning: Literal["Enabled", "Suspended", "Unversioned", "Unknown"] = "Unknown"

    @model_validator(mode="after")
    def check_versions(self):
        seen = set()
        latest = set()
        for item in self.versions:
            identity = (item.key, item.version)
            if not item.key.startswith(self.scope.prefix) or identity in seen:
                raise ValueError("Inventory contains an out-of-scope or duplicate version")
            if item.latest and item.key in latest:
                raise ValueError("Inventory contains conflicting latest-version markers")
            if item.marker and item.bytes:
                raise ValueError("Delete markers must have zero bytes")
            if item.modified.utcoffset() is None:
                raise ValueError("Object version timestamps must include a timezone")
            if self.captured_at.utcoffset() is not None and item.modified > self.captured_at:
                raise ValueError("Object version timestamp is later than the inventory capture")
            seen.add(identity)
            if item.latest:
                latest.add(item.key)
        if self.captured_at.utcoffset() is None:
            raise ValueError("Capture timestamp must include a timezone")
        if self.coverage == "complete" and {key for key, _ in seen} != latest:
            raise ValueError("A complete inventory must identify the latest version of each key")
        return self


class AnalysisOptions(Model):
    rates: dict[str, Decimal] = Field(default_factory=lambda: {"STANDARD": Decimal("0.023")}, max_length=32)
    rate_unit: Literal["GiB", "GB"] = "GiB"
    minimum_age_hours: int = Field(default=24, ge=0, le=8760)
    lifecycle_pending: bool = False

    @field_validator("rates")
    @classmethod
    def valid_rates(cls, rates):
        if any(not r.is_finite() or r < 0 or r > 100 for r in rates.values()):
            raise ValueError("Rates must be between 0 and 100 USD per GB-month")
        return rates
