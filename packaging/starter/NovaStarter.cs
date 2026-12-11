// Nova-Starter (Ordner-Installation, ab 1.171) - die kleine KI-App.exe / KI.exe auf dem Desktop.
//
// Warum C#: Der Starter muss in Millisekunden da sein. Ein Python-Starter (PyInstaller-Einzeldatei) braucht
// allein fuers Auspacken ~0,6 s; dieses Programm ~0,03 s. Gebaut wird es mit dem C#-Compiler, der in jedem
// Windows steckt (.NET Framework 4.x) - siehe packaging/starter_bauen.py. Version und oeffentlicher Schluessel
// kommen beim Bauen aus dem Python-Code (Erzeugt.cs), damit es nur EINE Quelle gibt.
//
// Ablauf (dieselben Regeln wie assistant/ordnerinstallation.py):
//   1. Datenordner = Ordner dieser exe (wie frueher bei der grossen exe).
//   2. Programmversion waehlen: <Daten>\data\programm.json -> eigene Version -> neueste vorhandene.
//   3. %LOCALAPPDATA%\Nova\programm\<Version>\KI-App.exe bzw. KI.exe mit NOVA_DATEN + NOVA_STARTER starten.
//      KI-App: sofort fertig. KI.exe (Konsole): wartet und gibt den Exitcode weiter.
//   Noch keine Version da (erster Start)? Nova-Programm.zip der EIGENEN Version von GitHub laden, gegen
//   programm.sig pruefen (RSA-3072, Schluessel des Entwicklers - ohne gueltige Unterschrift wird NICHTS
//   installiert), sicher entpacken. Mit kleinem Fortschrittsfenster.
//   '--update-einspielen <neu> <ziel> <pid> [args]': Update-Helfer (wie assistant/austausch.py) - schreibt
//   einen neuen Starter in DIESELBE Datei (Verknuepfungen bleiben gueltig) und startet ihn.
//
// C# 5 (der Windows-Compiler kann nichts Neueres): keine $"..."-Texte, kein ?. usw.

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Web.Script.Serialization;
#if APP
using System.Drawing;
using System.Windows.Forms;
#endif

static partial class NovaStarter
{
    const string Repo = "GermanClaude/Selbst-lernende-KI";
    const string ZipName = "Nova-Programm.zip";
    const string SigName = "programm.sig";
    const string Marker = ".nova-fertig";
    const string AppExe = "KI-App.exe";
    const string TerminalExe = "KI.exe";
    static readonly byte[] Sha256Info = { 0x30, 0x31, 0x30, 0x0d, 0x06, 0x09, 0x60, 0x86, 0x48, 0x01, 0x65, 0x03,
                                          0x04, 0x02, 0x01, 0x05, 0x00, 0x04, 0x20 };
    static readonly Regex VersionsName = new Regex(@"^\d+(\.\d+){1,3}$");
#if APP
    static readonly bool IstApp = true;
#else
    static readonly bool IstApp = false;
#endif

    delegate void Melder(string text, int prozent);

    [STAThread]
    static int Main(string[] args)
    {
        string daten = null;
        try
        {
            if (args.Length > 0 && args[0] == "--update-einspielen")
                return Helfer(args);
            string starter = Process.GetCurrentProcess().MainModule.FileName;
            daten = DatenOrdner(Path.GetDirectoryName(starter));
            string wurzel = ProgrammWurzel();
            string version = Waehlen(daten, Version, wurzel);
            if (version == null)
            {
                Log(daten, "Keine Programmversion in " + wurzel + " - richte " + Version + " ein");
                version = EinrichtenMitAnzeige(Version, daten, wurzel);
                if (version == null)
                    return 1;
            }
            return Starten(starter, daten, wurzel, version);
        }
        catch (Exception ex)
        {
            Log(daten, "Fehler: " + ex);
            Melden("Nova konnte nicht starten:\n\n" + ex.Message);
            return 1;
        }
    }

