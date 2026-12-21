from xml.etree import ElementTree as ET
import urllib.request
import pytest
import core
import voices
from extractors.packages import word_lines


def test_nested_heading():
    doc = ET.fromstring(
        '<p><t>before</t><box><p><pStyle val="Heading1"/><t>inside</t></p></box><t>after</t></p>'
    )
    assert list(word_lines(doc)) == [
        ("before", False),
        ("inside", True),
        ("after", False),
    ]


def test_pause_saved(tmp_path):
    store = core.Store(tmp_path)
    i = store.paste("Hello there", "Book")
    store.update(i, status="paused")
    store.edit(i, store.get(i)["book"])
    assert store.get(i)["status"] == "paused"


def test_unknown(tmp_path, monkeypatch):
    key = next(iter(voices.CATALOG))
    monkeypatch.setattr(voices, "installed", lambda root, k: k == key)
    assert (
        core.choose_voice(tmp_path, dict(auto_voice=True, voice="missing"), "") == key
    )


def test_redirect():
    with pytest.raises(ValueError):
        voices.SecureRedirect().redirect_request(
            urllib.request.Request("https://example.invalid"),
            None,
            302,
            "",
            {},
            "http://example.invalid",
        )
