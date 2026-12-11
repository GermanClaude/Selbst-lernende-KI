"""Novas eigene deutsche Aussprache (Text -> Laute) - ohne espeak, ohne fremde Woerterbuecher.

Die Laute folgen der Lautschrift, mit der die Piper-Stimmen (Kerstin/Thorsten) trainiert wurden: IPA-Zeichen
einzeln, langes a = "a:" -> IPA "\u0251\u02d0", -er = "\u025c", eu = "\u0254\u00f8", Betonung "\u02c8" direkt vor dem betonten Vokal.

Aufbau:
  1. Woerterbuch (LEXIKON) fuer Funktionswoerter, Ausnahmen und haeufige Fremdwoerter - eigene Eintraege.
  2. Abkuerzungen in Grossbuchstaben werden buchstabiert (PDF -> pe-de-ef).
  3. Sonst Regeln: Vorsilben (be-, ge-, ver-, ab-, an-, auf- ...) und Nachsilben (-lich, -heit, -chen ...)
     abtrennen, die betonte Silbe bestimmen (Stamm, trennbare Vorsilbe oder Fremd-Endung wie -tion, -ieren),
     dann Buchstabe fuer Buchstabe mit Umgebung: Vokallaenge (offene Silbe, Dehnungs-h, Doppelkonsonant),
     unbetontes e -> Schwa, -er -> \u025c, ch nach a/o/u, sp/st am Anfang, Auslautverhaertung, -ig ...

Intern arbeiten die Regeln mit ASCII-Kuerzeln (aehnlich SAMPA, siehe _ZIEL); erst am Ende werden daraus die
IPA-Zeichen. Woerter intern: klein, Umlaute als Grossbuchstaben (ae -> 'A', oe -> 'O', ue -> 'U', sz -> 'S').
Python-Quelltext nur ASCII - IPA steht in _ZIEL als \\u-Escapes.
"""
from __future__ import annotations

import re
import unicodedata

# -- Kuerzel -> Laut-Zeichen der Stimme -------------------------------------------------------------------
_ZIEL = {
    "a": ["a"], "a:": ["\u0251", "\u02d0"], "E": ["\u025b"], "E:": ["\u025b", "\u02d0"], "e": ["e"],
    "e:": ["e", "\u02d0"], "@": ["\u0259"], "I": ["\u026a"], "i": ["i"], "i:": ["i", "\u02d0"],
    "O": ["\u0254"], "o": ["o"], "o:": ["o", "\u02d0"], "U": ["\u028a"], "u": ["u"], "u:": ["u", "\u02d0"],
    "Y": ["\u028f"], "y": ["y"], "y:": ["y", "\u02d0"], "9": ["\u0153"], "2": ["\u00f8"],
    "2:": ["\u00f8", "\u02d0"], "3": ["\u025c"], "6": ["\u0250"], "aI": ["a\u026a"], "aU": ["a\u028a"],
    "OY": ["\u0254", "\u00f8"], "eI": ["e\u026a"],
    "p": ["p"], "b": ["b"], "t": ["t"], "d": ["d"], "k": ["k"], "g": ["\u0261"], "f": ["f"], "v": ["v"],
    "s": ["s"], "z": ["z"], "S": ["\u0283"], "Z": ["\u0292"], "C": ["c", "\u0327"], "x": ["x"], "h": ["h"],
    "m": ["m"], "n": ["n"], "N": ["\u014b"], "l": ["l"], "j": ["j"], "r": ["r"], "R": ["\u027e"],
    "ts": ["t", "s"], "pf": ["p", "f"], "tS": ["t", "\u0283"], "dZ": ["d", "\u0292"], "w": ["w"],
    "'": ["\u02c8"], "%": ["\u02cc"],
}
_VOKALE_K = {"a", "a:", "E", "E:", "e", "e:", "@", "I", "i", "i:", "O", "o", "o:", "U", "u", "u:", "Y", "y", "y:",
             "9", "2", "2:", "3", "6", "aI", "aU", "OY", "eI"}
_SCHWACH = {"@", "3", "6"}

