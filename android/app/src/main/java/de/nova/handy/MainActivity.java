package de.nova.handy;

import android.Manifest;
import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import java.util.Locale;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Nova auf dem Handy: zeigt die Oberflaeche von Nova (laeuft in Termux, Befehl "nova").
 * Termux oeffnet diese App mit der Adresse inkl. Schluessel; die App merkt sie sich.
 * Laeuft Nova nicht, erscheint eine Hilfeseite (Termux oeffnen, nochmal versuchen, Adresse eingeben).
 * Nova kann auch in der Cloud laufen (https://...?t=...) - dann ist es egal, ob PC oder Termux laufen.
 * Zurueck-Taste auf der Startseite von Nova: Hilfeseite (Adresse wechseln); dort nochmal: App schliessen.
 * Handy-Steuerung (Nova bedient das Handy, auch wenn diese App zu ist): NovaSteuerung.java.
 */
public class MainActivity extends Activity {
    private static final int DATEI_WAHL = 7;
    private static final String HILFE = "file:///android_asset/hilfe.html";
    private WebView web;
    private SharedPreferences prefs;
    private ValueCallback<Uri[]> dateiRueckruf;
    // Die maechtige native Bruecke gibt es nur EINMAL und wird nur auf der lokalen Hilfeseite angehaengt.
    private final Bruecke bruecke = new Bruecke();

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        prefs = getSharedPreferences("nova", MODE_PRIVATE);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        // WebView-Haertung (Least-Privilege):
        s.setAllowFileAccess(false);                 // keine beliebigen file:// vom Geraet (Assets gehen trotzdem)
        s.setAllowContentAccess(false);              // kein content:// laden (Bild-Upload laeuft ueber den Dateiwaehler)
        s.setAllowFileAccessFromFileURLs(false);     // Hilfeseite darf nicht quer auf andere Dateien zugreifen
        s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);  // auf https-Seiten kein http nachladen
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        // Bruecke NICHT global anhaengen - nur die lokale Hilfeseite bekommt sie (siehe brueckeNur()).
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri ziel = req.getUrl();
                String gespeichert = prefs.getString("url", "");
                Uri nova = gespeichert.isEmpty() ? null : Uri.parse(gespeichert);
                // "Eigen" nur bei der lokalen Hilfeseite ODER exakt derselben Nova-Herkunft
                // (gleiches Schema + Host + Port). Das Schema MUSS passen, damit eine https-Cloud
                // nicht heimlich auf http heruntergestuft und in der WebView geladen wird.
                boolean eigen = "file".equals(ziel.getScheme())
                        || (nova != null && ziel.getHost() != null && ziel.getScheme() != null
                            && ziel.getHost().equals(nova.getHost())
                            && ziel.getScheme().equals(nova.getScheme())
                            && ziel.getPort() == nova.getPort());
                if (eigen) return false;
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW, ziel)); // fremde Links im Browser
                } catch (ActivityNotFoundException ignored) { }
                return true;
            }

            // Bewusst KEIN onReceivedSslError-Override: ein Zertifikatsfehler bricht so (sicher) ab,
            // statt ihn zu ignorieren. Fuer Handy/LAN wird http genutzt, die Cloud ist sauberes https.

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) zeigeHilfe();
            }
        });
        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> rueckruf, FileChooserParams p) {
                if (dateiRueckruf != null) dateiRueckruf.onReceiveValue(null);
                dateiRueckruf = rueckruf;
                Intent i = new Intent(Intent.ACTION_GET_CONTENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("image/*");
                i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
                try {
                    startActivityForResult(Intent.createChooser(i, "Bild wählen"), DATEI_WAHL);
                } catch (ActivityNotFoundException e) {
                    dateiRueckruf = null;
                    return false;
                }
                return true;
            }
        });
        setContentView(web);
        oeffne(getIntent());
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        oeffne(intent);
    }

    private void oeffne(Intent intent) {
        if (prefs.getBoolean("hoeren", false) && erlaubnisseDa()) {
            NovaStart.versuchen(this);          // App ist vorne: jetzt darf Android das Mikrofon starten
        }
        Uri d = intent != null ? intent.getData() : null;
        if (d != null && ("http".equals(d.getScheme()) || "https".equals(d.getScheme()))) {
            // Nur eine Adresse, die auf das Handy selbst zeigt (Termux: 127.0.0.1), aus dem Start-Intent
            // uebernehmen. Fremde/Internet-Adressen muessen ueber die Hilfeseite ("Verbinden") gesetzt
            // werden - sonst koennte jede App per `am start -d ...` Nova still auf einen fremden Server umbiegen.
            if (istLoopback(d.getHost())) prefs.edit().putString("url", d.toString()).apply();
        }
        String url = prefs.getString("url", "");
        if (url.isEmpty()) {
            zeigeHilfe();
        } else {
            brueckeNur(false);
            web.loadUrl(url);
        }
    }

    private static final int ERLAUBNIS = 9;

    private boolean erlaubnisseDa() {
        if (Build.VERSION.SDK_INT < 23) return true;
        return checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED;
    }

    private void erlaubnisseHolen() {
        if (Build.VERSION.SDK_INT < 23) return;
        String[] liste = Build.VERSION.SDK_INT >= 33
                ? new String[]{Manifest.permission.RECORD_AUDIO, Manifest.permission.POST_NOTIFICATIONS}
                : new String[]{Manifest.permission.RECORD_AUDIO};
        requestPermissions(liste, ERLAUBNIS);
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] rechte, int[] ergebnis) {
        super.onRequestPermissionsResult(code, rechte, ergebnis);
        if (code == ERLAUBNIS && erlaubnisseDa() && prefs.getBoolean("hoeren", false)) {
            NovaStart.versuchen(this);
        }
    }

    private void zeigeHilfe() {
        brueckeNur(true);
        web.loadUrl(HILFE);
    }

    /**
     * Haengt die native Bruecke NUR fuer die naechste Ladung an (Hilfeseite) oder entfernt sie (Remote-Seite).
     * Kernschutz: die maechtigen Methoden (verbinden/deinstallieren/Bedienungshilfe oeffnen) sind damit von
     * einer geladenen Remote-/Fremdseite aus gar nicht erst erreichbar. Die Remote-Nova-UI braucht sie nicht -
     * sie bringt ihr eigenes JS-Objekt "NovaApp" mit.
     * (add/removeJavascriptInterface wirken ab der naechsten Ladung - genau hier vor loadUrl aufgerufen.)
     */
    private void brueckeNur(boolean an) {
        if (an) web.addJavascriptInterface(bruecke, "NovaApp");
        else web.removeJavascriptInterface("NovaApp");
    }

    /** Ist gerade die lokale Hilfeseite offen? (nur im UI-Thread aufrufen) */
    private boolean hilfeAktiv() {
        String u = web.getUrl();
        return u != null && u.startsWith(HILFE);
    }

    /** Zeigt die Adresse auf das Handy selbst? (Termux laeuft auf 127.0.0.1) */
    private static boolean istLoopback(String host) {
        if (host == null) return false;
        String h = host.toLowerCase(Locale.ROOT);
        return h.equals("127.0.0.1") || h.equals("localhost") || h.equals("::1") || h.equals("[::1]");
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode != DATEI_WAHL || dateiRueckruf == null) {
            super.onActivityResult(requestCode, resultCode, data);
            return;
        }
        Uri[] ergebnis = null;
        if (resultCode == RESULT_OK && data != null) {
            if (data.getClipData() != null) {
                int n = data.getClipData().getItemCount();
                ergebnis = new Uri[n];
                for (int k = 0; k < n; k++) ergebnis[k] = data.getClipData().getItemAt(k).getUri();
            } else if (data.getData() != null) {
                ergebnis = new Uri[]{data.getData()};
            }
        }
        dateiRueckruf.onReceiveValue(ergebnis);
        dateiRueckruf = null;
    }

    @Override
    public void onBackPressed() {
        String jetzt = web.getUrl();
        boolean hilfe = jetzt == null || jetzt.startsWith("file:");
        if (!hilfe && web.canGoBack()) web.goBack();
        else if (!hilfe) zeigeHilfe();
        else super.onBackPressed();
    }

    /** Fuer die Hilfeseite: Termux oeffnen, nochmal versuchen, eine Adresse uebernehmen. */
    private class Bruecke {
        @JavascriptInterface
        public void termuxOeffnen() {
            runOnUiThread(() -> {
                Intent i = getPackageManager().getLaunchIntentForPackage("com.termux");
                if (i != null) startActivity(i);
                else startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://f-droid.org/packages/com.termux/")));
            });
        }

        @JavascriptInterface
        public void nochmal() {
            runOnUiThread(() -> oeffne(null));
        }

        /** Fuer die Hilfeseite: wohin die App gerade verbindet (ohne Schluessel). */
        @JavascriptInterface
        public String adresse() {
            String u = prefs.getString("url", "");
            if (u.isEmpty()) return "";
            Uri x = Uri.parse(u);
            return x.getScheme() + "://" + x.getHost() + (x.getPort() > 0 ? ":" + x.getPort() : "");
        }

        /** "Hey Nova" (NovaHoeren): {"an": bool, "wort": "...", "sprechen": bool, "app": bool} als JSON. */
        @JavascriptInterface
        public String hoerenStatus() {
            try {
                return new org.json.JSONObject().put("an", prefs.getBoolean("hoeren", false))
                        .put("wort", prefs.getString("wachwort", "Hey Nova"))
                        .put("sprechen", prefs.getBoolean("hoeren_sprechen", true))
                        .put("app", prefs.getBoolean("hoeren_app_oeffnen", true)).toString();
            } catch (org.json.JSONException e) {
                return "{}";
            }
        }

        @JavascriptInterface
        public void hoerenAn(boolean an) {
            prefs.edit().putBoolean("hoeren", an).apply();
            runOnUiThread(() -> {
                if (!an) {
                    NovaHoeren.stoppen(MainActivity.this);
                } else if (erlaubnisseDa()) {
                    NovaStart.versuchen(MainActivity.this);
                } else {
                    erlaubnisseHolen();
                }
            });
        }

        @JavascriptInterface
        public void wachwortSetzen(String wort) {
            String w = wort == null ? "" : wort.trim();
            if (w.length() < 4 || w.length() > 60) return;
            prefs.edit().putString("wachwort", w).apply();
        }

        @JavascriptInterface
        public void hoerenSprechen(boolean sprechen) {
            prefs.edit().putBoolean("hoeren_sprechen", sprechen).apply();
        }

        @JavascriptInterface
        public void deinstallieren() {
            runOnUiThread(() -> {
                if (!hilfeAktiv()) return;      // nur von der Hilfeseite (zusaetzlich zur Bruecken-Begrenzung)
                try {
                    startActivity(new Intent(Intent.ACTION_DELETE, Uri.parse("package:" + getPackageName())));
                } catch (ActivityNotFoundException ignored) { }
            });
        }

        /** Handy-Steuerung (NovaSteuerung): "aus", "pausiert" oder "an". */
        @JavascriptInterface
        public String steuerungStatus() {
            if (!NovaSteuerung.eingeschaltet(MainActivity.this)) return "aus";
            return prefs.getBoolean("steuern_pause", false) ? "pausiert" : "an";
        }

        @JavascriptInterface
        public void steuerungPausieren(boolean pause) {
            prefs.edit().putBoolean("steuern_pause", pause).apply();
        }

        /** Mitschau-Fenster (NovaFenster): "aus", "kein_recht" oder "an". */
        @JavascriptInterface
        public String fensterStatus() {
            if (!NovaFenster.an(MainActivity.this)) return "aus";
            return NovaFenster.erlaubt(MainActivity.this) ? "an" : "kein_recht";
        }

        @JavascriptInterface
        public void fensterEinschalten(boolean an) {
            prefs.edit().putBoolean("fenster", an).apply();
            runOnUiThread(() -> {
                if (!hilfeAktiv()) return;
                if (!an) {
                    NovaFenster.verbergen();
                } else if (!NovaFenster.erlaubt(MainActivity.this)) {
                    try {                              // Androids eigene Freigabe "Ueber anderen Apps anzeigen"
                        startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                                Uri.parse("package:" + getPackageName())));
                    } catch (ActivityNotFoundException ignored) { }
                } else {
                    NovaFenster.schritt(MainActivity.this, "Mitschau-Fenster an.");   // sofort sichtbar
                }
            });
        }

        /** Testanruf: laesst Nova in ~3 s auf diesem Handy klingeln (siehe docs/APP-ANRUF.md). */
        @JavascriptInterface
        public void testanruf() {
            String[] ziel = NovaSteuerung.basisUndSchluessel(prefs.getString("url", ""));
            if (ziel == null) return;
            new Thread(() -> {
                try {
                    AnrufNetz.aktion(ziel[0], ziel[1], new org.json.JSONObject().put("aktion", "testen"));
                } catch (Exception ignored) { }
            }, "nova-testanruf").start();
        }

        /** Klingel-Waechter (NovaWache): empfaengt Anrufe auch ohne Handy-Steuerung. "an" oder "aus". */
        @JavascriptInterface
        public String anrufWacheStatus() {
            return prefs.getBoolean("anruf_wache", false) ? "an" : "aus";
        }

        @JavascriptInterface
        public void anrufWache(boolean an) {
            prefs.edit().putBoolean("anruf_wache", an).apply();
            runOnUiThread(() -> {
                if (an) NovaWache.starten(MainActivity.this);
                else NovaWache.stoppen(MainActivity.this);
            });
        }

        @JavascriptInterface
        public void bedienungshilfeOeffnen() {
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS));
                } catch (ActivityNotFoundException ignored) { }
            });
        }

        @JavascriptInterface
        public void appInfoOeffnen() {
            runOnUiThread(() -> {
                try {
                    startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                            Uri.parse("package:" + getPackageName())));
                } catch (ActivityNotFoundException ignored) { }
            });
        }

        @JavascriptInterface
        public void verbinden(String adresse) {
            if (adresse == null) return;
            String a = adresse.trim();
            if (!(a.startsWith("http://") || a.startsWith("https://"))) return;
            runOnUiThread(() -> {
                if (!hilfeAktiv()) return;      // umschalten nur von der Hilfeseite aus
                prefs.edit().putString("url", a).apply();
                brueckeNur(false);
                web.loadUrl(a);
            });
        }
    }
}
