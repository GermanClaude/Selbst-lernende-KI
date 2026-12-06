# Nova-Handy: Release-Signierschluessel einmalig erzeugen (Windows / PowerShell).
#
# Dieses Skript fragt DICH nach einem Passwort. Das Passwort bleibt nur bei dir -
# es wird nirgends hochgeladen und niemandem gezeigt. Es landet nur lokal in der
# gitignorierten Datei  android/keystore.properties  (so braucht Gradle es zum Signieren).
#
# Aufruf (im Ordner android/):   powershell -ExecutionPolicy Bypass -File schluessel-erstellen.ps1
#
# WICHTIG: nova.keystore und keystore.properties NIE ins Git (stehen in .gitignore).
#          Sichere nova.keystore + Passwort gut - ohne sie sind keine echten Updates moeglich.

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
$keystore = Join-Path $root "nova.keystore"
$props    = Join-Path $root "keystore.properties"

Write-Host ""
Write-Host "=== Nova-Handy: Signierschluessel erzeugen ===" -ForegroundColor Cyan
Write-Host ""

# --- Schon vorhanden? Nicht ueberschreiben (wuerde die Signatur-Identitaet zerstoeren). ---
if (Test-Path $keystore) {
    Write-Host "ABBRUCH: $keystore existiert bereits." -ForegroundColor Yellow
    Write-Host "Es wird NICHT ueberschrieben (sonst waere der bisherige Schluessel weg und"
    Write-Host "bereits installierte Apps liessen sich nicht mehr per Update aktualisieren)."
    Write-Host "Wenn du wirklich neu erzeugen willst, loesche die Datei vorher von Hand."
    exit 1
}
if (Test-Path $props) {
    Write-Host "Hinweis: $props existiert bereits und wird ueberschrieben." -ForegroundColor Yellow
}

# --- keytool finden (JAVA_HOME -> PATH -> bekannter Adoptium-Pfad) ---
$keytool = $null
if ($env:JAVA_HOME -and (Test-Path (Join-Path $env:JAVA_HOME "bin\keytool.exe"))) {
    $keytool = Join-Path $env:JAVA_HOME "bin\keytool.exe"
}
if (-not $keytool) {
    $cmd = Get-Command keytool -ErrorAction SilentlyContinue
    if ($cmd) { $keytool = $cmd.Source }
}
if (-not $keytool) {
    $kandidat = Get-ChildItem "C:\Program Files\Eclipse Adoptium" -Filter keytool.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($kandidat) { $keytool = $kandidat.FullName }
}
if (-not $keytool) {
    Write-Host "ABBRUCH: keytool nicht gefunden. Bitte ein JDK installieren oder JAVA_HOME setzen." -ForegroundColor Red
    exit 1
}
Write-Host "keytool: $keytool"
Write-Host ""

# --- Passwort abfragen (verdeckt), zweimal zur Sicherheit ---
Write-Host "Vergib ein Passwort fuer den Schluessel (mind. 6 Zeichen). Merke es dir GUT -"
Write-Host "ohne dieses Passwort kannst du spaeter keine Updates mehr signieren."
$p1 = Read-Host "Passwort" -AsSecureString
$p2 = Read-Host "Passwort wiederholen" -AsSecureString

function Zu-Klartext($s) {
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}
$pw1 = Zu-Klartext $p1
$pw2 = Zu-Klartext $p2

if ($pw1 -ne $pw2) {
    Write-Host "ABBRUCH: Die beiden Passwoerter sind nicht gleich." -ForegroundColor Red
    exit 1
}
if ($pw1.Length -lt 6) {
    Write-Host "ABBRUCH: Das Passwort muss mindestens 6 Zeichen haben (keytool-Vorgabe)." -ForegroundColor Red
    exit 1
}

# --- Schluessel erzeugen (pkcs12, Alias nova, RSA 2048, ~27 Jahre gueltig) ---
Write-Host ""
Write-Host "Erzeuge $keystore ..." -ForegroundColor Cyan
& $keytool -genkeypair -v `
    -keystore $keystore -storetype pkcs12 `
    -alias nova -keyalg RSA -keysize 2048 -validity 10000 `
    -dname "CN=Nova, O=Nova, C=DE" `
    -storepass $pw1 -keypass $pw1
if ($LASTEXITCODE -ne 0) {
    Write-Host "ABBRUCH: keytool meldete einen Fehler." -ForegroundColor Red
    exit 1
}

# --- keystore.properties schreiben (lokal, gitignored) ---
$inhalt = @"
# Automatisch erzeugt von schluessel-erstellen.ps1 - NICHT ins Git (steht in .gitignore).
storeFile=nova.keystore
storeType=pkcs12
storePassword=$pw1
keyAlias=nova
keyPassword=$pw1
"@
Set-Content -Path $props -Value $inhalt -Encoding UTF8
Write-Host ""
Write-Host "Geschrieben: $props" -ForegroundColor Green

# --- Fingerabdruck zeigen (muss bei jedem Update GLEICH bleiben) ---
Write-Host ""
Write-Host "=== Fingerabdruck deines Schluessels (zur Kontrolle) ===" -ForegroundColor Cyan
& $keytool -list -v -keystore $keystore -alias nova -storepass $pw1 | Select-String "SHA256:|SHA1:|Gueltig|Valid"

# --- optional: Base64 fuer das GitHub-CI-Secret NOVA_KEYSTORE_B64 ---
$b64 = Join-Path $root "nova.keystore.b64.txt"
[Convert]::ToBase64String([IO.File]::ReadAllBytes($keystore)) | Set-Content -Path $b64 -Encoding ascii -NoNewline

Write-Host ""
Write-Host "FERTIG." -ForegroundColor Green
Write-Host ""
Write-Host "WICHTIG:" -ForegroundColor Yellow
Write-Host " * Sichere die Datei  nova.keystore  und dein Passwort an einem sicheren Ort (Backup!)."
Write-Host "   Ohne sie kannst du die App spaeter nicht mehr per Update aktualisieren."
Write-Host " * nova.keystore und keystore.properties gehoeren NIE ins Git (sind schon ausgeschlossen)."
Write-Host ""
Write-Host "Optional fuer die GitHub-Action (damit auch die Cloud-Builds echt signiert sind):"
Write-Host " * Secret NOVA_KEYSTORE_B64 = Inhalt von  nova.keystore.b64.txt"
Write-Host " * Secret NOVA_KEYSTORE_PASS = dein Passwort"
Write-Host "   (Wenn du das nicht brauchst, loesche nova.keystore.b64.txt wieder - enthaelt den Schluessel.)"
Write-Host ""
