import gzip
import hashlib
import io
import json
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath

from pydantic import Field

from .model import Inventory, Model, canonical_uri

MAX_UPLOAD = 32 * 1024**2
MAX_EXPANDED = 128 * 1024**2
MAX_MEMBER = 32 * 1024**2
MAX_MEMBERS = 2048
MAX_TABLES = 500


class BundleError(ValueError):
    pass


class Root(Model):
    catalog: str = Field(min_length=1, max_length=150)
    namespace: str = Field(min_length=1, max_length=150)
    table: str = Field(min_length=1, max_length=150)
    metadata: str
    baseline: bool = False

    @classmethod
    def from_location(cls, value, catalog, position, baseline=False):
        qualified, delimiter, uri = value.partition("=")
        if not delimiter or not uri.startswith(("s3://", "s3a://", "s3n://")):
            return cls(catalog=catalog, namespace="default", table=f"table-{position}",
                       metadata=canonical_uri(value), baseline=baseline)
        namespace, separator, table = qualified.rpartition(".")
        return cls(catalog=catalog, namespace=namespace if separator else "default", table=table,
                   metadata=canonical_uri(uri), baseline=baseline)


class Selection(Model):
    table: str | None = Field(default=None, max_length=150)
    partition: dict[str, str] = Field(default_factory=dict, max_length=16)
    day_field: str | None = Field(default=None, max_length=100)
    before: date | None = None


class BundleIndex(Model):
    format_version: int = Field(default=1, ge=1, le=1)
    roots: list[Root] = Field(max_length=MAX_TABLES)
    resources: dict[str, str] = Field(default_factory=dict, max_length=MAX_MEMBERS - 2)
    ownership_complete: bool = False
    observations_stable: bool = False
    selector: str = Field(default="Explicit baseline candidates", max_length=250)
    targets: list[str] = Field(default_factory=list, max_length=50_000)
    selection: Selection | None = None
    source: str = Field(default="Offline metadata bundle", max_length=100)


@dataclass(frozen=True)
class Bundle:
    index: BundleIndex
    inventory: Inventory
    resources: dict[str, bytes]
    digest: str

    def load(self, uri: str) -> bytes:
        key = canonical_uri(uri)
        if key not in self.resources:
            raise BundleError("Missing metadata or manifest in bundle")
        return self.resources[key]


def read_bundle(data: bytes) -> Bundle:
    if len(data) > MAX_UPLOAD:
        raise BundleError("Bundle exceeds compressed upload limit")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            if (
                len(files) > MAX_MEMBERS
                or sum(entry.file_size for entry in files) > MAX_EXPANDED
                or len({entry.filename for entry in files}) != len(files)
            ):
                raise BundleError("Invalid ZIP size or repeated members")
            for entry in files:
                name = PurePosixPath(entry.filename)
                if (
                    name.is_absolute() or ".." in name.parts or "\\" in entry.filename
                    or entry.is_dir() or entry.file_size > MAX_MEMBER
                ):
                    raise BundleError("Invalid metadata bundle entry")
            index = BundleIndex.model_validate_json(archive.read("bundle.json"))
            inventory = Inventory.model_validate_json(archive.read("inventory.json"))
            expected = {"bundle.json", "inventory.json", *index.resources.values()}
            if expected != set(archive.namelist()):
                raise BundleError("Unexpected archive contents")
            resources = {}
            for uri, name in index.resources.items():
                normalized = canonical_uri(uri)
                if normalized in resources or not name.startswith("metadata/"):
                    raise BundleError("Duplicate or invalid metadata location")
                raw = archive.read(name)
                suffix = normalized.lower()
                if suffix.endswith(".avro") and not raw.startswith(b"Obj\x01"):
                    raise BundleError("Expected an Avro object container")
                if not suffix.endswith((".avro", ".json", ".json.gz", ".gz.metadata.json")):
                    raise BundleError("Only Iceberg metadata files are accepted")
                if not suffix.endswith(".avro"):
                    metadata_json(raw)
                resources[normalized] = raw
            return Bundle(index, inventory, resources, hashlib.sha256(data).hexdigest())
    except (zipfile.BadZipFile, KeyError, RuntimeError, OSError) as error:
        raise BundleError("Corrupt or unsupported metadata bundle") from error


def metadata_json(raw: bytes) -> dict:
    if raw.startswith(b"\x1f\x8b"):
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as compressed:
            raw = compressed.read(MAX_MEMBER + 1)
    if len(raw) > MAX_MEMBER:
        raise BundleError("Metadata JSON exceeds expanded input limit")
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise BundleError("Expected a metadata JSON object")
    return parsed


def write_bundle(index: BundleIndex, inventory: Inventory, resources: dict[str, bytes]) -> bytes:
    names = {uri: f"metadata/{position:05d}" for position, uri in enumerate(sorted(resources))}
    encoded = io.BytesIO()
    with zipfile.ZipFile(encoded, "w", zipfile.ZIP_DEFLATED) as archive:
        def member(name, data):
            entry = zipfile.ZipInfo(name, date_time=(2025, 1, 1, 0, 0, 0))
            archive.writestr(entry, data, compress_type=zipfile.ZIP_DEFLATED)

        for uri, name in names.items():
            member(name, resources[uri])
        member("bundle.json", index.model_copy(update={"resources": names}).model_dump_json())
        member("inventory.json", inventory.model_dump_json())
    return encoded.getvalue()
