import io
import zipfile

import pytest
from iceberg_ledger.bundle import MAX_MEMBER, BundleError, read_bundle


def make_zip(name: str, body: bytes) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(name, body)
    return output.getvalue()


def test_metadata_zip_rejects_path_traversal_without_extracting():
    archive = make_zip("metadata/../../outside.txt", b"nope")
    with pytest.raises(BundleError, match="Invalid metadata bundle entry"):
        read_bundle(archive)


def test_metadata_zip_rejects_high_expansion_member():
    archive = make_zip("metadata/oversized.json", b"0" * (MAX_MEMBER + 1))
    with pytest.raises(BundleError, match="Invalid metadata bundle entry"):
        read_bundle(archive)