# -- Woerterbuch (eigene Eintraege; Umlaute als A/O/U, sz als S; Kuerzel mit Leerzeichen getrennt) -----------
# Funktionswoerter meist unbetont; "'" = Haupt-, "%" = Nebenbetonung.
_LEX_TEXT = """
und=U n t|oder=% o: d 3|aber=% a: b 3|denn=d E n|sondern=z O n d 3 n|doch=d O x|als=a l s|wie=v i:|wenn=% v E n
weil=% v aI l|dass=d a s|ob=O p|bis=b I s|der=d E R|die=d i:|das=d a s|dem=d e: m|den=d e: n|des=d E s
ein=aI n|eine=% aI n @|einen=% aI n @ n|einem=% aI n @ m|einer=% aI n 3|eines=% aI n @ s|kein=k aI n
keine=k aI n @|keinen=k aI n @ n|ich=I C|du=d u:|er=E R|sie=z i:|es=E s|wir=v i: R|ihr=i: R|mich=m I C
mir=m i: R|dich=d I C|dir=d i: R|sich=z I C|uns=U n s|euch=OY C|ihm=i: m|ihn=i: n|ihnen=% i: n @ n
mein=m aI n|meine=% m aI n @|meinen=% m aI n @ n|dein=d aI n|deine=% d aI n @|deinen=% d aI n @ n
sein=z aI n|seine=% z aI n @|seinen=% z aI n @ n|ihre=% i: r @|ihren=% i: r @ n|unser=% U n z 3
in=I n|im=I m|an=a n|am=a m|auf=aU f|aus=aU s|bei=b aI|beim=b aI m|mit=m I t|nach=n a: x|von=f O n
vom=f O m|vor=f % O R|zu=ts u:|zum=ts U m|zur=ts u: R|um=U m|durch=d U 6 C|gegen=g % e: g @ n
ohne=' o: n @|unter=% U n t 3|zwischen=ts v ' I S @ n|seit=z aI t|statt=S t ' a t|trotz=t r ' O ts
nicht=n ' I C t|nichts=n ' I C ts|nur=n ' u: R|noch=n ' O x|schon=S ' o: n|auch=aU x|so=z ' o:
sehr=z ' e: R|mehr=m % e: R|hier=h ' i: R|da=d a:|dort=d ' O R t|jetzt=j % E ts t|dann=d a n
wann=v ' a n|was=v ' a s|wer=v ' e: R|wo=v % o:|warum=v a r ' U m|wieso=v i: z ' o:|welche=v ' E l C @
ist=I s t|bin=b I n|bist=b I s t|sind=z I n t|war=v a: R|waren=v a: r @ n|hat=h a t|habe=h ' a: b @
haben=h ' a: b @ n|hast=h a s t|hatte=h ' a t @|wird=v % I R t|werden=v % E R d @ n|wurde=v % U 6 d @
kann=k % a n|kannst=k % a n s t|muss=m ' U s|musst=m ' U s t|soll=z O l|will=v I l|darf=d a R f
gibt=g ' i: p t|geht=g ' e: t|gehen=g ' e: @ n|gehe=g ' e: @|gerade=g @ r ' a: d @|gern=g ' E R n
gerne=g ' E R n @|gestern=g ' E s t 3 n|genug=g @ n ' u: k|geben=g ' e: b @ n|gebe=g ' e: b @
gegeben=g @ g ' e: b @ n|gelb=g ' E l p|geld=g ' E l t|gelten=g ' E l t @ n|wieder=v ' i: d 3
immer=' I m 3|alle=' a l @|alles=' a l @ s|viel=f ' i: l|viele=f ' i: l @|vielen=f ' i: l @ n|vier=f ' i: R
fertig=f ' E R t I C|ja=j ' a:|nein=n ' aI n|okay=o: k ' eI|ok=o: k ' eI|hallo=h a l ' o:|danke=d ' a N k @
bitte=b ' I t @|tag=t ' a: k|weg=v ' E k|wege=v ' e: g @|wegen=v ' e: g @ n|uhr=' u: R|nova=n ' o: v a:
novas=n ' o: v a: s|chef=S ' E f|chance=S ' a N s @|chat=tS ' E t|chats=tS ' E ts|app=' E p|apps=' E p s
update=' a p d eI t|updates=' a p d eI ts|download=d ' aU n l o: t|downloads=d ' aU n l o: ts
computer=k O m p j ' u: t 3|browser=b r ' aU z 3|handy=h ' E n d i:|team=t ' i: m|teams=t ' i: m s
cloud=k l ' aU t|server=s ' 9 r v 3|code=k ' o: t|codes=k ' o: ts|tool=t ' u: l|tools=t ' u: l s
link=l ' I N k|links=l ' I N k s|online=' O n l aI n|offline=' O f l aI n|email=' i: m eI l|mail=m ' eI l
mails=m ' eI l s|login=l O g ' I n|feedback=f ' i: t b E k|software=z ' O f t v E: R
hardware=h ' a: R t v E: R|website=v ' E p s aI t|desktop=d ' E s k t O p|laptop=l ' E p t O p
smartphone=s m ' a: R t f o: n|design=d i: z ' aI n|layout=l eI ' aU t|button=b ' a t @ n
tablet=t ' E p l @ t|account=@ k ' aU n t|passwort=p ' a s v O R t|discord=d ' I s k O R t
telegram=t ' e: l @ g r a m|whatsapp=v ' O ts E p|youtube=j ' u: t u: p|google=g ' u: g @ l
github=g ' I t h a p|windows=v ' I n d o: s|android=' E n d r OY t|iphone=' aI f o: n
premium=p r ' e: m i: U m|whisper=v ' I s p 3|vonage=v ' O n I tS|piper=p ' aI p 3|kokoro=k o: k ' o: r o:
claude=k l ' o: t|openai=' o: p @ n % eI % aI|gemini=d Z ' E m I n i:|jarvis=d Z ' a: R v I s
kerstin=k ' E R s t i: n|thorsten=t ' O R s t @ n|internet=' I n t 3 n E t|video=v ' i: d e: o:
videos=v ' i: d e: o: s|foto=f ' o: t o:|fotos=f ' o: t o: s|musik=m u: z ' i: k|kamera=k ' a m @ r a:
system=z Y s t ' e: m|systeme=z Y s t ' e: m @|problem=p r o: b l ' e: m|probleme=p r o: b l ' e: m @
programm=p r o: g r ' a m|programme=p r o: g r ' a m @|natur=n a t ' u: R|natUrlich=n a t ' y: R l I C
energie=e: n E R g ' i:|batterie=b a t @ r ' i:|familie=f a m ' i: l i: @|linie=l ' i: n i: @
grafik=g r ' a: f I k|technik=t ' E C n I k|physik=f y: z ' i: k|fabrik=f a b r ' i: k
datei=d a t ' aI|dateien=d a t ' aI @ n|ordner=' O R d n 3|nachricht=n ' a x r I C t
nachrichten=n ' a x r I C t @ n|sprache=S p r ' a: x @|sprachen=S p r ' a: x @ n|buch=b ' u: x
suche=z ' u: x @|suchen=z ' u: x @ n|sucht=z ' u: x t|hoch=h ' o: x|kuchen=k ' u: x @ n
besuch=b @ z ' u: x|versuch=f E R z ' u: x|versuchen=f E R z ' u: x @ n|zurUck=ts u: r ' Y k
heraus=h E r ' aU s|herum=h E r ' U m|hinaus=h I n ' aU s|herein=h E r ' aI n|hinein=h I n ' aI n
danach=d a n ' a x|dabei=d a: b ' aI|dafUr=d a: f ' y: R|damit=d a: m ' I t|davon=d a: f ' O n
darauf=d a r ' aU f|darum=d a r ' U m|daran=d a r ' a n|dazu=d a: ts ' u:|deshalb=d E s h ' a l p
vielleicht=f i: l ' aI C t|wirklich=v ' I R k l I C|jemand=j ' e: m a n t|niemand=n ' i: m a n t
etwas=' E t v a s|zusammen=ts u: z ' a m @ n|einfach=' aI n f a x|heute=h ' OY t @|morgen=m ' O R g @ n
abend=' a: b @ n t|abends=' a: b @ n ts|woche=v ' O x @|wochen=v ' O x @ n|mal=m a: l|einmal=' aI n m a: l
nochmal=n ' O x m a: l|erst=' e: R s t|erste=' e: R s t @|ersten=' e: R s t @ n|ende=' E n d @
antwort=' a n t v O R t|antworten=' a n t v O R t @ n|angst=' a N s t|auge=' aU g @|augen=' aU g @ n
apfel=' a p f @ l|oben=' o: b @ n|unten=' U n t @ n|vorne=f ' O R n @|hinten=h ' I n t @ n
rechts=r ' E C ts|neu=n ' OY|neue=n ' OY @|neuen=n ' OY @ n|neues=n ' OY @ s|erde=' e: R d @
eben=' e: b @ n|leben=l ' e: b @ n|beste=b ' E s t @|besten=b ' E s t @ n|besser=b ' E s 3
bett=b ' E t|berg=b ' E R k|bein=b ' aI n|beide=b ' aI d @|beiden=b ' aI d @ n|geist=g ' aI s t
gefUhl=g @ f ' y: l|gesicht=g @ z ' I C t|ganz=g % a n ts|ganze=g ' a n ts @|bus=b ' U s|plus=p l ' U s
man=m a n|fUr=f y: R|Uber=% y: b 3|ab=a p|bald=b ' a l t|klein=k l ' aI n|groS=g r ' o: s
groSe=g r ' o: s @|groSen=g r ' o: s @ n|strasSe=S t r ' a: s @|straSe=S t r ' a: s @|fuS=f ' u: s
spaS=S p ' a: s|weiS=v ' aI s|schlieSlich=S l ' i: s l I C|stimme=S t ' I m @|stimmen=S t ' I m @ n
per=p E R|vorher=f o: R h ' e: R|nachher=n a: x h ' e: R|nachdem=n a x d ' e: m|bisher=b I s h ' e: R
zuerst=ts u: ' e: R s t|zuletzt=ts u: l ' E ts t|zunAchst=ts u: n ' E: C s t|zuvor=ts u: f ' o: R
zumindest=ts u: m ' I n d @ s t|zufrieden=ts u: f r ' i: d @ n|Uberall=% y: b 3 ' a l|andere=' a n d @ r @
anderen=' a n d @ r @ n|anders=' a n d 3 s|anderer=' a n d @ r 3|anderes=' a n d @ r @ s
einige=' aI n I g @|einigen=' aI n I g @ n|einiges=' aI n I g @ s|weiterhin=v ' aI t 3 h % I n
insgesamt=' I n s g @ z a m t|jedoch=j e: d ' O x|sobald=z o: b ' a l t|sowie=z o: v ' i:
obwohl=O p v ' o: l|trotzdem=t r ' O ts d e: m|auSerdem=' aU s 3 d e: m|deswegen=d E s v ' e: g @ n
stattdessen=S t a t d ' E s @ n|ebenfalls=' e: b @ n f a l s|ungefAhr=' U n g @ f E: R
eigentlich=' aI g @ n t l I C|endlich=' E n t l I C|tAglich=t ' E: k l I C|mOglich=m ' 2: k l I C
mOglichst=m ' 2: k l I C s t|version=v E R z j ' o: n|versionen=v E R z j ' o: n @ n|vers=f ' E R s
verb=v ' E R p|lokal=l o: k ' a: l|normal=n O R m ' a: l|digital=d i: g i: t ' a: l|global=g l o: b ' a: l
total=t o: t ' a: l|ideal=i: d e: ' a: l|optimal=O p t i: m ' a: l|signal=z I g n ' a: l|kanal=k a n ' a: l
original=O r i: g i: n ' a: l|material=m a t e: r i: ' a: l|profil=p r o: f ' i: l|stil=S t ' i: l
telefon=t e: l e: f ' o: n|mikrofon=m i: k r o: f ' o: n|person=p E R z ' o: n|personen=p E R z ' o: n @ n
million=m I l j ' o: n|millionen=m I l j ' o: n @ n|region=r e: g j ' o: n|union=u: n j ' o: n
wichtig=v ' I C t I C|wichtige=v ' I C t I g @|einzeln=' aI n ts @ l n|eins=' aI n s|weiter=v ' aI t 3
geheim=g @ h ' aI m|gehirn=g @ h ' I R n|genau=g @ n ' aU|gemacht=g @ m ' a x t|gesagt=g @ z ' a: k t
erklArt=E R k l ' E: R t|ergebnis=E R g ' e: p n I s|ergebnisse=E R g ' e: p n I s @
direkt=d i: r ' E k t|direkte=d i: r ' E k t @|adresse=a d r ' E s @|adressen=a d r ' E s @ n
charakter=k a r ' a k t 3|minute=m i: n ' u: t @|minuten=m i: n ' u: t @ n|bevor=b @ f ' o: R
normale=n O R m ' a: l @|vater=f ' a: t 3|akku=' a k u:|komma=k ' O m a:|modi=m ' o: d i:
live=l ' aI f|german=d Z ' 9 R m @ n|legend=l ' E d Z @ n t|scan=s k ' E n|scans=s k ' E n s
holt=h ' o: l t|holen=h ' o: l @ n|zahlt=ts ' a: l t|malt=m ' a: l t|fehlt=f ' e: l t
paragraf=p a r a g r ' a: f|paragraph=p a r a g r ' a: f
wochenende=v ' O x @ n % E n d @|wochenenden=v ' O x @ n % E n d @ n
"""


