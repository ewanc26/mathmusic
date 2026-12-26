"""Upload a rendered track to plyr.fm (music on AT Protocol).

Uses the plyrfm SDK, which needs Python 3.11 or newer. It signs in to your own PDS with
PLYR_HANDLE and PLYR_APP_PASSWORD (an app password), writes a public track record there,
and plyr.fm picks it up from the network.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

INSTALL_HINT = "publishing needs Python 3.11 or newer and the plyrfm package: uv pip install -e '.[publish]'"

# The old SDK waited this long for an upload; the new one defaults to 60 seconds.
_TIMEOUT = 300.0
_CREATE_RECORD = "/xrpc/com.atproto.repo.createRecord"

# Set by the tests to stand in for the network.
_transport = None


@dataclass(frozen=True)
class Published:
    track_id: str
    url: str


class PublishIncomplete(RuntimeError):
    """The track record was, or may have been, written. Publishing again could duplicate it."""


def credentials() -> tuple[str, str] | None:
    """The handle and app password from the environment, if both are set."""
    handle = os.environ.get("PLYR_HANDLE", "").strip().removeprefix("@")
    password = os.environ.get("PLYR_APP_PASSWORD", "").strip()
    return (handle, password) if handle and password else None


def sdk_installed() -> bool:
    try:
        from plyrfm import Written  # noqa: F401  (0.0.1a25 has no Written)
    except ImportError:
        return False
    return True


class _RecordWatch:
    """Watches the HTTP traffic to tell whether the track record may exist.

    The SDK raises the same kinds of error before and after it writes the record.
    """

    def __init__(self) -> None:
        self.maybe_written = False
        self.uri: str | None = None

    def on_request(self, request) -> None:
        if request.url.path.endswith(_CREATE_RECORD):
            self.maybe_written = True

    def on_response(self, response) -> None:
        if not response.request.url.path.endswith(_CREATE_RECORD):
            return
        if 400 <= response.status_code < 500:
            self.maybe_written = False  # refused, so nothing was written
        elif response.is_success:
            response.read()
            self.uri = response.json().get("uri")


def publish_to_plyr(
    audio_path: Path,
    title: str,
    *,
    album: str | None = None,
    tags: set[str] | None = None,
    description: str | None = None,
) -> Published:
    """Upload the file as a public track. Returns only once plyr.fm has indexed it."""
    login = credentials()
    if login is None:
        raise RuntimeError(
            "PLYR_HANDLE and PLYR_APP_PASSWORD are not both set. Make an app password in your "
            "account's settings, then export both. PLYR_TOKEN is no longer used."
        )
    if not sdk_installed():
        raise RuntimeError(INSTALL_HINT)

    watch = _RecordWatch()
    try:
        import httpx
        from plyrfm import PlyrClient, Settings

        http = httpx.Client(
            timeout=_TIMEOUT,
            follow_redirects=True,
            transport=_transport,
            event_hooks={"request": [watch.on_request], "response": [watch.on_response]},
        )
        with http:
            # _env_file=None: the SDK would otherwise read a .env in the current directory,
            # which could redirect the password to another server.
            settings = Settings(_env_file=None, handle=login[0], app_password=login[1])
            written = PlyrClient(settings=settings, http=http).tracks.upload(
                audio_path,
                title,
                album=album,
                tags=sorted(tags) if tags else None,
                description=description,
            )
        if written.status == "indexed":
            return Published(track_id=written.id, url=written.url)
    except Exception as exc:  # network, sign-in and API errors all reach the user the same way
        if not watch.maybe_written:
            raise RuntimeError(f"the upload to plyr.fm failed: {exc}") from exc
        where = f" The record is {watch.uri}." if watch.uri else ""
        raise PublishIncomplete(
            f"the upload was interrupted and the track may already be published: {exc}.{where} "
            "Check plyr.fm before publishing again."
        ) from exc

    reason = f" ({written.reason})" if written.reason else ""
    raise PublishIncomplete(
        f"the track record was written to your account, but plyr.fm reports it as "
        f"{written.status}{reason}: {written.uri}. Publishing again would add a second copy. "
        "Check plyr.fm, or delete that record first."
    )
