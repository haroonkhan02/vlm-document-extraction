import hashlib
import io
import urllib.error

import pytest

from vlmdoc.config import CordConfig, CordFile
from vlmdoc.download import DownloadError, download, file_url

PAYLOAD = bytes(range(256)) * 40


def entry(payload=PAYLOAD):
    return CordFile("data/test.parquet", len(payload), hashlib.sha256(payload).hexdigest())


class Response(io.BytesIO):
    def __init__(self, body, status):
        super().__init__(body)
        self.status = status


class Server:
    """Serves PAYLOAD, optionally cutting each answer short or ignoring Range."""

    def __init__(self, per_request=None, ranges=True, payload=PAYLOAD):
        self.per_request, self.ranges, self.payload = per_request, ranges, payload
        self.requests = []

    def __call__(self, request, timeout):
        header = request.get_header("Range")
        self.requests.append(header)
        start = int(header[6:-1]) if header and self.ranges else 0
        body = self.payload[start:]
        if self.per_request is not None:
            body = body[: self.per_request]
        return Response(body, 206 if header and self.ranges else 200)


def test_url_pins_the_revision():
    config = CordConfig("data/cord", "org/set", "abc123", {})
    expected = "https://huggingface.co/datasets/org/set/resolve/abc123/data/test.parquet"
    assert file_url(config, entry()) == expected


def test_resumes_until_complete(tmp_path):
    server, target = Server(per_request=3000), tmp_path / "a.parquet"
    assert download("https://x", target, entry(), opener=server, pause=0)
    assert target.read_bytes() == PAYLOAD
    assert server.requests == [None, "bytes=3000-", "bytes=6000-", "bytes=9000-"]
    assert not download("https://x", target, entry(), opener=server, pause=0)
    assert len(server.requests) == 4


def test_restarts_when_range_is_ignored(tmp_path):
    target = tmp_path / "a.parquet"
    (tmp_path / "a.parquet.part").write_bytes(PAYLOAD[:100])
    assert download("https://x", target, entry(), opener=Server(ranges=False), pause=0)
    assert target.read_bytes() == PAYLOAD


def test_gives_up_when_nothing_arrives(tmp_path):
    def offline(request, timeout):
        raise urllib.error.URLError("no network")

    with pytest.raises(DownloadError, match="no network"):
        download("https://x", tmp_path / "a", entry(), opener=offline, attempts=3, pause=0)


def test_bad_checksum_removes_the_file(tmp_path):
    other = bytes(len(PAYLOAD))
    with pytest.raises(DownloadError, match="checksum mismatch"):
        download("https://x", tmp_path / "a", entry(), opener=Server(payload=other), pause=0)
    assert list(tmp_path.iterdir()) == []


def test_too_long_download_is_rejected(tmp_path):
    longer = PAYLOAD + b"extra"
    with pytest.raises(DownloadError, match="checksum mismatch"):
        download("https://x", tmp_path / "a", entry(), opener=Server(payload=longer), pause=0)
