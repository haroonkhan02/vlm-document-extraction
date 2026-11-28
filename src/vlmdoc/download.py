"""``vlmdoc-download``: fetch CORD v2 receipts and unpack them to images and labels.

The files come from a pinned revision of the public Hugging Face dataset, without
an account or token, and are checked against a SHA-256 before use. Interrupted
downloads resume where they stopped.
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

from vlmdoc.config import CordConfig, CordFile, load_config
from vlmdoc.cord import unpack_parquet

CHUNK = 1 << 20
USER_AGENT = "vlmdoc-downloader"


class DownloadError(RuntimeError):
    """The file could not be fetched, or its contents are not what was expected."""


def file_url(config: CordConfig, entry: CordFile) -> str:
    return f"https://huggingface.co/datasets/{config.repo}/resolve/{config.revision}/{entry.path}"


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while block := handle.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def download(
    url: str,
    destination: Path,
    entry: CordFile,
    opener: Callable = urllib.request.urlopen,
    attempts: int = 8,
    pause: float = 3.0,
) -> bool:
    """Fetch ``url`` to ``destination``. Returns False if it was already there and intact."""
    if destination.is_file() and sha256_of(destination) == entry.sha256:
        return False
    destination.parent.mkdir(parents=True, exist_ok=True)
    part = destination.with_name(destination.name + ".part")
    failures, last_error = 0, "no data received"
    while (have := part.stat().st_size if part.is_file() else 0) < entry.bytes:
        headers = {"User-Agent": USER_AGENT}
        if have:
            headers["Range"] = f"bytes={have}-"
        try:
            with opener(urllib.request.Request(url, headers=headers), timeout=60) as response:
                # a server that ignores Range sends the whole file again
                mode = "ab" if have and response.status == 206 else "wb"
                with part.open(mode) as handle:
                    while block := response.read(CHUNK):
                        handle.write(block)
        except (urllib.error.URLError, http.client.HTTPException, OSError) as error:
            last_error = str(error)
        size = part.stat().st_size if part.is_file() else 0
        # only attempts that brought nothing new count towards giving up
        failures = 0 if size > have else failures + 1
        if failures >= attempts:
            raise DownloadError(f"{url}: stopped at {size} of {entry.bytes} bytes ({last_error})")
        if size < entry.bytes:
            time.sleep(pause)
    actual = sha256_of(part)
    if part.stat().st_size != entry.bytes or actual != entry.sha256:
        part.unlink()
        raise DownloadError(f"{url}: checksum mismatch, got {actual}; partial file removed")
    part.replace(destination)
    return True


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--config", default="configs/default.yaml")
    parser.add_argument("--split", nargs="+", help="default: every file in the config")
    args = parser.parse_args(argv)
    config = load_config(args.config).cord
    names = args.split or list(config.files)
    unknown = sorted(set(names) - set(config.files))
    if unknown:
        parser.error(f"unknown splits {unknown}; the config has {sorted(config.files)}")
    root = Path(config.out_dir)
    for name in names:
        entry = config.files[name]
        destination = root / "raw" / f"{name}.parquet"
        print(f"{name}: {entry.bytes / 1e6:.0f} MB from {config.repo}@{config.revision[:7]}")
        fresh = download(file_url(config, entry), destination, entry)
        print("  downloaded and verified" if fresh else "  already present, checksum matches")
        labels = unpack_parquet(destination, root / name, name)
        print(f"  {len(labels)} receipts in {root / name}")


if __name__ == "__main__":
    main()
