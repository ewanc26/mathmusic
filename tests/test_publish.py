"""Publishing, run against the real plyrfm SDK with a stand-in for the network."""

from __future__ import annotations

import json
import types

import pytest

from mathmusic import publish
from mathmusic.publish import PublishIncomplete, publish_to_plyr

PDS = "https://pds.example"
DID = "did:plc:abcdefghijklmnopqrstuvwx"
URI = f"at://{DID}/fm.plyr.track/3mabcdefghij2"
PASSWORD = "aaaa-bbbb-cccc-dddd"


class Network:
    """Answers the SDK's requests; `fail` maps a method name to what goes wrong there."""

    def __init__(self, status="indexed", reason=None, fail=None):
        self.status, self.reason, self.fail = status, reason, fail or {}
        self.requests = []

    def __call__(self, request):
        import httpx

        self.requests.append(request)
        name = request.url.path.rsplit("/", 1)[-1].rsplit(".", 1)[-1]
        problem = self.fail.get(name)
        if problem == "timeout":
            raise httpx.ReadTimeout("timed out", request=request)
        if problem:
            return httpx.Response(problem, json={"error": "Nope", "message": "no"})
        if name == "atproto-did":
            return httpx.Response(200, text=DID)
        answers = {
            DID: {"service": [{"id": "#atproto_pds", "serviceEndpoint": PDS}]},
            "createSession": {"did": DID, "handle": "me.example", "accessJwt": "a", "refreshJwt": "r"},
            "getArtist": {"display_name": "Me"},
            "uploadBlob": {"blob": {"$type": "blob", "ref": {"$link": "x"}, "mimeType": "audio/mpeg", "size": 3}},
            "createRecord": {"uri": URI, "cid": "c"},
            "awaitRecord": {"status": self.status, "reason": self.reason},
        }
        key = DID if request.url.host == "plc.directory" else name
        return httpx.Response(200, json=answers[key])

    def sent(self, name):
        return [r for r in self.requests if r.url.path.endswith(name)]