    // ------------------------------------------------------------------ Orte und Versionen
    static string DatenOrdner(string exeDir)
    {
        DirectoryInfo eltern = Directory.GetParent(exeDir);
        if (eltern != null)
        {
            string p = eltern.FullName;
            if (Directory.Exists(Path.Combine(p, "config")) && !File.Exists(Path.Combine(exeDir, ".env")))
            {
                if (File.Exists(Path.Combine(p, ".env")))
                    return p;
                if (File.Exists(Path.Combine(Path.Combine(p, "config"), "settings.toml")) &&
                    !File.Exists(Path.Combine(Path.Combine(exeDir, "config"), "settings.toml")))
                    return p;
            }
        }
        return exeDir;
    }

    static string ProgrammWurzel()
    {
        string u = Environment.GetEnvironmentVariable("NOVA_PROGRAMM_ORDNER");
        if (!string.IsNullOrEmpty(u) && u.Trim().Length > 0)
            return u.Trim();
        string basis = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
        return Path.Combine(Path.Combine(basis, "Nova"), "programm");
    }

    static bool IstFertig(string ordner)
    {
        return File.Exists(Path.Combine(ordner, Marker)) && File.Exists(Path.Combine(ordner, AppExe)) &&
               File.Exists(Path.Combine(ordner, TerminalExe));
    }

    static List<string> Installierte(string wurzel)
    {
        List<string> aus = new List<string>();
        if (!Directory.Exists(wurzel))
            return aus;
        foreach (string d in Directory.GetDirectories(wurzel))
        {
            string n = Path.GetFileName(d);
            if (VersionsName.IsMatch(n) && IstFertig(d))
                aus.Add(n);
        }
        aus.Sort(delegate (string a, string b) { return new Version(b).CompareTo(new Version(a)); });
        return aus;
    }

    static string ZeigerLesen(string daten)
    {
        try
        {
            string text = File.ReadAllText(Path.Combine(Path.Combine(daten, "data"), "programm.json"));
            Match m = Regex.Match(text, "\"version\"\\s*:\\s*\"([0-9.]+)\"");
            if (m.Success && VersionsName.IsMatch(m.Groups[1].Value))
                return m.Groups[1].Value;
        }
        catch (Exception) { }
        return null;
    }

    static string Waehlen(string daten, string eigene, string wurzel)
    {
        List<string> vorhanden = Installierte(wurzel);
        string zeiger = ZeigerLesen(daten);
        if (zeiger != null && vorhanden.Contains(zeiger))
            return zeiger;
        if (vorhanden.Contains(eigene))
            return eigene;
        return vorhanden.Count > 0 ? vorhanden[0] : null;
    }

    // ------------------------------------------------------------------ Starten
    static int Starten(string starter, string daten, string wurzel, string version)
    {
        string exe = Path.Combine(Path.Combine(wurzel, version), IstApp ? AppExe : TerminalExe);
        ProcessStartInfo psi = new ProcessStartInfo(exe, RestDerBefehlszeile());
        psi.UseShellExecute = false;
        psi.WorkingDirectory = daten;
        UmgebungAufraeumen(psi);
        psi.EnvironmentVariables["NOVA_DATEN"] = daten;
        psi.EnvironmentVariables["NOVA_STARTER"] = starter;
        bool warten = !IstApp || !string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KI_SELBSTTEST"));
        if (!warten)
        {
            Process.Start(psi).Dispose();
            return 0;
        }
        try { Console.CancelKeyPress += delegate (object s, ConsoleCancelEventArgs a) { a.Cancel = true; }; }
        catch (Exception) { }   // Strg+C gehoert dem Programm, der Starter wartet nur
        using (Process p = Process.Start(psi))
        {
            p.WaitForExit();
            return p.ExitCode;
        }
    }

    static void UmgebungAufraeumen(ProcessStartInfo psi)
    {
        List<string> weg = new List<string>();
        foreach (DictionaryEntry e in psi.EnvironmentVariables)
        {
            string k = (string)e.Key;
            if (k.StartsWith("_pyi_", StringComparison.OrdinalIgnoreCase) ||
                k.StartsWith("_mei", StringComparison.OrdinalIgnoreCase))
                weg.Add(k);
        }
        foreach (string k in weg)
            psi.EnvironmentVariables.Remove(k);
        psi.EnvironmentVariables["PYINSTALLER_RESET_ENVIRONMENT"] = "1";
    }