def _lex_laden() -> dict[str, list[str]]:
    lex = {}
    for zeile in _LEX_TEXT.strip().splitlines():
        for eintrag in zeile.split("|"):
            if "=" in eintrag:
                wort, laute = eintrag.split("=", 1)
                lex[wort.strip()] = laute.split()
    return lex


LEXIKON = _lex_laden()


def _vorbereiten(wort: str) -> str:
    w = wort.lower().replace("\u00e4", "A").replace("\u00f6", "O").replace("\u00fc", "U").replace("\u00df", "S")
    w = unicodedata.normalize("NFKD", w)
    return "".join(c for c in w if c.isascii() and (c.isalpha() or c == "-"))


# -- Buchstabieren ----------------------------------------------------------------------------------------
_BUCHSTABEN = {
    "a": "a:", "b": "b e:", "c": "ts e:", "d": "d e:", "e": "e:", "f": "E f", "g": "g e:", "h": "h a:",
    "i": "i:", "j": "j O t", "k": "k a:", "l": "E l", "m": "E m", "n": "E n", "o": "o:", "p": "p e:",
    "q": "k u:", "r": "E R", "s": "E s", "t": "t e:", "u": "u:", "v": "f aU", "w": "v e:", "x": "I k s",
    "y": "Y p s i l O n", "z": "ts E t", "A": "E:", "O": "2:", "U": "y:",
}
_ALS_WORT = {"NASA", "AIDS", "LED", "LEDS", "PIN", "TAN", "UFO", "NATO", "ASCII", "DAX", "KITA", "ADAC", "OK",
             "NOVA", "WLAN", "GIF", "JPEG", "PNG", "ZIP", "RAM", "ROM", "EXE"}
