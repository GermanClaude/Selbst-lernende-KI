"""Dauerhaftes Gedaechtnis / Lernen.

Die KI lernt nicht, indem ein neuronales Netz neu trainiert wird (das waere
weder lokal noch ueber Nacht moeglich). Stattdessen lernt sie wie ein Mensch,
der sich Dinge notiert: Sie speichert dauerhaft

  * Fakten & Vorlieben ueber dich ("mag keinen Kaffee", "Projektordner ist X"),
  * Korrekturen/Feedback ("nenn mich beim Vornamen"),
  * Gespraechs-Episoden (Kurz-Zusammenfassungen vergangener Sitzungen).

Dieses Wissen wird bei jedem Start in den System-Prompt geladen. So wird die KI
mit jeder Nutzung persoenlicher und treffsicherer - echtes, nachvollziehbares
Lernen, das du sogar in der Datenbank nachlesen und korrigieren kannst.
"""
from __future__ import annotations

import hashlib
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Fact:
    id: int
    category: str
    content: str
    importance: int
    created_at: float
    updated_at: float
    source: str


_SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    category    TEXT NOT NULL DEFAULT 'allgemein',
    content     TEXT NOT NULL,
    importance  INTEGER NOT NULL DEFAULT 3,
    created_at  REAL NOT NULL,
    updated_at  REAL NOT NULL,
    source      TEXT NOT NULL DEFAULT 'gespraech'
);
CREATE TABLE IF NOT EXISTS episodes (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    summary     TEXT NOT NULL,
    created_at  REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_facts_importance ON facts(importance DESC, updated_at DESC);
CREATE VIRTUAL TABLE IF NOT EXISTS facts_fts USING fts5(
    content, category, content='facts', content_rowid='id'
);
CREATE TRIGGER IF NOT EXISTS facts_ai AFTER INSERT ON facts BEGIN
    INSERT INTO facts_fts(rowid, content, category) VALUES (new.id, new.content, new.category);
END;
CREATE TRIGGER IF NOT EXISTS facts_ad AFTER DELETE ON facts BEGIN
    INSERT INTO facts_fts(facts_fts, rowid, content, category) VALUES('delete', old.id, old.content, old.category);
END;
CREATE TRIGGER IF NOT EXISTS facts_au AFTER UPDATE ON facts BEGIN
    INSERT INTO facts_fts(facts_fts, rowid, content, category) VALUES('delete', old.id, old.content, old.category);
    INSERT INTO facts_fts(rowid, content, category) VALUES (new.id, new.content, new.category);
END;
"""


def _datum_kurz(ts: float) -> str:
    """Zeitstempel -> 'TT.MM.JJJJ' (fuer 'seit wann weiss ich das'); leer, wenn kein gueltiges Datum."""
    try:
        if not ts or ts <= 0:
            return ""
        import datetime
        return datetime.datetime.fromtimestamp(float(ts)).strftime("%d.%m.%Y")
    except Exception:  # noqa: BLE001
        return ""


def _ist_regel(category: str, content: str) -> bool:
    """Eine Regel/Anweisung? (Kategorie 'regel' oder '[regel]' im Text.) Regeln duerfen nie fehlen."""
    cat = str(category or "").strip().lower()
    return cat in ("regel", "regeln") or "[regel]" in str(content or "").lower()


def _kurz(text: str, n: int = 70) -> str:
    """Kuerzt einen Inhalt fuer das Stichwortverzeichnis (ein Wort-Anfang reicht, Details holt das Werkzeug)."""
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


# Gespraechs-Zusammenfassungen im System-Prompt: je hoechstens so viele Zeichen. Voll waren es beim Owner
# ~4.000 Zeichen je Gespraech (21.000 fuer fuenf) - bei JEDER Anfrage mitgeschickt. Den vollen Text findet
# 'erinnern' (search_episodes).
EPISODE_PROMPT_ZEICHEN = 600


def _episode_kurz(text: str, n: int = EPISODE_PROMPT_ZEICHEN) -> str:
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[: n - 1].rstrip() + "\u2026"


def _locked(method):
    """Fuehrt die Methode unter dem Datenbank-Schloss aus (mehrere Threads)."""
    import functools

    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)

    return wrapper


_GRABSTEIN = "episode#"


def _episoden_grabstein(summary: str) -> str:
    return _GRABSTEIN + hashlib.sha256(str(summary or "").strip().encode("utf-8")).hexdigest()


class Memory:
    """Verwaltet das dauerhafte Wissen der KI in einer lokalen SQLite-Datei."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        # Die App greift aus mehreren Threads zu (Antwort, Fenster) - eine Verbindung,
        # durch ein Schloss geschuetzt.
        self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        self._lock = threading.RLock()
        self._conn.row_factory = sqlite3.Row
        self._has_fts = True
        try:
            self._conn.executescript(_SCHEMA)
        except sqlite3.OperationalError:
            # SQLite ohne FTS5: Schema ohne Volltextsuche anlegen.
            self._has_fts = False
            self._conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS facts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL DEFAULT 'allgemein',
                    content TEXT NOT NULL,
                    importance INTEGER NOT NULL DEFAULT 3,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL,
                    source TEXT NOT NULL DEFAULT 'gespraech'
                );
                CREATE TABLE IF NOT EXISTS episodes (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    summary TEXT NOT NULL,
                    created_at REAL NOT NULL
                );
                """
            )
        # Vergessene Fakten (fuer den Abgleich PC <-> Cloud: sonst kaemen sie von der anderen Seite zurueck)
        self._conn.execute("CREATE TABLE IF NOT EXISTS vergessen (content TEXT PRIMARY KEY, zeit REAL NOT NULL)")
        # Aus welchem Chat stammt eine Episode? (Chat-Gedaechtnis: "vergiss den Chat X" loescht dessen Episoden)
        spalten = {r[1] for r in self._conn.execute("PRAGMA table_info(episodes)").fetchall()}
        if "faden" not in spalten:
            self._conn.execute("ALTER TABLE episodes ADD COLUMN faden TEXT NOT NULL DEFAULT ''")
        self._conn.commit()
        self.faden_fn = None   # die App setzt: lambda -> id des aktiven Chats (neue Episoden merken sich den Chat)

    # -- Schreiben ----------------------------------------------------------
    @_locked
    def remember(
        self,
        content: str,
        category: str = "allgemein",
        importance: int = 3,
        source: str = "gespraech",
    ) -> int:
        """Speichert einen Fakt. Dubletten (gleicher Inhalt) werden aktualisiert."""
        content = content.strip()
        if not content:
            raise ValueError("Leerer Inhalt kann nicht gemerkt werden.")
        importance = max(1, min(5, int(importance)))
        now = time.time()
        existing = self._conn.execute(
            "SELECT id FROM facts WHERE content = ?", (content,)
        ).fetchone()
        if existing:
            self._conn.execute(
                "UPDATE facts SET importance=?, updated_at=?, category=?, source=? WHERE id=?",
                (importance, now, category, source, existing["id"]),
            )
            self._conn.commit()
            return int(existing["id"])
        cur = self._conn.execute(
            "INSERT INTO facts (category, content, importance, created_at, updated_at, source)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (category, content, importance, now, now, source),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    @_locked
    def forget(self, fact_id: int) -> bool:
        """Loescht einen Fakt anhand seiner ID."""
        row = self._conn.execute("SELECT content FROM facts WHERE id = ?", (fact_id,)).fetchone()
        cur = self._conn.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
        if row is not None:
            self._conn.execute("INSERT OR REPLACE INTO vergessen (content, zeit) VALUES (?, ?)",
                               (row["content"], time.time()))
        self._conn.commit()
        return cur.rowcount > 0

    # -- Abgleich (assistant/abgleich.py) -----------------------------------
    @_locked
    def exportieren(self, max_episoden: int = 1000) -> dict:
        """Alles Gelernte als einfache Daten (ohne IDs - die sind auf jedem Geraet anders)."""
        fakten = [{"content": r["content"], "category": r["category"], "importance": r["importance"],
                   "created_at": r["created_at"], "updated_at": r["updated_at"], "source": r["source"]}
                  for r in self._conn.execute("SELECT * FROM facts ORDER BY id")]
        episoden = [{"summary": r["summary"], "created_at": r["created_at"]} for r in self._conn.execute(
            "SELECT * FROM episodes ORDER BY created_at DESC LIMIT ?", (max_episoden,))][::-1]
        vergessen = [{"content": r["content"], "zeit": r["zeit"]}
                     for r in self._conn.execute("SELECT * FROM vergessen ORDER BY zeit")]
        return {"fakten": fakten, "episoden": episoden, "vergessen": vergessen}

    @_locked
    def importieren(self, daten: dict) -> dict:
        """Fuehrt Gelerntes von einem anderen Geraet hier ein. Neueres gewinnt; Vergessenes bleibt vergessen.
        Gibt zurueck, wie viel sich geaendert hat."""
        neu = geaendert = geloescht = episoden = 0
        for v in daten.get("vergessen") or []:
            inhalt, zeit = str(v.get("content") or ""), float(v.get("zeit") or 0)
            if not inhalt:
                continue
            alt = self._conn.execute("SELECT zeit FROM vergessen WHERE content = ?", (inhalt,)).fetchone()
            if alt is None or alt["zeit"] < zeit:
                self._conn.execute("INSERT OR REPLACE INTO vergessen (content, zeit) VALUES (?, ?)", (inhalt, zeit))
            if inhalt.startswith(_GRABSTEIN):          # geloeschte Zusammenfassung: auch hier weg
                for r in self._conn.execute("SELECT id, summary FROM episodes").fetchall():
                    if _episoden_grabstein(r["summary"]) == inhalt:
                        geloescht += self._conn.execute("DELETE FROM episodes WHERE id = ?", (r["id"],)).rowcount
                continue
            geloescht += self._conn.execute("DELETE FROM facts WHERE content = ? AND updated_at <= ?",
                                            (inhalt, zeit)).rowcount
        for f in daten.get("fakten") or []:
            inhalt = str(f.get("content") or "").strip()
            if not inhalt:
                continue
            aktuell = float(f.get("updated_at") or 0)
            weg = self._conn.execute("SELECT zeit FROM vergessen WHERE content = ?", (inhalt,)).fetchone()
            if weg is not None and weg["zeit"] >= aktuell:
                continue
            werte = (str(f.get("category") or "allgemein"), max(1, min(5, int(f.get("importance") or 3))),
                     aktuell, str(f.get("source") or "abgleich"))
            alt = self._conn.execute("SELECT id, updated_at FROM facts WHERE content = ?", (inhalt,)).fetchone()
            if alt is None:
                self._conn.execute(
                    "INSERT INTO facts (category, content, importance, created_at, updated_at, source)"
                    " VALUES (?, ?, ?, ?, ?, ?)",
                    (werte[0], inhalt, werte[1], float(f.get("created_at") or aktuell), werte[2], werte[3]))
                neu += 1
            elif alt["updated_at"] < aktuell:
                self._conn.execute("UPDATE facts SET category=?, importance=?, updated_at=?, source=? WHERE id=?",
                                   (*werte, alt["id"]))
                geaendert += 1
        for e in daten.get("episoden") or []:
            text, zeit = str(e.get("summary") or "").strip(), float(e.get("created_at") or 0)
            if text and self._conn.execute("SELECT 1 FROM vergessen WHERE content = ?",
                                           (_episoden_grabstein(text),)).fetchone() is not None:
                continue                               # hier geloescht: nicht wieder hereinholen
            if text and self._conn.execute("SELECT 1 FROM episodes WHERE summary = ? AND abs(created_at - ?) < 0.01",
                                           (text, zeit)).fetchone() is None:
                self._conn.execute("INSERT INTO episodes (summary, created_at) VALUES (?, ?)", (text, zeit))
                episoden += 1
        self._conn.commit()
        return {"neu": neu, "geaendert": geaendert, "geloescht": geloescht, "episoden": episoden}

    @_locked
    def fingerabdruck(self) -> tuple:
        """Billiger Stand: aendert sich, sobald etwas gelernt, geaendert oder vergessen wurde."""
        f = self._conn.execute("SELECT COUNT(*), COALESCE(MAX(updated_at), 0) FROM facts").fetchone()
        e = self._conn.execute("SELECT COUNT(*), COALESCE(MAX(created_at), 0) FROM episodes").fetchone()
        v = self._conn.execute("SELECT COUNT(*), COALESCE(MAX(zeit), 0) FROM vergessen").fetchone()
        return tuple(f) + tuple(e) + tuple(v)

    @_locked
    def add_episode(self, summary: str) -> int:
        summary = summary.strip()
        if not summary:
            return 0
        cur = self._conn.execute(
            "INSERT INTO episodes (summary, created_at, faden) VALUES (?, ?, ?)",
            (summary, time.time(), self.aktiver_faden()),
        )
        self._conn.commit()
        return int(cur.lastrowid)

    def aktiver_faden(self) -> str:
        fn = getattr(self, "faden_fn", None)
        try:
            return str(fn() or "") if callable(fn) else ""
        except Exception:  # noqa: BLE001
            return ""

    @_locked
    def episoden_vergessen(self, faden: str) -> int:
        """Alle Gespraechs-Zusammenfassungen aus einem Chat loeschen (Chat-Gedaechtnis "vergessen")."""
        faden = str(faden or "")
        if not faden:
            return 0
        cur = self._conn.execute("DELETE FROM episodes WHERE faden = ?", (faden,))
        self._conn.commit()
        return int(cur.rowcount or 0)

    @_locked
    def inhalte_vergessen(self, inhalte: list[str], seit: float = 0.0) -> int:
        """Fakten mit genau diesem Inhalt vergessen, die ab 'seit' entstanden sind (Nachrichten loeschen). Was schon
        vorher gemerkt war und nur aufgefrischt wurde, bleibt."""
        ids = []
        for inhalt in inhalte:
            ids += [r["id"] for r in self._conn.execute(
                "SELECT id FROM facts WHERE content = ? AND created_at >= ?", (str(inhalt), float(seit)))]
        return self._fakten_weg(ids)

    @_locked
    def fakten_im_zeitraum_vergessen(self, von: float, bis: float) -> int:
        """Im Gespraech gemerkte Fakten aus einem Zeitraum vergessen (wenn die Aufrufe selbst nicht mehr da sind)."""
        ids = [r["id"] for r in self._conn.execute(
            "SELECT id FROM facts WHERE source = 'gespraech' AND created_at >= ? AND created_at < ?",
            (float(von), min(float(bis), 1e12)))]
        return self._fakten_weg(ids)

    def _fakten_weg(self, ids: list[int]) -> int:
        jetzt = time.time()
        for fid in set(ids):
            row = self._conn.execute("SELECT content FROM facts WHERE id = ?", (fid,)).fetchone()
            self._conn.execute("DELETE FROM facts WHERE id = ?", (fid,))
            if row is not None:
                self._conn.execute("INSERT OR REPLACE INTO vergessen (content, zeit) VALUES (?, ?)",
                                   (row["content"], jetzt))
        self._conn.commit()
        return len(set(ids))

    @_locked
    def episoden_seit_vergessen(self, faden: str, seit: float) -> int:
        """Zusammenfassungen dieses Chats vergessen, die ab 'seit' geschrieben wurden (sie koennen Geloeschtes
        enthalten) - auch solche ohne Chat-Zuordnung (aeltere). Ein Grabstein (nur Pruefsumme, kein Text) verhindert, dass der Abgleich sie zurueckbringt."""
        rows = self._conn.execute("SELECT id, summary FROM episodes WHERE faden IN (?, '') AND created_at >= ?",
                                  (str(faden or ""), float(seit))).fetchall()
        jetzt = time.time()
        for r in rows:
            self._conn.execute("DELETE FROM episodes WHERE id = ?", (r["id"],))
            self._conn.execute("INSERT OR REPLACE INTO vergessen (content, zeit) VALUES (?, ?)",
                               (_episoden_grabstein(r["summary"]), jetzt))
        self._conn.commit()
        return len(rows)

    # -- Lesen --------------------------------------------------------------
    def _row_to_fact(self, row: sqlite3.Row) -> Fact:
        return Fact(
            id=row["id"],
            category=row["category"],
            content=row["content"],
            importance=row["importance"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            source=row["source"],
        )

    @_locked
    def top_facts(self, limit: int = 60) -> list[Fact]:
        """Die wichtigsten/aktuellsten Fakten - fuer den System-Prompt."""
        rows = self._conn.execute(
            "SELECT * FROM facts ORDER BY importance DESC, updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_fact(r) for r in rows]

    # Fakten, die IMMER voll in den Prompt gehoeren: Wichtigkeit 5 ("darf nie fehlen") und Regeln.
    _KRITISCH_WHERE = ("importance >= 5 OR lower(category) IN ('regel','regeln') "
                       "OR instr(lower(content), '[regel]') > 0")

    @_locked
    def kritische_fakten(self) -> list[Fact]:
        """Fakten, die immer vollstaendig mitmuessen: Wichtigkeit 5 oder Regeln (G3-Sicherheitsventil)."""
        rows = self._conn.execute(
            f"SELECT * FROM facts WHERE {self._KRITISCH_WHERE} ORDER BY importance DESC, updated_at DESC"
        ).fetchall()
        return [self._row_to_fact(r) for r in rows]

    @_locked
    def index_fakten(self, limit: int = 60) -> list[Fact]:
        """Die restlichen (nicht-kritischen) Fakten fuers Stichwortverzeichnis - wichtigste/neueste zuerst."""
        rows = self._conn.execute(
            f"SELECT * FROM facts WHERE NOT ({self._KRITISCH_WHERE}) "
            "ORDER BY importance DESC, updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [self._row_to_fact(r) for r in rows]

    @_locked
    def search(self, query: str, limit: int = 10) -> list[Fact]:
        """Durchsucht das Gedaechtnis nach einem Stichwort."""
        query = query.strip()
        if not query:
            return []
        if self._has_fts:
            try:
                rows = self._conn.execute(
                    "SELECT f.* FROM facts_fts fts JOIN facts f ON f.id = fts.rowid"
                    " WHERE facts_fts MATCH ? ORDER BY f.importance DESC LIMIT ?",
                    (query, limit),
                ).fetchall()
                return [self._row_to_fact(r) for r in rows]
            except sqlite3.OperationalError:
                pass
        rows = self._conn.execute(
            "SELECT * FROM facts WHERE content LIKE ? ORDER BY importance DESC LIMIT ?",
            (f"%{query}%", limit),
        ).fetchall()
        return [self._row_to_fact(r) for r in rows]

    @_locked
    def recent_episodes(self, limit: int = 5) -> list[str]:
        rows = self._conn.execute(
            "SELECT summary FROM episodes ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [r["summary"] for r in rows]

    @_locked
    def search_episodes(self, query: str, limit: int = 3, umfeld: int = 400) -> list[str]:
        """Sucht in den Gespraechs-Zusammenfassungen (neueste zuerst) und gibt je Treffer einen Ausschnitt
        rund um die Fundstelle zurueck - im System-Prompt stehen sie nur gekuerzt (Tempo)."""
        query = (query or "").strip()
        if not query:
            return []
        rows = self._conn.execute(
            "SELECT summary FROM episodes WHERE summary LIKE ? ORDER BY created_at DESC LIMIT ?",
            (f"%{query}%", limit)).fetchall()
        raus = []
        for r in rows:
            text = str(r["summary"] or "")
            pos = text.lower().find(query.lower())
            anfang, ende = max(0, pos - umfeld), min(len(text), pos + len(query) + umfeld)
            raus.append(("\u2026" if anfang else "") + text[anfang:ende].strip() + ("\u2026" if ende < len(text) else ""))
        return raus

    @_locked
    def count_facts(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) AS n FROM facts").fetchone()["n"])

    @_locked
    def ist_kritisch(self, fact_id: int) -> bool:
        """Ist Fakt `fact_id` eine kritische Notiz/Regel (Wichtigkeit 5 oder 'regel')? Fuer die Rueckfrage
        vor dem Loeschen (eine eingeschleuste Anweisung soll keine Schutz-Regel still entfernen koennen)."""
        row = self._conn.execute(
            "SELECT category, content, importance FROM facts WHERE id = ?", (int(fact_id),)).fetchone()
        if row is None:
            return False
        return int(row["importance"]) >= 5 or _ist_regel(row["category"], row["content"])

    # -- Fuer den Prompt ----------------------------------------------------
    @_locked
    def context_block(self, max_facts: int = 60, max_episodes: int = 5) -> str:
        """Formatiert das gespeicherte Wissen fuer den System-Prompt (Auftrag 11, "Gedaechtnis-Index").

        Statt alle Fakten voll auszuschreiben:
          * Kritische Fakten (Wichtigkeit 5, Regeln) kommen IMMER voll mit (G3-Sicherheitsventil).
          * Der Rest steht als kurzes Stichwortverzeichnis (G1) - den vollen Eintrag holt die KI bei
            Bedarf lokal mit dem Werkzeug 'erinnern <stichwort>' (G2/G4, kein extra Modellaufruf).
        Das bleibt im (zwischengespeicherten) System-Prompt stabil und waechst nicht mit jedem neuen Fakt
        ungebremst - anders als eine pro-Nachricht wechselnde Einblendung, die den Cache jedes Mal
        entwerten wuerde."""
        kritische = self.kritische_fakten()
        index = self.index_fakten(max_facts)
        episodes = self.recent_episodes(max_episodes)
        if not kritische and not index and not episodes:
            return "(Noch nichts gelernt - dies ist ein frueher Moment in unserer Beziehung.)"
        parts: list[str] = []
        if kritische:
            parts.append("Wichtiges ueber meinen Menschen und unsere Zusammenarbeit (immer dabei, mit Datum "
                         "seit wann ich es weiss):")
            for f in kritische:
                datum = _datum_kurz(getattr(f, "created_at", 0))
                suffix = f" (gemerkt am {datum})" if datum else ""
                marke = " [Regel]" if f.importance < 5 and _ist_regel(f.category, f.content) else ""
                parts.append(f"  - [{f.category}]{marke} {f.content}{suffix}")
        if index:
            parts.append("\nWeiteres in meinem Gedaechtnis - Stichwortverzeichnis. Passt ein Thema zur Frage, "
                         "hole den vollen Eintrag mit dem Werkzeug 'erinnern <stichwort>' (lokale Suche, kein "
                         "extra Modellaufruf):")
            for f in index:
                parts.append(f"  - [{_kurz(f.category, 30)}] {_kurz(f.content)}")
        if episodes:
            parts.append("\nWorum es in letzten Gespraechen ging (gekuerzt - Einzelheiten mit 'erinnern "
                         "<stichwort>'):")
            for e in episodes:
                parts.append(f"  - {_episode_kurz(e)}")
        return "\n".join(parts)

    @_locked
    def messung(self, max_facts: int = 60) -> dict:
        """G5: Was spart der Index? Zeichen des Index-Blocks gegen 'alle Fakten voll' (grobe Schaetzung,
        ~1 Token je 3-4 Zeichen). Rein informativ."""
        kritische = [self._row_to_fact(r) for r in self._conn.execute(
            f"SELECT * FROM facts WHERE {self._KRITISCH_WHERE} ORDER BY importance DESC, updated_at DESC")]
        index_rows = [self._row_to_fact(r) for r in self._conn.execute(
            f"SELECT * FROM facts WHERE NOT ({self._KRITISCH_WHERE}) "
            "ORDER BY importance DESC, updated_at DESC LIMIT ?", (max_facts,))]
        voll_zeichen = sum(len(f.category) + len(f.content) + 12 for f in kritische + index_rows)
        index_zeichen = sum(len(f.category) + len(f.content) + 12 for f in kritische)
        index_zeichen += sum(len(f.category) + len(_kurz(f.content)) + 8 for f in index_rows)
        gesamt = int(self._conn.execute("SELECT COUNT(*) AS n FROM facts").fetchone()["n"])
        return {"fakten_gesamt": gesamt, "kritische": len(kritische), "im_index": len(index_rows),
                "zeichen_voll": voll_zeichen, "zeichen_index": index_zeichen,
                "gespart_zeichen": max(0, voll_zeichen - index_zeichen)}

    @_locked
    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "Memory":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