    static string RestDerBefehlszeile()
    {
        string z = Environment.CommandLine.TrimStart();
        int i;
        if (z.StartsWith("\""))
        {
            i = z.IndexOf('"', 1);
            i = i < 0 ? z.Length : i + 1;
        }
        else
        {
            i = 0;
            while (i < z.Length && !char.IsWhiteSpace(z[i]))
                i++;
        }
        return z.Substring(i).TrimStart();
    }

    static string Quote(string a)
    {
        if (a.Length > 0 && a.IndexOfAny(new char[] { ' ', '\t', '"' }) < 0)
            return a;
        StringBuilder sb = new StringBuilder("\"");
        int bs = 0;
        foreach (char c in a)
        {
            if (c == '\\') { bs++; continue; }
            if (c == '"') { sb.Append('\\', bs * 2 + 1); sb.Append('"'); bs = 0; continue; }
            sb.Append('\\', bs);
            bs = 0;
            sb.Append(c);
        }
        sb.Append('\\', bs * 2);
        sb.Append('"');
        return sb.ToString();
    }

    // ------------------------------------------------------------------ Einrichten (erster Start)
    static WebClient NeuerClient()
    {
        WebClient wc = new WebClient();
        wc.Headers[HttpRequestHeader.UserAgent] = "Nova-Starter";
        wc.Encoding = Encoding.UTF8;
        return wc;
    }

    static string EinrichtenMitAnzeige(string version, string daten, string wurzel)
    {
#if APP
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KI_SELBSTTEST")))
        {
            Application.EnableVisualStyles();
            Fortschritt form = new Fortschritt();
            string fehler = null;
            string ergebnis = null;
            Thread t = new Thread(delegate ()
            {
                try { ergebnis = Einrichten(version, daten, wurzel, form.Setzen); }
                catch (Exception ex) { fehler = ex.Message; }
                form.Fertig();
            });
            t.IsBackground = true;
            form.Shown += delegate { t.Start(); };
            Application.Run(form);
            t.Join();
            if (fehler != null)
            {
                Log(daten, "Einrichten fehlgeschlagen: " + fehler);
                Melden("Nova konnte sich nicht einrichten:\n\n" + fehler + "\n\nDie aktuelle Version gibt es auch hier:\n" +
                       "https://github.com/" + Repo + "/releases");
                return null;
            }
            return ergebnis;
        }
#endif
        try
        {
            string v = Einrichten(version, daten, wurzel, delegate (string text, int prozent)
            {
                try { Console.Write("\r" + text.PadRight(72)); } catch (Exception) { }
            });
            try { Console.WriteLine(); } catch (Exception) { }
            return v;
        }
        catch (Exception ex)
        {
            try { Console.WriteLine(); } catch (Exception) { }
            Log(daten, "Einrichten fehlgeschlagen: " + ex.Message);
            Melden("Nova konnte sich nicht einrichten:\n\n" + ex.Message + "\n\nDie aktuelle Version gibt es auch hier:\n" +
                   "https://github.com/" + Repo + "/releases");
            return null;
        }
    }