_RE_HAT_VOKAL = re.compile("[aeiouyAEIOUY\u00e4\u00f6\u00fc\u00c4\u00d6\u00dc]")
_RE_NUR_BUCHSTABEN = re.compile("[^A-Za-z\u00c4\u00d6\u00dc\u00e4\u00f6\u00fc\u00df]")


def buchstabieren(wort: str) -> list[str]:
    laute: list[str] = []
    zeichen = [c for c in _vorbereiten(wort) if c in _BUCHSTABEN]
    for i, c in enumerate(zeichen):
        teile = _BUCHSTABEN[c].split()
        marke = "'" if i == len(zeichen) - 1 else "%"    # pe-de-EF
        vokal = next((j for j, t in enumerate(teile) if t in _VOKALE_K), 0)
        laute += teile[:vokal] + [marke] + teile[vokal:]
    return laute


def _ist_abkuerzung(wort: str) -> bool:
    buchst = _RE_NUR_BUCHSTABEN.sub("", wort)
    if not buchst or buchst.upper() in _ALS_WORT:
        return False
    if len(buchst) == 1:
        return buchst.lower() not in ("a", "o")
    if 2 <= len(buchst) <= 6 and buchst.isupper():
        klein = _vorbereiten(buchst)
        if klein in LEXIKON or (len(buchst) >= 5 and len(_RE_HAT_VOKAL.findall(buchst)) * 3 >= len(buchst)):
            return False          # NICHT, WICHTIG, AUCH: echte Woerter in Grossbuchstaben
        return True
    return 2 <= len(buchst) <= 4 and not _RE_HAT_VOKAL.search(buchst)


# -- Zerlegung ------------------------------------------------------------------------------------------
_VOR_UNBETONT = ["miss", "zer", "ver", "ent", "emp", "er", "be", "ge"]
_VOR_BETONT = ["zusammen", "voraus", "vorbei", "wieder", "heraus", "herein", "herum", "hinaus", "hinein",
               "entgegen", "nieder", "empor", "fort", "nach", "frei", "fest", "hoch", "weiter", "auf", "aus",
               "bei", "ein", "mit", "vor", "weg", "dar", "los", "ab", "an", "zu", "un", "ur", "um"]
# Untrennbar bei Verben/-ung (Stamm betont), sonst betont: uebersetzen vs. Uebersicht
_VOR_SCHWANKEND = ["hinter", "unter", "durch", "Uber", "wider"]
# Wortanfaenge, die keine Vorsilbe sind
_KEINE_VORSILBE = ("gegen", "gestern", "gelb", "geld", "gelt", "gern", "geist", "genre", "geo", "genie", "gene",
                   "best", "bess", "bett", "berg", "bein", "beid", "beer", "beet", "besen", "beton", "beta",
                   "erst", "erd", "ernst", "erb", "ente", "verti", "ander", "angst",
                   "anna", "ana", "anis", "anime", "antw", "abend", "abent", "aber", "abit", "auge", "augu",
                   "uni", "unix", "uran", "urin", "ural", "mitte", "mitt", "vorn", "vort", "dare", "darm",
                   "loss", "lose", "zuck", "zug", "zun", "zus", "zut", "zuv", "zul", "zuf", "einig",
                   "unser", "unten", "umb", "umi", "umr", "weger", "wegen", "eben", "ebenf", "emp",
                   "freit", "festiv", "hochz", "nachb", "nacht", "nachr", "beil", "beit", "beir", "beim",
                   "missi", "missio", "vorher", "zuerst", "zuletzt", "zusamm", "uber")
_NACH = [  # (Endung, Kuerzel, art) - mit Konsonant beginnende Nachsilben und haeufige Wortteile
    ("schaften", "S a f t @ n", "n"), ("schaft", "S a f t", "n"), ("heiten", "h aI t @ n", "n"),
    ("heit", "h aI t", "n"), ("keiten", "k aI t @ n", "n"), ("keit", "k aI t", "n"),
    ("lichen", "l I C @ n", "n"), ("licher", "l I C 3", "n"), ("liches", "l I C @ s", "n"),
    ("lichem", "l I C @ m", "n"), ("liche", "l I C @", "n"), ("lich", "l I C", "n"), ("chens", "C @ n s", "n"),
    ("chen", "C @ n", "n"), ("lein", "l aI n", "n"), ("nisse", "n I s @", "n"), ("nissen", "n I s @ n", "n"),
    ("nis", "n I s", "n"), ("samen", "z a: m @ n", "n"), ("same", "z a: m @", "n"), ("sam", "z a: m", "n"),
    ("baren", "b a: r @ n", "n"), ("bare", "b a: r @", "n"), ("bar", "b a: R", "n"),
    ("losen", "l o: z @ n", "n"), ("lose", "l o: z @", "n"), ("los", "l o: s", "n"),
    ("haft", "h a f t", "n"), ("haften", "h a f t @ n", "n"), ("voll", "f O l", "n"),
    ("weise", "v aI z @", "k"), ("zeuge", "ts OY g @", "k"), ("zeug", "ts OY k", "k"),
    ("werke", "v E R k @", "k"), ("werk", "v E R k", "k"), ("zeit", "ts aI t", "k"),
    ("zeiten", "ts aI t @ n", "k"), ("stelle", "S t E l @", "k"), ("stellen", "S t E l @ n", "k"),
    ("fenster", "f E n s t 3", "k"), ("seite", "z aI t @", "k"), ("seiten", "z aI t @ n", "k"),
    ("leiste", "l aI s t @", "k"), ("ordner", "O R d n 3", "k"), ("modus", "m o: d U s", "k"),
    ("dateien", "d a t aI @ n", "k"), ("datei", "d a t aI", "k"), ("programm", "p r o: g r a m", "k"),
    ("nachricht", "n a x r I C t", "k"), ("nachrichten", "n a x r I C t @ n", "k"),
    ("stimme", "S t I m @", "k"), ("sprache", "S p r a: x @", "k"), ("taste", "t a s t @", "k"),
    ("liste", "l I s t @", "k"), ("knopf", "k n O pf", "k"), ("bild", "b I l t", "k"), ("bilder", "b I l d 3", "k"),
    ("start", "S t a R t", "k"), ("starten", "S t a R t @ n", "k"), ("starts", "S t a R ts", "k"),
]
_NACH.sort(key=lambda e: -len(e[0]))
# betonte Fremd-Endungen: (Endung, Index des betonten Vokals von hinten, gezaehlt in Silbenkernen der Endung)
_FREMD = [("ationen", 2), ("ation", 1), ("itionen", 2), ("ition", 1), ("tionen", 2), ("tion", 1),
          ("sionen", 2), ("sion", 1), ("ieren", 2), ("ierst", 1), ("ierte", 2), ("ierten", 2), ("iert", 1),
          ("ierung", 2), ("ierungen", 3), ("itAt", 1), ("itAten", 2), ("tAt", 1), ("tAten", 2),
          ("ismus", 2), ("eien", 2), ("ei", 1), ("eur", 1), ("euren", 2), ("ell", 1), ("elle", 2),
          ("ellen", 2), ("enz", 1), ("anz", 1), ("ent", 1), ("enten", 2), ("ant", 1), ("anten", 2),
          ("ur", 1), ("uren", 2), ("ie", 1), ("ien", 1), ("ik", 1), ("al", 1), ("ale", 2), ("alen", 2),
          ("age", 2), ("ist", 1), ("isten", 2), ("istisch", 2), ("ismen", 2), ("iv", 1), ("ive", 2),
          ("iven", 2), ("ute", 2), ("uten", 2)]
