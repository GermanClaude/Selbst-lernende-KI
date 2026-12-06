"""Entscheidung beim App-Start: Telegram LIVE reagieren vs. nur nachfragen (_soll_handy_live).

Hintergrund (Bugfix): Nach dem Pflicht-Update-Neustart reagierte Nova auf Telegram nicht mehr direkt,
sondern meldete nur noch. Grund war, dass die Live-Reaktion nur bei TELEGRAM_AUTOSTART == "1" startete.
Jetzt ist Live der Normalfall, sobald Telegram eingerichtet ist - ausser es wurde ausdruecklich auf "0"
gesetzt (/handy auto aus, Cloud-Webhook, Sandbox)."""
from assistant.app.controller import _soll_handy_live


def test_live_wenn_eingerichtet_und_nicht_abgeschaltet():
    assert _soll_handy_live(None, True, True) is True     # eingerichtet, nie konfiguriert -> jetzt live
    assert _soll_handy_live("1", True, True) is True      # /handy auto an


def test_rueckfrage_wenn_ausdruecklich_abgeschaltet():
    assert _soll_handy_live("0", True, True) is False     # /handy auto aus / Cloud / Sandbox


def test_rueckfrage_wenn_telegram_nicht_eingerichtet():
    assert _soll_handy_live(None, False, True) is False   # kein Bot-Token
    assert _soll_handy_live(None, True, False) is False   # kein gekoppeltes Handy
    assert _soll_handy_live("1", False, False) is False