    static string Einrichten(string version, string daten, string wurzel, Melder melden)
    {
        ServicePointManager.SecurityProtocol |= (SecurityProtocolType)3072;   // TLS 1.2
        melden("Suche das Programmpaket \u2026", 0);
        // Nur fuer Tests: woanders nach der Release-Liste schauen. Die Unterschriftspruefung bleibt IMMER.
        string quelle = Environment.GetEnvironmentVariable("NOVA_STARTER_QUELLE");
        string api = string.IsNullOrEmpty(quelle)
            ? "https://api.github.com/repos/" + Repo + "/releases/tags/v" + version : quelle;
        string json;
        try
        {
            using (WebClient wc = NeuerClient())
                json = wc.DownloadString(api);
        }
        catch (Exception ex)
        {
            throw new Exception("Ich erreiche GitHub gerade nicht (" + ex.Message + "). Ist das Internet an?");
        }
        string zipUrl = null, sigUrl = null;
        long groesse = 0;
        Dictionary<string, object> release = new JavaScriptSerializer().DeserializeObject(json) as Dictionary<string, object>;
        object assetsObj;
        if (release != null && release.TryGetValue("assets", out assetsObj) && assetsObj is object[])
        {
            foreach (object o in (object[])assetsObj)
            {
                Dictionary<string, object> a = o as Dictionary<string, object>;
                if (a == null || !a.ContainsKey("name") || !a.ContainsKey("browser_download_url"))
                    continue;
                string name = Convert.ToString(a["name"]);
                if (name == ZipName)
                {
                    zipUrl = Convert.ToString(a["browser_download_url"]);
                    if (a.ContainsKey("size") && a["size"] != null)
                        groesse = Convert.ToInt64(a["size"]);
                }
                else if (name == SigName)
                    sigUrl = Convert.ToString(a["browser_download_url"]);
            }
        }
        if (zipUrl == null || sigUrl == null)
            throw new Exception("Zu Version " + version + " gibt es (noch) kein unterschriebenes Programmpaket.");
        Directory.CreateDirectory(wurzel);
        string paket = Path.Combine(wurzel, version + ".download");
        try
        {
            byte[] huelle;
            using (WebClient wc = NeuerClient())
                huelle = wc.DownloadData(sigUrl);
            Herunterladen(zipUrl, paket, groesse, version, melden);
            melden("Pr\u00fcfe die Unterschrift des Entwicklers \u2026", 100);
            string grund = SignaturPruefen(paket, huelle, version);
            if (grund != null)
                throw new Exception("Das Programmpaket ist nicht in Ordnung (" + grund + ") - es wurde nichts installiert.");
            melden("Entpacke Nova (nur beim ersten Mal) \u2026", 100);
            Entpacken(paket, version, wurzel);
            Log(daten, "Programm " + version + " eingerichtet in " + Path.Combine(wurzel, version));
            return version;
        }
        finally
        {
            try { if (File.Exists(paket)) File.Delete(paket); } catch (Exception) { }
        }
    }

    static void Herunterladen(string url, string ziel, long groesse, string version, Melder melden)
    {
        ManualResetEvent fertig = new ManualResetEvent(false);
        Exception fehler = null;
        using (WebClient wc = NeuerClient())
        {
            wc.DownloadProgressChanged += delegate (object s, DownloadProgressChangedEventArgs e)
            {
                long gesamt = e.TotalBytesToReceive > 0 ? e.TotalBytesToReceive : Math.Max(1, groesse);
                int prozent = (int)Math.Min(99, e.BytesReceived * 100 / Math.Max(1, gesamt));
                melden("Lade Nova " + version + " herunter \u2026 " + (e.BytesReceived / 1048576) + " von " +
                       (gesamt / 1048576) + " MB", prozent);
            };
            wc.DownloadFileCompleted += delegate (object s, System.ComponentModel.AsyncCompletedEventArgs e)
            {
                fehler = e.Error;
                fertig.Set();
            };
            wc.DownloadFileAsync(new Uri(url), ziel);
            fertig.WaitOne();
        }
        if (fehler != null)
            throw new Exception("Der Download ging schief (" + fehler.Message + "). Bitte sp\u00e4ter noch einmal starten.");
    }

    // ------------------------------------------------------------------ Unterschrift (RSA PKCS#1 v1.5 / SHA-256)
    static string Sha256Datei(string datei)
    {
        using (SHA256 sha = SHA256.Create())
        using (FileStream fs = File.OpenRead(datei))
        {
            StringBuilder sb = new StringBuilder();
            foreach (byte b in sha.ComputeHash(fs))
                sb.Append(b.ToString("x2"));
            return sb.ToString();
        }
    }

    static string SignaturPruefen(string datei, byte[] huelle, string version)
    {
        Dictionary<string, object> d;
        try { d = new JavaScriptSerializer().DeserializeObject(Encoding.UTF8.GetString(huelle)) as Dictionary<string, object>; }
        catch (Exception) { return "Signaturdatei ist unlesbar"; }
        if (d == null)
            return "Signaturdatei hat ein unbekanntes Format";
        object fo;
        if (d.TryGetValue("format", out fo) && fo != null && Convert.ToInt32(fo) != 1)
            return "Signaturdatei hat eine neuere Format-Version";
        string erwartet = d.ContainsKey("sha256") ? Convert.ToString(d["sha256"]).Trim().ToLowerInvariant() : "";
        if (erwartet.Length != 64)
            return "Signaturdatei enthaelt keinen gueltigen SHA-256";
        string sv = d.ContainsKey("version") ? Convert.ToString(d["version"]).Trim() : "";
        if (sv.Length > 0 && sv != version)
            return "Signatur gilt fuer Version " + sv + ", nicht fuer " + version;
        byte[] sig;
        try { sig = Convert.FromBase64String(d.ContainsKey("sig") ? Convert.ToString(d["sig"]) : ""); }
        catch (Exception) { return "Signatur ist kein gueltiges Base64"; }
        if (!RsaOk(Encoding.ASCII.GetBytes(erwartet), sig))
            return "Signatur ist nicht vom Entwickler (oder die Datei wurde veraendert)";
        if (Sha256Datei(datei) != erwartet)
            return "Die Datei passt nicht zur Signatur (Download beschaedigt?)";
        return null;
    }