_FREMD.sort(key=lambda e: -len(e[0]))
_FREMD_NUR_LANG = {"ent", "enten", "ant", "anten", "ur", "uren", "ie", "ien", "ik", "al", "ale", "alen", "age",
                   "ist", "isten", "ell", "elle", "ellen", "anz", "enz"}   # nur ab 3 Silben / mit Vorsicht
_IK_ERSTE = ("grafik", "technik", "logik", "panik", "chronik", "klinik", "keramik", "plastik", "mimik",
             "lyrik", "rhetorik", "statistik", "informatik", "mathematik", "elektronik", "mechanik", "ethik",
             "optik", "taktik", "kritik")


def _kerne(w: str) -> list[tuple[int, int]]:
    """Silbenkerne (Vokale/Doppellaute) als (Anfang, Ende)."""
    kerne = []
    i = 0
    while i < len(w):
        c = w[i]
        if c in "aeiouyAOU":
            zwei = w[i:i + 2]
            # i vor o/a in -ion/-ia ist ein j (Nation, Region)
            if c == "i" and i > 0 and w[i + 1:i + 2] in ("o", "a", "e") and w[i - 1] not in "aeiouyAOU" \
                    and re.match(r"i(on|onen|ell|elle|ellen|ar|al)$", w[i:]) and i > 1:
                i += 1
                continue
            if zwei in ("ei", "ai", "ey", "ay", "au", "eu", "Au", "ie", "aa", "ee", "oo"):
                kerne.append((i, i + 2))
                i += 2
                continue
            if c == "y" and (i == 0 and w[1:2] in "aeiou"):
                i += 1
                continue
            kerne.append((i, i + 1))
        i += 1
    return kerne


def _silben(w: str) -> int:
    return len(_kerne(w))


def zerlegen(w: str, verbartig: bool = False) -> list[tuple[str, str]]:
    """Wort -> Teile [(text, art)]: 'vu' Vorsilbe unbetont, 'vb' betont, 'vs' schwankend (Nebenbetonung),
    'st' Stamm, 'n' Nachsilbe, 'k' Wortteil mit Nebenbetonung."""
    vorne: list[tuple[str, str]] = []
    rest = w
    unbetont_da = False
    for _ in range(3):
        if rest.startswith(_KEINE_VORSILBE) and rest not in ("unser",):
            break
        gefunden = False
        for v in _VOR_SCHWANKEND + _VOR_BETONT + _VOR_UNBETONT:
            if not rest.startswith(v):
                continue
            nach = rest[len(v):]
            if len(nach) < 3 or _silben(nach) < 1:
                continue
            if v in _VOR_UNBETONT:
                if unbetont_da:
                    continue
                if v == "ge" and nach[0] in "aeiou" and nach[:2] not in ("ei", "au", "eu"):
                    continue      # ge-hen ist keine Vorsilbe (geh steht im Woerterbuch); be-enden schon
                if v == "er" and nach[0] in "aeiouAOU":
                    continue
                if v == "ge" and nach[0] == "h" and _silben(nach) < 2:
                    continue
            if v in ("un", "ur", "um") and (nach[0] in "aeiouAOU" or vorne):
                continue
            if vorne and vorne[-1][1] == "vu" and v not in ("an", "ab", "auf", "ein", "aus"):
                continue          # be-auf-tragen, ver-an-lassen ja; be-weg-ungen nein
            if len(vorne) >= 2:
                continue
            if v == "ein" and nach[0] in "aeiouAOU":
                continue
            art = "vu" if v in _VOR_UNBETONT else "vs" if v in _VOR_SCHWANKEND else "vb"
            if art == "vs":
                art = "vu2" if verbartig else "vb"
            if art == "vu":
                unbetont_da = True
            vorne.append((v, art))
            rest = nach
            gefunden = True
            break
        if not gefunden:
            break
    hinten: list[tuple[str, str]] = []
    for _ in range(3):
        gefunden = False
        for endung, _k, art in _NACH:
            if not rest.endswith(endung) or len(rest) - len(endung) < 2:
                continue
            stamm = rest[:-len(endung)]
            if _silben(stamm) < 1:
                continue
            if art in ("n", "k") and endung[0] not in "aeiouAOU":
                if stamm[-1] in "aeiouyAOU" and endung in ("chen", "chens", "lein", "nis", "nisse", "nissen"):
                    continue
                if stamm.endswith("s") and endung.startswith("ch"):
                    continue     # lO-schen, Ta-schen: kein -chen
                if stamm.endswith(("sc", "c")) and endung.startswith("h"):
                    continue
            hinten.insert(0, (endung, "n" if art == "v" else art))
            rest = stamm
            gefunden = True
            break
        if not gefunden:
            break
    teile = vorne + [(rest, "st")] + hinten
    return [t for t in teile if t[0]]


# -- Stamm -> Laute -------------------------------------------------------------------------------------
_LANG_VOR_CH = ("sprach", "sprAch", "brach", "stach", "buch", "such", "kuch", "tuch", "fluch", "hoch", "rach",
                "schmach", "spuk")
_KURZ = {"bus", "plus", "bis", "man", "mit", "hat", "was", "das", "es", "ob", "ab", "an", "am", "im", "in", "um",
         "von", "weg", "zum", "drin", "hin", "her", "dis", "pop", "top", "job", "tip", "bit", "web", "net", "set",
         "fit", "hit", "chip", "chat", "bot", "cop", "fan", "gas" if False else "", "ton" if False else ""}
