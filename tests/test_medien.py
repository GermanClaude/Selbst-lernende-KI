"""Tests fuer die reine Logik des Filmemacher-/Medien-Moduls (ohne echtes ffmpeg/Netz)."""
from __future__ import annotations

import types

from assistant import medien


def test_ist_link():
    assert medien.ist_link("https://youtube.com/watch?v=x")
    assert medien.ist_link("  http://example.com/v.mp4")
    assert not medien.ist_link("C:/videos/clip.mp4")
    assert not medien.ist_link("clip.mp4")


def test_norm_format():
    assert medien.norm_format("MP3") == "mp3"
    assert medien.norm_format(" .mp3 ") == "mp3"
    assert medien.norm_format("audio") == "mp3"
    assert medien.norm_format("ton") == "mp3"
    assert medien.norm_format("video") == "mp4"
    assert medien.norm_format("") == "mp4"
    assert medien.norm_format("", standard="mkv") == "mkv"
    assert medien.norm_format("webm") == "webm"


def test_ist_audio_format():
    assert medien.ist_audio_format("mp3")
    assert medien.ist_audio_format("audio")
    assert not medien.ist_audio_format("mp4")


def test_audio_codec_args():
    assert medien.audio_codec_args("mp3") == ["-vn", "-c:a", "libmp3lame", "-q:a", "2"]
    assert medien.audio_codec_args("wav")[:3] == ["-vn", "-c:a", "pcm_s16le"]
    assert "aac" in medien.audio_codec_args("m4a")
    assert "flac" in medien.audio_codec_args("flac")
    assert medien.audio_codec_args("xyz") == ["-vn"]


def test_umwandeln_args_audio_vs_video():
    au = medien.umwandeln_args("ff", "in.mkv", "out.mp3")
    assert au[0] == "ff" and "in.mkv" in au and au[-1] == "out.mp3"
    assert "-vn" in au and "libmp3lame" in au

    vi = medien.umwandeln_args("ff", "in.webm", "out.mp4")
    assert "libx264" in vi and "aac" in vi and vi[-1] == "out.mp4"
    assert "-vn" not in vi


def test_concat_liste_escaping():
    txt = medien.concat_liste(["a.mp4", "b.mp4"])
    zeilen = txt.strip().splitlines()
    assert len(zeilen) == 2
    assert zeilen[0].startswith("file '") and zeilen[0].endswith("a.mp4'")
    # Apostroph im Pfad wird escaped
    g = medien.concat_liste(["o'hara.mp4"])
    assert "'\\''" in g


def test_concat_args():
    a = medien.concat_args("ff", "list.txt", "out.mp4")
    assert a[:6] == ["ff", "-y", "-f", "concat", "-safe", "0"]
    assert "list.txt" in a and a[-1] == "out.mp4" and "libx264" in a


def test_trim_args():
    ohne = medien.trim_args("ff", "in.mp4", "out.mp4")
    assert "-ss" not in ohne and "-to" not in ohne
    mit = medien.trim_args("ff", "in.mp4", "out.mp4", start="5", ende="00:00:10")
    assert mit[mit.index("-ss") + 1] == "5"
    assert mit[mit.index("-to") + 1] == "00:00:10"
    # -ss/-to stehen vor dem -i (schneller, genau genug)
    assert mit.index("-ss") < mit.index("-i")


def test_ton_args():
    stumm = medien.ton_entfernen_args("ff", "in.mp4", "out.mp4")
    assert "-an" in stumm and "copy" in stumm
    stimme = medien.stimme_entfernen_args("ff", "in.mp4", "out.mp4")
    assert "-af" in stimme and "pan=stereo" in stimme[stimme.index("-af") + 1]


def test_ytdlp_optionen_audio():
    opts = medien.ytdlp_optionen("mp3", "o.%(ext)s", ffmpeg_ordner="C:/ff")
    assert opts["format"] == "bestaudio/best"
    assert opts["ffmpeg_location"] == "C:/ff"
    pp = opts["postprocessors"][0]
    assert pp["key"] == "FFmpegExtractAudio" and pp["preferredcodec"] == "mp3"


def test_ytdlp_optionen_video():
    opts = medien.ytdlp_optionen("mp4", "o.%(ext)s")
    assert "bestvideo" in opts["format"]
    assert opts["merge_output_format"] == "mp4"
    assert "postprocessors" not in opts
    assert "ffmpeg_location" not in opts


def test_sortiere_clips_natuerlich():
    roh = ["teil10.mp4", "teil2.mp4", "teil1.mp4"]
    assert medien.sortiere_clips(roh) == ["teil1.mp4", "teil2.mp4", "teil10.mp4"]


def test_videos_im_ordner(tmp_path):
    (tmp_path / "a.mp4").write_bytes(b"x")
    (tmp_path / "c.mov").write_bytes(b"x")
    (tmp_path / "notiz.txt").write_text("kein video")
    gefunden = medien.videos_im_ordner(tmp_path)
    assert [p.rsplit("\\", 1)[-1].rsplit("/", 1)[-1] for p in gefunden] == ["a.mp4", "c.mov"]


def test_werkzeuge_bereit(monkeypatch):
    monkeypatch.setattr(medien, "finde_ffmpeg", lambda: "C:/ff/ffmpeg.exe")
    monkeypatch.setattr(medien, "hat_ytdlp", lambda: True)
    bereit, hinweis = medien.werkzeuge_bereit()
    assert bereit and hinweis == ""

    monkeypatch.setattr(medien, "hat_ytdlp", lambda: False)
    bereit, hinweis = medien.werkzeuge_bereit()
    assert not bereit and "yt-dlp" in hinweis


def test_installiere_erfolg_und_fehler():
    ok_runner = lambda args: types.SimpleNamespace(returncode=0, stdout="done", stderr="")
    ok, text = medien.installiere(pip_runner=ok_runner)
    assert ok and "eingerichtet" in text

    bad_runner = lambda args: types.SimpleNamespace(returncode=1, stdout="", stderr="boom")
    ok, text = medien.installiere(pip_runner=bad_runner)
    assert not ok and "boom" in text


def test_filmemacher_charakter_existiert():
    from assistant import profil
    c = profil.character("filmemacher")
    assert c is not None
    assert "schneid" in c.text.lower() or "video" in c.text.lower()


def test_film_tools_registriert():
    from assistant.tools import build_registry
    reg = build_registry(include_computer=False, include_agents=False)
    namen = set(reg.names())
    for n in ("medien_umwandeln", "video_schneiden", "tonspur_bearbeiten", "filmemacher_einrichten"):
        assert n in namen, n
