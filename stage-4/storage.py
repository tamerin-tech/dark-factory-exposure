import base64
import binascii
import hashlib
import hmac
import json
import sqlite3
import zlib
from functools import lru_cache
from itertools import chain
from pathlib import Path

import zstandard

from validation import RequestError, invalid, require_object


FORMAT = "exposure.sqlite.zstd.v4"
PREVIOUS_FORMAT = "exposure.sqlite.zstd.v3"
LEGACY_FORMAT = "exposure.sqlite.v1"
STAGE_TWO_FORMATS = ("exposure.sqlite.zstd.v2", "exposure.sqlite.v2")
ZSTD_FORMATS = (FORMAT, PREVIOUS_FORMAT, STAGE_TWO_FORMATS[0])
APPLICATION_ID = 0x4558504F
SCHEMA = (
    "CREATE TABLE IF NOT EXISTS records ("
    "kind TEXT NOT NULL, name TEXT NOT NULL, value BLOB NOT NULL, "
    "PRIMARY KEY (kind, name)) WITHOUT ROWID",
    "CREATE TABLE IF NOT EXISTS retries ("
    "sequence INTEGER PRIMARY KEY, caller TEXT NOT NULL, key TEXT NOT NULL, "
    "path TEXT NOT NULL, request BLOB NOT NULL, status INTEGER NOT NULL, "
    "response BLOB NOT NULL, UNIQUE (caller, key))",
    "CREATE TABLE IF NOT EXISTS scan_exposures ("
    "deployment_id TEXT NOT NULL, advisory_id TEXT NOT NULL, opened_day TEXT, "
    "PRIMARY KEY (deployment_id, advisory_id)) WITHOUT ROWID",
)
EXPECTED_SCHEMA = {statement.replace(" IF NOT EXISTS", "") for statement in SCHEMA}


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def pack(data):
    if len(data) < 512:
        return b"\x00" + data
    compressed = zlib.compress(data, level=1)
    if len(compressed) < len(data):
        return b"\x01" + compressed
    return b"\x00" + data


def unpack(data):
    if data[0] == 0:
        return data[1:]
    return zlib.decompress(data[1:])


def read_records(database, kind):
    rows = database.execute("SELECT name, value FROM records WHERE kind = ?", (kind,))
    return {name: json.loads(value) for name, value in rows}


def read_scan_exposures(database):
    return database.execute(
        "SELECT deployment_id, advisory_id, opened_day FROM scan_exposures"
    )


def put_record(database, kind, name, value):
    database.execute(
        "INSERT OR REPLACE INTO records (kind, name, value) VALUES (?, ?, ?)",
        (kind, name, value if isinstance(value, bytes) else encode(value)),
    )


@lru_cache(maxsize=32)
def opening_insert(size):
    values = ",".join(["(?, ?, ?)"] * size)
    return f"INSERT OR REPLACE INTO scan_exposures (deployment_id, advisory_id, opened_day) VALUES {values}"


class Store:
    def __init__(self, filename):
        if filename != ":memory:":
            Path(filename).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(filename, check_same_thread=False)
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.execute("PRAGMA synchronous = FULL")
        self.db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        for statement in SCHEMA:
            self.db.execute(statement)
        self.retry_cache: (
            tuple[tuple[str, str], tuple[str, bytes, int, bytes]] | None
        ) = None

    def put(self, kind, name, value):
        put_record(self.db, kind, name, value)

    def retry(self, caller, key):
        identity = caller, key
        if self.retry_cache is not None and self.retry_cache[0] == identity:
            return self.retry_cache[1]
        row = self.db.execute(
            "SELECT path, request, status, response FROM retries WHERE caller = ? AND key = ?",
            identity,
        ).fetchone()
        if row is None:
            return None
        path, request, status, response = row
        replay = path, unpack(request), status, unpack(response)
        self.retry_cache = identity, replay
        return replay

    def clear_retry_cache(self):
        self.retry_cache = None

    def remember(self, caller, key, path, request, status, response):
        sequence = self.db.execute(
            "INSERT INTO retries (caller, key, path, request, status, response) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (caller, key, path, pack(request), status, pack(response)),
        ).lastrowid
        assert sequence is not None
        return sequence

    def save_scan_exposures(
        self, deployment_id: str, opened: list[str], closed: list[str], day: int
    ):
        if opened or closed:
            opened_day = str(day)
            rows: list[tuple[str, str, str | None]] = [
                (deployment_id, advisory_id, opened_day) for advisory_id in opened
            ]
            rows.extend((deployment_id, advisory_id, None) for advisory_id in closed)
            self.save_opening_rows(rows)

    def save_opening_rows(self, rows):
        for start in range(0, len(rows), 300):
            batch = rows[start : start + 300]
            self.db.execute(
                opening_insert(len(batch)), tuple(chain.from_iterable(batch))
            )

    def clear(self):
        self.clear_retry_cache()
        self.db.execute("DELETE FROM retries")
        self.db.execute("DELETE FROM records")
        self.db.execute("DELETE FROM scan_exposures")

    def archive(self):
        data = self.db.serialize()
        # The serialized image already includes committed WAL pages. Mark it as
        # standalone so SQLite can load it without a WAL companion file.
        data = data[:18] + b"\x01\x01" + data[20:]
        compressed = zstandard.ZstdCompressor(level=3).compress(data)
        return {
            "format": FORMAT,
            "data": base64.b64encode(compressed).decode("ascii"),
            "sha256": hashlib.sha256(compressed).hexdigest(),
        }


def open_archive(body):
    require_object(body, ("format", "data", "sha256"))
    if body["format"] not in (
        FORMAT,
        PREVIOUS_FORMAT,
        LEGACY_FORMAT,
        *STAGE_TWO_FORMATS,
    ) or any(type(body[key]) is not str for key in ("data", "sha256")):
        invalid("Expected an exported state document.")
    if len(body["sha256"]) != 64 or not body["sha256"].isascii():
        invalid("The exported state checksum is invalid.")

    connection = sqlite3.connect(":memory:")
    try:
        compressed = base64.b64decode(body["data"], validate=True)
        if not hmac.compare_digest(
            hashlib.sha256(compressed).hexdigest(), body["sha256"]
        ):
            invalid("The exported state checksum is invalid.")
        codec = (
            zstandard.ZstdDecompressor().decompressobj()
            if body["format"] in ZSTD_FORMATS
            else zlib.decompressobj()
        )
        data = codec.decompress(compressed)
        if (
            not codec.eof
            or codec.unused_data
            or not data.startswith(b"SQLite format 3\x00")
        ):
            invalid("The exported state is invalid.")
        connection.deserialize(data)
        connection.execute("PRAGMA trusted_schema = OFF")
        if connection.execute("PRAGMA application_id").fetchone() != (APPLICATION_ID,):
            invalid("The exported state belongs to another service.")
        schema = connection.execute(
            "SELECT sql FROM sqlite_schema WHERE sql IS NOT NULL"
        )
        if {row[0] for row in schema} != EXPECTED_SCHEMA:
            invalid("The exported state schema is invalid.")
        if connection.execute("PRAGMA quick_check").fetchall() != [("ok",)]:
            invalid("The exported state is corrupt.")
        return connection
    except RequestError:
        connection.close()
        raise
    except (
        sqlite3.Error,
        zlib.error,
        zstandard.ZstdError,
        binascii.Error,
        ValueError,
        OverflowError,
    ):
        connection.close()
        invalid("The exported state is invalid.")