_LANG_EINSILBER_MN = {"ton", "plan", "kran", "lohn", "zahn", "bahn", "schwan", "wahn", "kahn", "tran", "dom",
                      "rom", "scham", "gram", "schon", "nun", "kam", "nahm", "sam", "tun", "kran", "zoom", "film" if False else ""}
_KURZ_MN = {"un", "an", "in", "man", "von", "um", "am", "im", "dran", "hin", "drin", "bin", "fan", "van", "pin",
            "zum", "rum", "plan" if False else "", "kamin" if False else "", "team", "spam", "chin", "web"}
_ENDUNGEN = ("enden", "endes", "ende", "end", "eren", "erem", "erer", "eres", "erst", "erte", "erten", "ere",
             "ern", "ers", "ert", "est", "ens", "eln", "en", "em", "es", "et", "el", "er", "e")


_INNEN_SPST = ("speicher", "sprache", "spiel", "spur", "sperre", "spitze", "stelle", "stellung", "stufe",
               "steuer", "stimme", "start", "stand", "stUck", "strom", "strecke", "stunde", "stern", "stoff",
               "straSe", "stadt", "sturm", "stuhl", "stift", "stock", "struktur", "status", "station", "stopp",
               "streit", "stil", "spannung", "sprung", "spruch", "spalte", "speise", "sport", "stau", "steck",
               "stift", "stimm", "steig", "stell", "sprach", "spiel")


def _innen_s(t: str) -> set[int]:
    """Stellen im Wortinneren, an denen ein neuer Wortteil mit sp/st beginnt (dort sch-Laut)."""
    stellen = set()
    for teil in _INNEN_SPST:
        start = t.find(teil, 2)
        while start > 1:
            if t[start - 1] not in "aeiouyAOU" or t[start - 2:start] in ("ss",):
                stellen.add(start)
            start = t.find(teil, start + 1)
    return stellen