    static bool RsaOk(byte[] daten, byte[] sig)
    {
        BigInteger n = BigInteger.Parse("0" + OeffentlichN, System.Globalization.NumberStyles.HexNumber);
        byte[] nb = n.ToByteArray();
        int k = nb.Length - (nb[nb.Length - 1] == 0 ? 1 : 0);
        if (sig.Length != k)
            return false;
        byte[] le = new byte[k + 1];
        for (int i = 0; i < k; i++)
            le[i] = sig[k - 1 - i];
        BigInteger s = new BigInteger(le);
        if (s >= n)
            return false;
        byte[] mle = BigInteger.ModPow(s, 65537, n).ToByteArray();
        byte[] em = new byte[k];
        for (int i = 0; i < mle.Length; i++)
        {
            if (i < k)
                em[k - 1 - i] = mle[i];
            else if (mle[i] != 0)
                return false;
        }
        byte[] hash;
        using (SHA256 sha = SHA256.Create())
            hash = sha.ComputeHash(daten);
        int tlen = Sha256Info.Length + hash.Length;
        if (k < tlen + 11)
            return false;
        byte[] soll = new byte[k];
        soll[1] = 1;
        for (int i = 2; i < k - tlen - 1; i++)
            soll[i] = 0xff;
        Buffer.BlockCopy(Sha256Info, 0, soll, k - tlen, Sha256Info.Length);
        Buffer.BlockCopy(hash, 0, soll, k - hash.Length, hash.Length);
        int unterschied = 0;
        for (int i = 0; i < k; i++)
            unterschied |= em[i] ^ soll[i];
        return unterschied == 0;
    }

    // ------------------------------------------------------------------ Entpacken (mit Zip-Slip-Schutz)
    static void Entpacken(string paket, string version, string wurzel)
    {
        int pid = Process.GetCurrentProcess().Id;
        string tmp = Path.Combine(wurzel, version + ".neu-" + pid);
        if (Directory.Exists(tmp))
            Directory.Delete(tmp, true);
        Directory.CreateDirectory(tmp);
        string basis = Path.GetFullPath(tmp).TrimEnd(Path.DirectorySeparatorChar) + Path.DirectorySeparatorChar;
        try
        {
            using (ZipArchive zip = ZipFile.OpenRead(paket))
            {
                long summe = 0;
                foreach (ZipArchiveEntry e in zip.Entries)
                    summe += e.Length;
                if (summe > 3L * 1024 * 1024 * 1024)
                    throw new Exception("Das Programmpaket ist unplausibel gross.");
                foreach (ZipArchiveEntry e in zip.Entries)
                {
                    string name = e.FullName.Replace('/', Path.DirectorySeparatorChar);
                    if (name.Length == 0)
                        continue;
                    string ziel = Path.GetFullPath(Path.Combine(tmp, name));
                    if (!ziel.StartsWith(basis, StringComparison.OrdinalIgnoreCase))
                        throw new Exception("Unsicherer Pfad im Programmpaket: " + e.FullName);
                    if (name.EndsWith(Path.DirectorySeparatorChar.ToString()))
                    {
                        Directory.CreateDirectory(ziel);
                        continue;
                    }
                    Directory.CreateDirectory(Path.GetDirectoryName(ziel));
                    e.ExtractToFile(ziel, true);
                }
            }
            string inhalt = tmp;
            string[] dirs = Directory.GetDirectories(tmp);
            if (Directory.GetFiles(tmp).Length == 0 && dirs.Length == 1 && File.Exists(Path.Combine(dirs[0], AppExe)))
                inhalt = dirs[0];
            if (!File.Exists(Path.Combine(inhalt, AppExe)) || !File.Exists(Path.Combine(inhalt, TerminalExe)))
                throw new Exception("Im Programmpaket fehlen KI-App.exe/KI.exe.");
            File.WriteAllText(Path.Combine(inhalt, Marker), "{\"version\": \"" + version + "\", \"von\": \"starter\"}");
            string ziel2 = Path.Combine(wurzel, version);
            if (Directory.Exists(ziel2))
            {
                string alt = ziel2 + ".alt-" + pid;
                Directory.Move(ziel2, alt);
                try { Directory.Delete(alt, true); } catch (Exception) { }
            }
            Directory.Move(inhalt, ziel2);
        }
        finally
        {
            try { if (Directory.Exists(tmp)) Directory.Delete(tmp, true); } catch (Exception) { }
        }
    }

