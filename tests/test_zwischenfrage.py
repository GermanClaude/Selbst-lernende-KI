"""Zwischenfrage (parallele Text-Nebenantwort): der Verlauf-Schnappschuss, den brain.nebenantwort
dem getrennten Wegwerf-Provider mitgibt, muss fuer die API gueltig sein - auch wenn mitten in einer
Werkzeug-Runde geschnappt wird - und darf den Hauptverlauf nie veraendern."""
from assistant.brain import Brain


class _StubProvider:
    def __init__(self, messages):
        self.messages = messages


def _brain(messages):
    # Brain ohne __init__ bauen - _kontext_schnappschuss braucht nur self.provider.messages.
    b = Brain.__new__(Brain)
    b.provider = _StubProvider(list(messages))
    return b


def test_schnappschuss_endet_auf_fertiger_assistenz_antwort():
    msgs = [
        {"role": "user", "content": "hallo"},
        {"role": "assistant", "content": "hi"},
        {"role": "user", "content": "mach X"},
        # letzte Nachricht: offener Werkzeugaufruf ohne Ergebnis -> muss hinten wegfallen
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "a", "input": {}}]},
    ]
    snap = _brain(msgs)._kontext_schnappschuss()
    assert snap[0]["role"] == "user"
    assert snap[-1]["role"] == "assistant"
    assert snap[-1]["content"] == "hi"


def test_schnappschuss_beginnt_auf_echter_nutzer_nachricht():
    msgs = [
        {"role": "assistant", "content": "fortsetzung"},   # fuehrende Assistenz -> vorne weg
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "ok"}]},  # nur tool_result -> weg
        {"role": "user", "content": "frage"},
        {"role": "assistant", "content": "antwort"},
    ]
    snap = _brain(msgs)._kontext_schnappschuss()
    assert snap[0]["role"] == "user"
    assert snap[0]["content"] == "frage"
    assert snap[-1]["content"] == "antwort"


def test_schnappschuss_leer_wenn_noch_keine_fertige_antwort():
    msgs = [{"role": "user", "content": "nur eine frage, noch keine antwort"}]
    assert _brain(msgs)._kontext_schnappschuss() == []


def test_schnappschuss_haelt_werkzeug_paar_in_der_mitte():
    # Ein abgeschlossenes Werkzeug-Paar in der Mitte bleibt erhalten (gueltig bei gleichem Werkzeugsatz).
    msgs = [
        {"role": "user", "content": "mach was"},
        {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "a", "input": {}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "fertig"}]},
        {"role": "assistant", "content": "erledigt"},
    ]
    snap = _brain(msgs)._kontext_schnappschuss()
    assert snap[0]["role"] == "user" and snap[0]["content"] == "mach was"
    assert snap[-1]["content"] == "erledigt"
    assert len(snap) == 4


def test_schnappschuss_aendert_hauptverlauf_nicht():
    msgs = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
    b = _brain(msgs)
    original = b.provider.messages
    snap = b._kontext_schnappschuss()
    snap.append({"role": "user", "content": "x"})      # die Nebenliste darf wachsen,
    assert b.provider.messages is original             # der Hauptverlauf bleibt dasselbe Objekt
    assert len(b.provider.messages) == 2               # und unveraendert