def _stamm_laute(t: str, stress_kern: int | None, fremd: bool) -> list[str]:
    """Buchstaben -> Kuerzel fuer einen Stamm (inkl. Beugungsendung). stress_kern = Index des betonten
    Silbenkerns (None = keiner)."""
    n = len(t)
    kerne = _kerne(t)
    kern_an = {a: (k, b) for k, (a, b) in enumerate(kerne)}
    # Beugungsendung abtrennen (fuer -e/-en/-er ...: dort ist e immer Schwa)
    endung_ab = n
    for e in _ENDUNGEN:
        if t.endswith(e) and len(t) - len(e) >= 2 and _silben(t[:-len(e)]) >= 1:
            endung_ab = n - len(e)
            break
    # Beugung -t/-st/-te nach b/d/g: Vokal lang wie in sa-gen (sagt, fragt, legt)
    lang_vor_bdg = bool(re.search(r"([aeiouAOU][bdg]|[AOU]f)(t|st|te|ten|tet|test)$", t))
    aus: list[str] = []
    i = 0
    innen_s = _innen_s(t)
    neben_kerne = {k for k, (a, _b) in enumerate(kerne) if any(x < a for x in innen_s) and
                   not any(x < kerne[k - 1][0] for x in innen_s if k > 0)} if innen_s else set()

    while i < n:
        c = t[i]
        vor = t[i - 1] if i > 0 else ""
        danach = t[i + 1] if i + 1 < n else ""
        rest = t[i:]
        if i in kern_an:
            k, ende = kern_an[i]
            kern = t[i:ende]
            betont = k == stress_kern
            neben = k in neben_kerne and not betont          # erster Kern eines inneren Wortteils (Kraft|stufe)
            nach = (k > stress_kern if stress_kern is not None else True) and not neben
            vorher = stress_kern is not None and k < stress_kern and not neben
            # Schwa nur in den letzten Silben (eigen-en, and-er-en), nicht vor -ung (Bewegung)
            spaet = k >= len(kerne) - 1 or (k == len(kerne) - 2 and not re.search(r"ung(en)?$", t))
            # Konsonanten bis zum naechsten Kern
            j = ende
            while j < n and j not in kern_an:
                j += 1
            kons = t[ende:j]
            offen = j < n and (len(kons) == 0 or (len(kons) == 1 and kons not in "x") or
                               (len(kons) == 2 and kons[0] in "bdgptkf" and kons[1] in "lr") or
                               kons in ("h", "ch" if False else ""))
            wortende = j >= n
            marke = ["'"] if betont else ["%"] if neben else []
            if len(kern) == 2:
                laut = {"ei": "aI", "ai": "aI", "ey": "aI", "ay": "aI", "au": "aU", "eu": "OY", "Au": "OY",
                        "ie": "i:", "aa": "a:", "ee": "e:", "oo": "o:"}[kern]
                if kern == "ie" and not betont and nach and wortende is False and kons == "n" and j >= n - 1:
                    laut = "i:"
                aus += marke + [laut]
                i = ende
                continue
            im_endung = i >= endung_ab
            # unbetontes e (nach der Betonung oder in der Endung) -> Schwa / -er -> 3
            be_ge = c == "e" and i > 0 and t[i - 1] in "bg" and (i < 2 or t[i - 2] not in "aeiouAOU") and \
                len(kons) == 1 and j < n and nach
            hiat = c == "e" and i > 0 and t[i - 1] in "aeiouyAOU" and nach    # Steu-e-rung, Feu-er
            if c == "e" and not betont and not neben and (im_endung or be_ge or hiat or
                                                         (nach and not fremd and spaet)):
                if kons.startswith("r") and (len(kons) >= 2 or wortende) and not (len(kons) >= 2 and kons[1] == "r"):
                    aus.append("3")
                    i = ende + 1
                    continue
                if not (kons[:2] in ("ss", "tt", "ll", "nn", "mm", "ck", "pp", "ff") and not im_endung):
                    aus.append("@")
                    i = ende
                    continue
            # Laenge
            if kons.startswith("h") and (len(kons) > 1 or wortende or j < n) and c != "y":
                lang = True
            elif kons == "S" or kons.startswith("S"):
                lang = True
            elif kons.startswith("ch") and len(kons) <= 4 and any(
                    t.startswith(x, max(0, i - len(x) + 3)) for x in _LANG_VOR_CH if x.endswith("ch")):
                lang = True               # Sprache, Buch, Sprach|steuerung
            elif kons == "ch":
                lang = False
            elif len(kons) == 0:
                lang = True
            elif offen:
                lang = True
            elif len(kons) == 1 and wortende:
                if betont and fremd and k > 0:
                    lang = kons not in "x" and t not in _KURZ
                elif betont:
                    if kons in "mn":
                        lang = t in _LANG_EINSILBER_MN or (_silben(t) == 1 and t not in _KURZ_MN)
                    else:
                        lang = t not in _KURZ and kons not in "x"
                else:
                    lang = False
            elif lang_vor_bdg and len(kons) == 2 and kons[0] in "bdgf" and kons[1] == "t" and betont:
                lang = True
            elif lang_vor_bdg and len(kons) == 3 and kons[0] in "bdg" and kons[1:] == "st" and betont:
                lang = True
            else:
                lang = False
            if not betont and not neben:
                if nach and spaet:
                    # nach der Betonung: kurz (Monat, Koenig); offenes Wortende lang (Foto, Akku, Komma)
                    lang = len(kons) == 0 and j >= n and c in "aiouyAOU"
                elif vorher:
                    # vor der Betonung (Fremdwoerter): offene Silbe gespannt (pro-, mu-, te-), a kurz
                    lang = lang and c in "eiouyOU"
            qual = {"a": ("a", "a:"), "e": ("E", "e:"), "i": ("I", "i:"), "o": ("O", "o:"), "u": ("U", "u:"),
                    "A": ("E", "E:"), "O": ("9", "2:"), "U": ("Y", "y:"), "y": ("Y", "y:")}[c]
            laut = qual[1] if lang else qual[0]
            if c == "y" and len(kons) == 0 and j >= n and not betont:
                laut = "i:"
            aus += marke + [laut]
            if kons.startswith("h") and lang and not (j < n and kons == "h" and False):
                i = ende + 1          # Dehnungs-h verschlucken
                continue
            i = ende
            continue
        # ---- Konsonanten ----
        am_anfang = i == 0
        if rest.startswith("sch"):
            aus.append("S"); i += 3; continue
        if rest.startswith("chs") and not rest.startswith("chst"):
            aus += ["k", "s"]; i += 3; continue
        if rest.startswith("ch"):
            if am_anfang:
                aus.append("k" if t[2:3] in ("a", "o", "u", "r", "l") else "S" if t[2:3] == "e" and fremd else "C")
            elif vor in "aou" and t[max(0, i - 2):i] not in ("eu", "Au", "ei", "ai"):
                aus.append("x")
            else:
                aus.append("C")
            i += 2
            continue
        if c == "c":
            if danach == "k":
                aus.append("k"); i += 2; continue
            aus.append("ts" if danach in ("e", "i", "y", "A") else "k"); i += 1; continue
        if rest.startswith("qu"):
            aus += ["k", "v"]; i += 2; continue
        if rest.startswith("ph"):
            aus.append("f"); i += 2; continue
        if rest.startswith("th"):
            aus.append("t"); i += 2; continue
        if rest.startswith("dt"):
            aus.append("t"); i += 2; continue
        if rest.startswith("tz"):
            aus.append("ts"); i += 2; continue
        if rest.startswith("pf"):
            aus.append("pf"); i += 2; continue
        if rest.startswith("ng"):
            aus.append("N"); i += 2; continue
        if rest.startswith("nk"):
            aus += ["N", "k"]; i += 2; continue
        if c == "t" and danach == "i" and i > 0 and re.match(r"ti(on|onen|ell|elle|ellen|al|ent)$", rest):
            aus += ["ts", "j"]; i += 2; continue
        if c in "sl" and danach == "i" and i > 0 and re.match(r"[sl]i(on|onen)$", rest):
            aus += (["z", "j"] if c == "s" and vor in "aeiouAOUrln" else ["s", "j"] if c == "s" else ["l", "j"])
            i += 2
            continue
        if c == "s":
            if rest.startswith("ss") and i + 1 in innen_s:
                aus.append("s"); i += 1; continue          # Arbeits|speicher: erstes s gehoert nach vorn
            if rest.startswith("ss"):
                aus.append("s"); i += 2; continue
            if (am_anfang or i in innen_s) and danach in ("p", "t"):
                aus.append("S"); i += 1; continue
            if danach and danach in "aeiouyAOU" and (am_anfang or vor in "aeiouyAOUlmnr"):
                aus.append("z"); i += 1; continue
            aus.append("s"); i += 1; continue
        if c == "S":
            aus.append("s"); i += 1; continue
        if c == "z":
            aus.append("ts"); i += (2 if danach == "z" else 1); continue
        if c == "x":
            aus += ["k", "s"]; i += 1; continue
        if c == "v":
            if i + 1 >= n:
                aus.append("f")
            elif fremd or (not am_anfang and vor in "aeiouAOUlnr") or (am_anfang and re.match(
                    r"v(i[^e]|e[^r]|a(?!ter)|u)", t)):
                aus.append("v")
            else:
                aus.append("f")
            i += 1
            continue
        if c == "w":
            aus.append("v"); i += 1; continue
        if c == "j":
            aus.append("j"); i += 1; continue
        if c == "y":
            aus.append("j"); i += 1; continue
        if c == "h":
            if am_anfang or (vor and vor not in "aeiouyAOU"):
                aus.append("h")
            i += 1
            continue
        if c == "r":
            if danach == "r":
                i += 1
                continue
            if danach and danach in "aeiouyAOU":
                aus.append("r")
            elif aus and aus[-1] == "U" and danach:
                aus.append("6")
            elif aus and aus[-1] in _VOKALE_K:
                aus.append("R")
            else:
                aus.append("r")
            i += 1
            continue
        if c in "bdg":
            if danach == c:
                i += 1
                continue
            if c == "g" and vor == "i" and aus[-1:] == ["I"] and re.match(r"g(t|st|s|te|ten|keit|keiten)?$", rest):
                aus.append("C")              # -ig -> ich
                i += 1
                continue
            stimmlos = (i + 1 >= n) or (danach not in "aeiouyAOUlrnj")
            aus.append({"b": "p", "d": "t", "g": "k"}[c] if stimmlos else c)
            i += 1
            continue
        if c in "ptkfmnl":
            if danach == c:
                i += 1
                continue
            aus.append(c)
            i += 1
            continue
        i += 1
    return aus


