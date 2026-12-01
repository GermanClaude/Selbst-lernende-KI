"""Video verstehen (assistant/video.py): Gemini-Video nativ, YouTube-Links und kleine lokale Dateien."""
import base64
import json

import pytest

from assistant import video


def test_youtube_quelle_wird_file_data():
    assert video._teil_fuer_quelle("https://youtu.be/abc123") == {"file_data": {"file_uri": "https://youtu.be/abc123"}}
    assert video._teil_fuer_quelle("https://www.youtube.com/watch?v=x")["file_data"]["file_uri"].endswith("v=x")


def test_fremde_url_wird_abgelehnt():
    with pytest.raises(video.VideoFehler):
        video._teil_fuer_quelle("https://example.com/clip.mp4")


def test_lokale_datei_wird_inline(tmp_path):
    f = tmp_path / "clip.mp4"
    f.write_bytes(b"\x00\x01\x02\x03")
    teil = video._teil_fuer_quelle(str(f))
    assert teil["inline_data"]["mime_type"] == "video/mp4"
    assert base64.b64decode(teil["inline_data"]["data"]) == b"\x00\x01\x02\x03"


def test_analysiere_baut_anfrage_und_liest_text():
    gesehen = {}

    def fake_http(url, body_bytes):
        gesehen["url"] = url
        gesehen["body"] = json.loads(body_bytes)
        return json.dumps({"candidates": [{"content": {"parts": [{"text": "Ein Hund spielt im Garten."}]}}]}).encode()

    out = video.analysiere("KEY123", "https://youtu.be/x", "Was passiert?", modell="gemini-2.0-flash", http=fake_http)
    assert out == "Ein Hund spielt im Garten."
    assert "models/gemini-2.0-flash:generateContent" in gesehen["url"] and "key=KEY123" in gesehen["url"]
    parts = gesehen["body"]["contents"][0]["parts"]
    assert parts[0]["text"] == "Was passiert?"
    assert parts[1] == {"file_data": {"file_uri": "https://youtu.be/x"}}


def test_ohne_schluessel_klare_meldung():
    with pytest.raises(video.VideoFehler):
        video.analysiere("", "https://youtu.be/x", "x")


def test_fehlerantwort_wird_fehler():
    def fake_http(url, body_bytes):
        return json.dumps({"error": {"message": "quota exceeded"}}).encode()

    with pytest.raises(video.VideoFehler):
        video.analysiere("K", "https://youtu.be/x", "a", http=fake_http)


def test_netzwerkfehler_wird_freundliche_meldung():
    import urllib.error

    def fake_http(url, body_bytes):
        raise urllib.error.URLError("Name or service not known")

    with pytest.raises(video.VideoFehler) as ex:
        video.analysiere("K", "https://youtu.be/x", "a", http=fake_http)
    assert "erreichbar" in str(ex.value)   # freundliche Offline-Meldung statt Rohfehler