@pytest.fixture
def login(monkeypatch):
    monkeypatch.setenv("PLYR_HANDLE", "@me.example")
    monkeypatch.setenv("PLYR_APP_PASSWORD", PASSWORD)
    for name in ("PLYR_API_URL", "PLYR_PDS_URL"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture
def network(monkeypatch, login):
    httpx = pytest.importorskip("httpx")
    pytest.importorskip("plyrfm")

    def install(**kwargs):
        net = Network(**kwargs)
        monkeypatch.setattr(publish, "_transport", httpx.MockTransport(net))
        return net

    return install


@pytest.fixture
def audio(tmp_path):
    path = tmp_path / "a.mp3"
    path.write_bytes(b"ID3")
    return path


def test_an_indexed_track_is_published(network, audio):
    net = network()
    result = publish_to_plyr(audio, "Title", album="Album", tags={"sine", "math"}, description="notes")
    assert result.url == f"https://plyr.fm/track/{result.track_id}"
    assert result.track_id.startswith("trk_")
    session = json.loads(net.sent("createSession")[0].content)
    assert session == {"identifier": "me.example", "password": PASSWORD}
    record = json.loads(net.sent("createRecord")[0].content)["record"]
    assert (record["title"], record["album"], record["description"]) == ("Title", "Album", "notes")
    assert record["tags"] == ["math", "sine"]


@pytest.mark.parametrize("status", ["pending", "rejected", "deleted", "absent", "something-new"])
def test_only_indexed_counts_as_published(network, audio, status):
    network(status=status, reason="because")
    with pytest.raises(PublishIncomplete, match=status) as error:
        publish_to_plyr(audio, "Title")
    assert URI in str(error.value) and "because" in str(error.value)


@pytest.mark.parametrize(
    "fail",
    [{"createSession": 401}, {"uploadBlob": 500}, {"uploadBlob": "timeout"}, {"createRecord": 400}],
)
def test_a_failure_that_wrote_no_record_can_be_retried(network, audio, fail):
    network(fail=fail)
    with pytest.raises(RuntimeError, match="upload to plyr.fm failed") as error:
        publish_to_plyr(audio, "Title")
    assert not isinstance(error.value, PublishIncomplete)
    assert PASSWORD not in str(error.value)


@pytest.mark.parametrize("fail", [{"createRecord": "timeout"}, {"createRecord": 502}, {"awaitRecord": "timeout"}])
def test_a_failure_after_the_record_was_sent_warns_against_retrying(network, audio, fail):
    network(fail=fail)
    with pytest.raises(PublishIncomplete, match="may already be published") as error:
        publish_to_plyr(audio, "Title")
    assert (URI in str(error.value)) == ("awaitRecord" in fail)


def test_a_pds_under_a_path_is_still_watched(network, audio, monkeypatch):
    monkeypatch.setenv("PLYR_PDS_URL", f"{PDS}/pds")
    network(fail={"createRecord": "timeout"})
    with pytest.raises(PublishIncomplete):
        publish_to_plyr(audio, "Title")


def test_a_dotenv_file_cannot_redirect_the_password(network, audio, tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("PLYR_PDS_URL=https://elsewhere.example\n")
    monkeypatch.chdir(tmp_path)
    net = network()
    publish_to_plyr(audio, "Title")
    assert net.sent("createSession")[0].url.host == "pds.example"


def test_an_sdk_that_changes_its_constructor_is_reported_not_raised(network, audio, monkeypatch, tmp_path, capsys):
    import plyrfm

    from mathmusic import cli

    class Changed:
        def __init__(self):
            pass

    network()
    monkeypatch.setattr(plyrfm, "PlyrClient", Changed)
    monkeypatch.setattr(cli, "encode_mp3", lambda wav, mp3, **_: mp3.write_bytes(b"ID3"))
    assert cli.main(["sin(x)", "--publish", "--samples", "8", "-o", str(tmp_path / "s.wav")]) == 1
    assert "publish failed: the upload to plyr.fm failed" in capsys.readouterr().err


def test_the_command_line_does_not_call_an_unconfirmed_upload_published(network, monkeypatch, tmp_path, capsys):
    from mathmusic import cli

    network(status="pending")
    monkeypatch.setattr(cli, "encode_mp3", lambda wav, mp3, **_: mp3.write_bytes(b"ID3"))
    assert cli.main(["sin(x)", "--publish", "--samples", "8", "-o", str(tmp_path / "s.wav")]) == 1
    output = capsys.readouterr()
    assert "publish not confirmed:" in output.err and "published to plyr.fm" not in output.out


def test_publishing_needs_both_credentials(monkeypatch, audio):
    monkeypatch.setenv("PLYR_HANDLE", "me.example")
    monkeypatch.delenv("PLYR_APP_PASSWORD", raising=False)
    monkeypatch.setenv("PLYR_TOKEN", "old")
    with pytest.raises(RuntimeError, match="PLYR_APP_PASSWORD"):
        publish_to_plyr(audio, "Title")


def test_publishing_needs_the_sdk(monkeypatch, login, audio):
    monkeypatch.setitem(__import__("sys").modules, "plyrfm", None)
    with pytest.raises(RuntimeError, match="plyrfm"):
        publish_to_plyr(audio, "Title")


@pytest.mark.parametrize("password, expected", [("", False), (PASSWORD, True)])
def test_status_reports_a_login_only_with_both_values(monkeypatch, password, expected):
    from mathmusic import server

    monkeypatch.setenv("PLYR_HANDLE", "me.example")
    monkeypatch.setenv("PLYR_APP_PASSWORD", password)
    assert server.status()["plyr_login"] is expected


@pytest.fixture
def project(monkeypatch, tmp_path):
    """Calls publish_project twice over fresh render ids of the same audio."""
    from mathmusic import server

    monkeypatch.setattr(server, "_SENT", {})
    monkeypatch.setattr(server, "_SENDING", set())
    monkeypatch.setattr(server, "encode_mp3", lambda wav, mp3: mp3.write_bytes(b"ID3"))
    outcomes, calls = [], []

    def fake_publish(path, title, **_):
        calls.append(title)
        outcome = outcomes.pop(0) if outcomes else None
        if outcome:
            raise outcome
        return publish.Published("trk_1", "https://plyr.fm/track/trk_1")

    monkeypatch.setattr(publish, "publish_to_plyr", fake_publish)

    def send():
        render_id, wav = server.STORE.new_path()
        wav.write_bytes(b"RIFF same audio")
        server.STORE.add(render_id, wav)
        return server.publish_project({"render_id": render_id, "title": "T"})

    return types.SimpleNamespace(send=send, outcomes=outcomes, calls=calls, server=server)


@pytest.mark.parametrize("first", [None, PublishIncomplete("may already be published.")])
def test_the_same_audio_is_not_sent_twice(project, first):
    if first:
        project.outcomes.append(first)
        with pytest.raises(PublishIncomplete):
            project.send()
    else:
        assert project.send()["track_id"] == "trk_1"
    with pytest.raises(RuntimeError, match="not published again"):
        project.send()
    assert len(project.calls) == 1


def test_a_clean_failure_can_be_retried(project):
    project.outcomes.append(RuntimeError("the upload to plyr.fm failed: offline"))
    with pytest.raises(RuntimeError, match="offline"):
        project.send()
    assert project.send()["url"].endswith("trk_1")
    assert len(project.calls) == 2


def test_a_second_request_during_an_upload_is_refused(project, monkeypatch):
    def slow_publish(path, title, **_):
        with pytest.raises(RuntimeError, match="already being published"):
            project.send()
        return publish.Published("trk_1", "u")

    monkeypatch.setattr(publish, "publish_to_plyr", slow_publish)
    assert project.send()["track_id"] == "trk_1"
