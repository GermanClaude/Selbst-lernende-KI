from assistant.memory import Memory


def test_remember_and_recall(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    fid = m.remember("mag Tee lieber als Kaffee", category="vorliebe", importance=4)
    assert fid > 0
    results = m.search("Tee")
    assert any("Tee" in f.content for f in results)
    m.close()


def test_dedup_updates_instead_of_duplicating(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    a = m.remember("gleicher inhalt", importance=2)
    b = m.remember("gleicher inhalt", importance=5)
    assert a == b
    assert m.count_facts() == 1
    assert m.top_facts()[0].importance == 5
    m.close()


def test_forget(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    fid = m.remember("etwas")
    assert m.forget(fid) is True
    assert m.forget(99999) is False
    assert m.count_facts() == 0
    m.close()


def test_importance_is_clamped(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    fid = m.remember("x", importance=99)
    assert m.top_facts()[0].importance == 5
    fid2 = m.remember("y", importance=-3)
    assert [f.importance for f in m.top_facts() if f.id == fid2][0] == 1
    m.close()


def test_context_block_and_episodes(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    assert "Noch nichts" in m.context_block()
    m.remember("Projektordner ist /home/projekte", category="projekt", importance=5)
    m.add_episode("Wir haben ueber das Setup gesprochen.")
    block = m.context_block()
    assert "Projektordner" in block
    assert "Setup" in block
    # Wunsch g (Gedaechtnis mit Quellen): jeder Fakt zeigt, seit wann er bekannt ist.
    assert "gemerkt am" in block
    import re
    assert re.search(r"\d{2}\.\d{2}\.\d{4}", block)
    assert m.recent_episodes()[0] == "Wir haben ueber das Setup gesprochen."
    m.close()


def test_index_haelt_unwichtiges_kurz_wichtiges_voll(tmp_path):
    # Auftrag 11: Wichtigkeit 5 + Regeln kommen VOLL in den Block, der Rest nur als kurzes Stichwort.
    m = Memory(tmp_path / "m.sqlite3")
    m.remember("Projektordner ist C:/Users/legend/Nova und das ist sehr wichtig fuer alle Pfade",
               category="projekt", importance=5)
    m.remember("Immer auf Deutsch antworten und nie Umlaute im Python-Code", category="regel", importance=3)
    langer = "Beim letzten Mal ging es um die Farbe der Kaffeetasse, ein eher nebensaechliches Detail " * 2
    m.remember(langer, category="smalltalk", importance=2)
    block = m.context_block()
    assert "C:/Users/legend/Nova" in block          # Wichtigkeit 5: voll
    assert "nie Umlaute im Python-Code" in block     # Regel: voll
    assert "[Regel]" in block                         # als Regel markiert
    assert langer not in block                        # nebensaechlich: nur gekuerzt im Verzeichnis
    assert "smalltalk" in block and "erinnern" in block
    m.close()


def test_kritische_und_index_trennen(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    m.remember("A", category="x", importance=5)
    m.remember("B", category="regel", importance=1)
    m.remember("C [regel] nie loeschen", category="x", importance=1)
    m.remember("D", category="x", importance=3)
    krit = {f.content for f in m.kritische_fakten()}
    idx = {f.content for f in m.index_fakten()}
    assert krit == {"A", "B", "C [regel] nie loeschen"} and idx == {"D"}
    m.close()


def test_messung_meldet_ersparnis(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    for i in range(10):
        m.remember("ein eher langer, nebensaechlicher Eintrag Nummer " + str(i) * 10, category="x", importance=2)
    mess = m.messung()
    assert mess["fakten_gesamt"] == 10 and mess["im_index"] == 10 and mess["kritische"] == 0
    assert mess["gespart_zeichen"] > 0 and mess["zeichen_index"] < mess["zeichen_voll"]
    m.close()


def test_empty_content_rejected(tmp_path):
    m = Memory(tmp_path / "m.sqlite3")
    try:
        m.remember("   ")
        assert False, "sollte ValueError werfen"
    except ValueError:
        pass
    m.close()


def test_memory_works_from_several_threads(tmp_path):
    """Die App nutzt das Gedaechtnis aus dem Antwort-Thread und den Fenster-Threads."""
    import threading

    from assistant.memory import Memory

    mem = Memory(tmp_path / "m.sqlite3")
    errors = []

    def worker(i):
        try:
            for j in range(20):
                mem.remember(f"Fakt {i}-{j}", category="test")
                mem.top_facts(5)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors and mem.count_facts() == 80
    mem.close()