def _betonter_kern(t: str) -> tuple[int, bool]:
    """(Index des betonten Silbenkerns im Stamm, Fremdwort?)."""
    kerne = _kerne(t)
    if not kerne:
        return 0, False
    silben = len(kerne)
    if t.endswith("isch") and silben >= 3 and not t.endswith(("ische", "isches")):
        return silben - 2, True
    if re.search(r"isch(e|en|er|es|em)?$", t) and silben >= 4:
        return silben - (2 if t.endswith("isch") else 3), True
    if t.startswith(_IK_ERSTE):
        return 0, True
    for endung, von_hinten in _FREMD:
        if not t.endswith(endung) or len(t) <= len(endung) + 1:
            continue
        if endung in _FREMD_NUR_LANG and silben < 3 and endung not in ("ie", "ik", "ur", "al", "ell"):
            continue
        if endung in ("al", "ale", "alen") and re.search(
                r"(ein|zwei|drei|vier|fUnf|manch|noch|viel|dies|jedes|aller|erst|letzt|zehn|hundert|tausend)"
                r"mal(e|en)?$", t):
            continue
        if endung in ("ute", "uten") and not t.endswith(("minute", "minuten", "absolute", "attribute")):
            continue
        if endung in ("iv", "ive", "iven") and silben < 2:
            continue
        if endung in ("ent", "enten") and not re.search(r"(ment|dent|zent|nent|tent|sent|vent)(en)?$", t):
            continue
        if endung in ("ie", "ien") and (silben < 2 or t.endswith(("lie", "nie", "rie", "ien")) and silben < 3):
            continue
        if endung == "ei" and silben < 2:
            continue
        if endung in ("ur", "uren") and not re.search(r"(atur|ektur|itur|ktur|ur)(en)?$", t):
            continue
        return max(0, silben - von_hinten), True
    return 0, False


def wort_kuerzel(wort: str) -> list[str]:
    """Ein Wort (wie im Text, mit Gross-/Kleinschreibung) -> Liste von Kuerzeln mit Betonung."""
    if not wort:
        return []
    if "-" in wort.strip("-"):
        aus: list[str] = []
        for teil in [x for x in wort.split("-") if x]:
            aus += wort_kuerzel(teil)
        return aus
    if _ist_abkuerzung(wort):
        return buchstabieren(wort)
    w = _vorbereiten(wort).replace("-", "")
    if not w:
        return []
    if w in LEXIKON:
        return list(LEXIKON[w])
    verbartig = wort[:1].islower() and bool(re.search(r"(en|t|st|te|ten|ung|ungen|e)$", w)) or \
        bool(re.search(r"(ung|ungen)$", w))
    teile = zerlegen(w, verbartig)
    # Hauptbetonung: erste betonte Vorsilbe, sonst der Stamm
    haupt = next((j for j, (_t, a) in enumerate(teile) if a == "vb"), None)
    if haupt is None:
        haupt = next((j for j, (_t, a) in enumerate(teile) if a == "st"), 0)
    aus = []
    for j, (t, art) in enumerate(teile):
        if art == "vu":
            aus += {"be": ["b", "@"], "ge": ["g", "@"], "ver": ["f", "E", "R"], "zer": ["ts", "E", "R"],
                    "er": ["E", "R"], "ent": ["E", "n", "t"], "emp": ["E", "m", "p"],
                    "miss": ["m", "I", "s"]}[t]
            continue
        if art in ("n", "k"):
            laute = next(k for e, k, _a in _NACH if e == t).split()
            if art == "k":
                kv = next((x for x, l in enumerate(laute) if l in _VOKALE_K and l not in _SCHWACH), None)
                if kv is not None:
                    laute = laute[:kv] + ["%"] + laute[kv:]
            aus += laute
            continue
        if t in LEXIKON and art in ("st", "vb"):
            laute = [x for x in LEXIKON[t] if x not in ("'", "%")]
            kv = next((x for x, l in enumerate(laute) if l in _VOKALE_K and l not in _SCHWACH), None)
            if kv is not None:
                laute = laute[:kv] + (["'"] if j == haupt else ["%"]) + laute[kv:]
            aus += laute
            continue
        if art == "st":
            kern, fremd = _betonter_kern(t)
            laute = _stamm_laute(t, kern, fremd)
            if j != haupt:
                laute = ["%" if x == "'" else x for x in laute]
            aus += laute
            continue
        # Vorsilben vb/vu2: wie ein kleiner Stamm
        laute = _stamm_laute(t, 0, False)
        if art == "vu2" or j != haupt:
            laute = ["%" if x == "'" else x for x in laute]
        aus += laute
    if "'" not in aus:
        k = next((x for x, l in enumerate(aus) if l == "%"), None)
        if k is not None:
            aus[k] = "'"
        else:
            k = next((x for x, l in enumerate(aus) if l in _VOKALE_K and l not in _SCHWACH), None)
            if k is not None:
                aus = aus[:k] + ["'"] + aus[k:]
    return aus


# -- Saetze ----------------------------------------------------------------------------------------------
_SATZZEICHEN = {",", ".", "!", "?", ":", ";"}
_RE_TOKEN = re.compile(r"[A-Za-z\u00c0-\u024f]+(?:[-'][A-Za-z\u00c0-\u024f]+)*|[,.!?:;]")


def in_laute(kuerzel: list[str]) -> list[str]:
    aus: list[str] = []
    for k in kuerzel:
        aus += _ZIEL.get(k, [])
    return aus


def saetze_in_lauten(text: str) -> list[list[str]]:
    """Fertig aufbereiteter Text (nova_text.normalisieren) -> Saetze als Listen von Laut-Zeichen."""
    saetze: list[list[str]] = []
    aktuell: list[str] = []
    for tok in _RE_TOKEN.findall(text or ""):
        if tok in _SATZZEICHEN:
            while aktuell and aktuell[-1] == " ":
                aktuell.pop()
            if not aktuell:
                continue
            aktuell.append(tok)
            if tok in ".!?":
                saetze.append(aktuell)
                aktuell = []
            else:
                aktuell.append(" ")
            continue
        laute = in_laute(wort_kuerzel(tok))
        if not laute:
            continue
        if aktuell and aktuell[-1] != " ":
            aktuell.append(" ")
        aktuell += laute
    while aktuell and aktuell[-1] == " ":
        aktuell.pop()
    if aktuell:
        saetze.append(aktuell)
    return saetze


def lautschrift(text: str) -> str:
    """Zum Pruefen: Text -> IPA-Zeichenkette."""
    return " | ".join("".join(s) for s in saetze_in_lauten(text))