    // ------------------------------------------------------------------ Update-Helfer
    static int Helfer(string[] args)
    {
        if (args.Length < 4)
            return 2;
        string neu = args[1], ziel = args[2];
        int pid;
        int.TryParse(args[3], out pid);
        string root = Environment.GetEnvironmentVariable("KI_UPDATE_ORDNER");
        if (string.IsNullOrEmpty(root))
            root = Path.GetDirectoryName(ziel);
        WarteAufEnde(pid, 600);
        string wie = UeberschreibenAmPlatz(neu, ziel) ? "in dieselbe Datei" : null;
        if (wie == null && PerUmbenennen(neu, ziel))
            wie = "per Umbenennen (Ausweichweg)";
        if (wie != null)
        {
            Log(root, "Update eingespielt (" + wie + "): " + ziel);
            try { File.Delete(neu); } catch (Exception) { }
        }
        else
        {
            Log(root, "Update NICHT eingespielt - die bisherige Version bleibt: " + ziel);
            FehlschlagMerken(root, "Die neue Version konnte nicht eingesetzt werden (Datei gesperrt?). Die bisherige " +
                             "laeuft weiter - versuch es spaeter mit /update noch einmal.", Path.GetFileName(ziel));
            if (Lebt(pid))
                return 1;
        }
        StringBuilder rest = new StringBuilder();
        for (int i = 4; i < args.Length; i++)
        {
            if (rest.Length > 0)
                rest.Append(' ');
            rest.Append(Quote(args[i]));
        }
        ProcessStartInfo psi = new ProcessStartInfo(ziel, rest.ToString());
        psi.UseShellExecute = false;
        psi.WorkingDirectory = Path.GetDirectoryName(ziel);
        UmgebungAufraeumen(psi);
        psi.EnvironmentVariables["KI_NEUSTART_VON"] = (pid > 0 ? pid : Process.GetCurrentProcess().Id).ToString();
        try { Process.Start(psi).Dispose(); }
        catch (Exception ex)
        {
            Log(root, "Neustart ging nicht: " + ex.Message);
            return 1;
        }
        return wie != null ? 0 : 1;
    }

    static void WarteAufEnde(int pid, int sekunden)
    {
        if (pid <= 0)
            return;
        try
        {
            using (Process p = Process.GetProcessById(pid))
                p.WaitForExit(sekunden * 1000);
        }
        catch (Exception) { }   // schon beendet
    }

    static bool Lebt(int pid)
    {
        if (pid <= 0)
            return false;
        try
        {
            using (Process p = Process.GetProcessById(pid))
                return !p.HasExited;
        }
        catch (Exception) { return false; }
    }

    static bool UeberschreibenAmPlatz(string neu, string ziel)
    {
        if (!File.Exists(neu))
            return false;
        byte[] vorher = null;
        try { if (File.Exists(ziel)) vorher = File.ReadAllBytes(ziel); } catch (Exception) { }
        for (int i = 0; i < 60; i++)
        {
            bool angefangen = false;
            try
            {
                using (FileStream src = File.OpenRead(neu))
                using (FileStream dst = new FileStream(ziel, FileMode.OpenOrCreate, FileAccess.Write, FileShare.None))
                {
                    angefangen = true;
                    dst.SetLength(0);
                    src.CopyTo(dst);
                }
                if (new FileInfo(ziel).Length == new FileInfo(neu).Length)
                    return true;
            }
            catch (Exception)
            {
                if (angefangen && vorher != null)
                {
                    try { File.WriteAllBytes(ziel, vorher); } catch (Exception) { }
                }
            }
            Thread.Sleep(500);
        }
        return false;
    }

