"""Validate Iceberg Avro OCF framing and cap expanded block sizes before decoding."""

import io
import zlib

from .bundle import MAX_MEMBER, BundleError

MAX_EXPANDED_MANIFEST = 64 * 1024**2
MAX_ROWS = 250_000


def read_int(stream):
    encoded = 0
    for shift in range(0, 70, 7):
        byte = stream.read(1)
        if not byte:
            raise BundleError("Truncated Avro integer")
        encoded |= (byte[0] & 0x7F) << shift
        if byte[0] < 128:
            return (encoded >> 1) ^ -(encoded & 1)
    raise BundleError("Invalid Avro integer")


def read_exact(stream, size, maximum=MAX_MEMBER):
    if size < 0 or size > maximum:
        raise BundleError("Invalid Avro field or block size")
    data = stream.read(size)
    if len(data) != size:
        raise BundleError("Truncated Avro field or block")
    return data


def expanded_size(codec, raw):
    if codec == b"null":
        return len(raw)
    if codec == b"deflate":
        try:
            decoder = zlib.decompressobj(-15)
            result = decoder.decompress(raw, MAX_EXPANDED_MANIFEST + 1)
        except zlib.error as error:
            raise BundleError("Invalid Avro deflate block") from error
        if not decoder.eof or len(result) > MAX_EXPANDED_MANIFEST:
            raise BundleError("Oversized or truncated Avro deflate block")
        return len(result)
    if codec == b"snappy":
        size = 0
        for index, byte in enumerate(raw[:5]):
            size |= (byte & 127) << (index * 7)
            if byte < 128:
                if size > MAX_EXPANDED_MANIFEST:
                    raise BundleError("Oversized Avro Snappy block")
                return size
        raise BundleError("Invalid Avro Snappy block")
    if codec == b"zstandard":
        from zstandard import ZstdDecompressor, ZstdError
        try:
            with ZstdDecompressor(max_window_size=65536).stream_reader(raw) as reader:
                size = len(reader.read(MAX_EXPANDED_MANIFEST + 1))
        except ZstdError as error:
            raise BundleError("Invalid Avro Zstandard block") from error
        if size > MAX_EXPANDED_MANIFEST:
            raise BundleError("Oversized Avro Zstandard block")
        return size
    raise BundleError("Unsupported Avro codec; use null, deflate, snappy or zstandard")


def validate_avro(raw):
    stream = io.BytesIO(raw)
    if stream.read(4) != b"Obj\x01":
        raise BundleError("Expected an Avro object container")
    fields = {}
    count = read_int(stream)
    while count:
        if count < 0:
            block_header_length = read_int(stream)
            if not 0 <= block_header_length <= MAX_MEMBER:
                raise BundleError("Invalid Avro metadata block size")
            count = -count
        if count > 64 or len(fields) + count > 64:
            raise BundleError("Oversized Avro header map")
        for _ in range(count):
            name = read_exact(stream, read_int(stream), 1024)
            if name in fields:
                raise BundleError("Duplicate Avro metadata key")
            fields[name] = read_exact(stream, read_int(stream), 256 * 1024)
        count = read_int(stream)
    if b"avro.schema" not in fields:
        raise BundleError("Missing Avro schema")
    sync = read_exact(stream, 16)
    codec = fields.get(b"avro.codec", b"null")
    rows, expanded = 0, 0
    while stream.tell() < len(raw):
        count = read_int(stream)
        rows += count
        data = read_exact(stream, read_int(stream))
        if count <= 0 or rows > MAX_ROWS or read_exact(stream, 16) != sync:
            raise BundleError("Invalid or oversized Avro block")
        expanded += expanded_size(codec, data)
        if expanded > MAX_EXPANDED_MANIFEST:
            raise BundleError("Avro manifest exceeds expanded data limit")
    return expanded
