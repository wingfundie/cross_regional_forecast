"""Resumable HTTP Range streaming ZIP reader with live SHA-256 verification."""

from __future__ import annotations

import hashlib
import re
import time
from dataclasses import dataclass
from typing import Iterator

import requests
from stream_unzip import stream_unzip

from bidstack.config import REPO_ROOT


def _resolve_ca_bundle() -> bool | str:
    """Keep HTTPS verification strictly enabled; use local OS-exported CA bundle if present."""
    pem = REPO_ROOT / "certificates.pem"
    if pem.exists() and pem.stat().st_size > 0:
        return str(pem)
    return True


@dataclass
class StreamStats:
    url: str
    bytes_read: int = 0
    expected_bytes: int | None = None
    sha256: str = ""
    retries: int = 0
    range_resumes: int = 0
    etag: str | None = None
    last_modified: str | None = None


def iter_resumable_http_bytes(
    url: str,
    *,
    stats: StreamStats,
    chunk_size: int = 256 * 1024,
    timeout_s: float = 60.0,
    max_retries: int = 5,
    session: requests.Session | None = None,
) -> Iterator[bytes]:
    """Yield exact contiguous bytes from an HTTP resource with Range resume + live SHA-256."""
    sess = session or requests.Session()
    verify = _resolve_ca_bundle()
    hasher = hashlib.sha256()
    offset = 0
    attempt = 0

    while True:
        headers = {"User-Agent": "interflow-bidstack/2.4", "Accept-Encoding": "identity"}
        if offset > 0:
            headers["Range"] = f"bytes={offset}-"
            if stats.etag or stats.last_modified:
                headers["If-Range"] = stats.etag or stats.last_modified

        try:
            with sess.get(url, headers=headers, stream=True, timeout=timeout_s, verify=verify) as resp:
                if offset == 0:
                    resp.raise_for_status()
                    if resp.status_code != 200:
                        raise RuntimeError("Expected complete response before Range resume")
                    cl = resp.headers.get("Content-Length")
                    if cl and cl.isdigit():
                        stats.expected_bytes = int(cl)
                    stats.etag = resp.headers.get("ETag")
                    stats.last_modified = resp.headers.get("Last-Modified")
                else:
                    if resp.status_code != 206:
                        raise RuntimeError(
                            f"Server did not honor HTTP Range resume at byte {offset} "
                            f"(status={resp.status_code}) for {url}"
                        )
                    match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", resp.headers.get("Content-Range", ""))
                    if not match or int(match[1]) != offset or int(match[2]) < offset:
                        raise RuntimeError("Non-contiguous Content-Range")
                    if stats.expected_bytes not in (None, int(match[3])):
                        raise RuntimeError("Resource length changed during resume")
                    if stats.etag and resp.headers.get("ETag", stats.etag) != stats.etag:
                        raise RuntimeError("ETag changed during resume")
                    if int(match[2]) != int(match[3]) - 1:
                        raise RuntimeError("Incomplete Content-Range on open-ended resume")
                    modified = resp.headers.get("Last-Modified", stats.last_modified)
                    if stats.last_modified and modified != stats.last_modified:
                        raise RuntimeError("Resource changed during Range resume")
                    stats.expected_bytes = int(match[3])
                    stats.range_resumes += 1

                for chunk in resp.iter_content(chunk_size=chunk_size):
                    if not chunk:
                        continue
                    hasher.update(chunk)
                    offset += len(chunk)
                    stats.bytes_read = offset
                    yield chunk

                if stats.expected_bytes is not None and offset < stats.expected_bytes:
                    raise requests.exceptions.ChunkedEncodingError(
                        f"Truncated stream at {offset}/{stats.expected_bytes} bytes"
                    )
                if stats.expected_bytes is not None and offset != stats.expected_bytes:
                    raise RuntimeError("Unexpected archive length")
                break
        except (requests.exceptions.RequestException, TimeoutError) as exc:
            attempt += 1
            stats.retries += 1
            if attempt > max_retries:
                raise RuntimeError(
                    f"HTTP stream failed after {max_retries} retries at byte {offset}: {exc}"
                ) from exc
            time.sleep(min(2.0**attempt, 15.0))

    stats.sha256 = hasher.hexdigest()


class ResumableRangeStream:
    """Single-use HTTP iterator. Finalize the digest only after exhausting the resource."""

    def __init__(self, url, **kwargs):
        self.stats = StreamStats(url=url)
        self._iterator = iter_resumable_http_bytes(url, stats=self.stats, **kwargs)

    def __iter__(self):
        return self._iterator


def stream_zip_members_http(
    url: str,
    *,
    chunk_size: int = 256 * 1024,
    timeout_s: float = 60.0,
    max_retries: int = 5,
    session: requests.Session | None = None,
) -> tuple[Iterator[tuple[str, int | None, Iterator[bytes]]], StreamStats]:
    """Stream remote ZIP archive members sequentially without writing the ZIP to disk."""
    byte_iter = ResumableRangeStream(
        url,
        chunk_size=chunk_size,
        timeout_s=timeout_s,
        max_retries=max_retries,
        session=session,
    )

    def _member_gen() -> Iterator[tuple[str, int | None, Iterator[bytes]]]:
        for name_bytes, member_size, member_chunks in stream_unzip(byte_iter):
            yield name_bytes.decode("utf-8", errors="replace"), member_size, member_chunks

        for _ in byte_iter:  # include central directory and trailer in SHA-256
            pass

    return _member_gen(), byte_iter.stats


def iter_csv_lines_from_chunks(chunks: Iterator[bytes]) -> Iterator[str]:
    """Decode streamed ZIP member byte chunks into complete text lines."""
    leftover = b""
    for chunk in chunks:
        data = leftover + chunk
        lines = data.split(b"\n")
        leftover = lines.pop()
        for ln in lines:
            yield ln.rstrip(b"\r").decode("utf-8", errors="replace")
    if leftover:
        yield leftover.decode("utf-8", errors="replace")