    static bool PerUmbenennen(string neu, string ziel)
    {
        string alt = ziel + ".alt";
        for (int i = 0; i < 10; i++)
        {
            try
            {
                if (File.Exists(alt))
                    File.Delete(alt);
                if (File.Exists(ziel))
                    File.Move(ziel, alt);
                File.Move(neu, ziel);
                return true;
            }
            catch (Exception)
            {
                try { if (!File.Exists(ziel) && File.Exists(alt)) File.Move(alt, ziel); } catch (Exception) { }
            }
            Thread.Sleep(500);
        }
        return false;
    }

    static void FehlschlagMerken(string root, string text, string exeName)
    {
        try
        {
            string pfad = Path.Combine(Path.Combine(root, "data"), "update.json");
            JavaScriptSerializer js = new JavaScriptSerializer();
            Dictionary<string, object> stand = null;
            if (File.Exists(pfad))
                stand = js.DeserializeObject(File.ReadAllText(pfad, Encoding.UTF8)) as Dictionary<string, object>;
            if (stand == null)
                stand = new Dictionary<string, object>();
            stand["einspielen_fehlgeschlagen"] = text;
            stand["fehlgeschlagen_exe"] = exeName;
            Directory.CreateDirectory(Path.GetDirectoryName(pfad));
            File.WriteAllText(pfad, js.Serialize(stand), new UTF8Encoding(false));
        }
        catch (Exception) { }
    }

    // ------------------------------------------------------------------ Kleinkram
    static void Log(string ordner, string text)
    {
        try
        {
            if (string.IsNullOrEmpty(ordner))
                return;
            string logs = Path.Combine(ordner, "logs");
            Directory.CreateDirectory(logs);
            File.AppendAllText(Path.Combine(logs, "starter.log"),
                               DateTime.Now.ToString("yyyy-MM-dd HH:mm:ss") + " " + text + Environment.NewLine,
                               new UTF8Encoding(false));
        }
        catch (Exception) { }
    }

    static void Melden(string text)
    {
#if APP
        if (string.IsNullOrEmpty(Environment.GetEnvironmentVariable("KI_SELBSTTEST")))
        {
            try { MessageBox.Show(text, "Nova", MessageBoxButtons.OK, MessageBoxIcon.Information); return; }
            catch (Exception) { }
        }
#endif
        try { Console.Error.WriteLine(text); } catch (Exception) { }
    }

#if APP
    sealed class Fortschritt : Form
    {
        readonly Label text = new Label();
        readonly ProgressBar balken = new ProgressBar();
        bool fertig;

        public Fortschritt()
        {
            Text = "Nova wird eingerichtet";
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            ClientSize = new Size(460, 104);
            TopMost = true;
            try { Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch (Exception) { }
            text.SetBounds(18, 14, 424, 40);
            text.Text = "Nova wird vorbereitet \u2026 (nur beim ersten Start)";
            balken.SetBounds(18, 62, 424, 20);
            balken.Minimum = 0;
            balken.Maximum = 100;
            Controls.Add(text);
            Controls.Add(balken);
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (!fertig)
            {
                e.Cancel = true;     // Einrichten laeuft weiter - nur verkleinern
                WindowState = FormWindowState.Minimized;
            }
            base.OnFormClosing(e);
        }

        public void Setzen(string t, int prozent)
        {
            try
            {
                if (!IsHandleCreated)
                    return;
                BeginInvoke((MethodInvoker)delegate
                {
                    text.Text = t;
                    balken.Value = Math.Max(0, Math.Min(100, prozent));
                });
            }
            catch (Exception) { }
        }

        public void Fertig()
        {
            try
            {
                BeginInvoke((MethodInvoker)delegate
                {
                    fertig = true;
                    Close();
                });
            }
            catch (Exception) { }
        }
    }
#endif
}
