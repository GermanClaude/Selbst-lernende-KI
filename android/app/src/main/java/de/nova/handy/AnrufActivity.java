package de.nova.handy;

import android.app.Activity;
import android.app.KeyguardManager;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.media.AudioAttributes;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;
import android.os.VibratorManager;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Locale;

/**
 * Vollbild-Anruf-Bildschirm (App-Anruf, siehe docs/APP-ANRUF.md). Klingelt (Ton + Vibration, auch ueber dem
 * Sperrbildschirm), bietet Annehmen/Ablehnen, danach das Gespraech: Android SpeechRecognizer hoert zu, der
 * erkannte Text geht per "sagen" an Nova, die Antwort kommt Satz fuer Satz und wird mit Android TextToSpeech
 * vorgelesen; danach hoert das Handy wieder zu. Ende bei "beendet" oder "Auflegen". Keine Tonuebertragung,
 * kein Dienst, keine Kosten.
 */
public class AnrufActivity extends Activity {
    static final String KLINGELN = "de.nova.handy.ANRUF_KLINGELN";
    static final String EXTRA_AID = "aid";
    static final String EXTRA_ANLASS = "anlass";
    static final String EXTRA_GRUND = "grund";

    private static final int AUS = 0, KLINGELT = 1, VERBUNDEN = 2;
    private static final long RING_MAX = 45000;      // nach 45 s unbeantwortet: verpasst (Server regelt den Rest)

    private final Handler haupt = new Handler(Looper.getMainLooper());
    private int zustand = AUS;
    private String aid = "", anlass = "", grund = "";
    private String basis, token;

    private MediaPlayer klingel;
    private Vibrator vib;
    private TextToSpeech stimme;
    private boolean stimmeBereit;
    private SpeechRecognizer erkenner;

    private int abgeholt = 0;                          // Saetze der aktuellen Antwort schon abgeholt
    private int sprechZaehler = 0;
    private String letzteId = "";                      // zuletzt eingereihter Vorlese-Satz
    private volatile String letztFertigeId = "";       // zuletzt fertig gesprochener
    private boolean nachRedeHoeren, nachRedeEnde;

    private TextView status;
    private LinearLayout knoepfe;

    private final Runnable verpasst = () -> {
        if (zustand == KLINGELT) ende("Verpasst.");
    };

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        ueberSperre();
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        Intent i = getIntent();
        aid = i != null ? i.getStringExtra(EXTRA_AID) : null;
        anlass = i != null && i.getStringExtra(EXTRA_ANLASS) != null ? i.getStringExtra(EXTRA_ANLASS) : "";
        grund = i != null && i.getStringExtra(EXTRA_GRUND) != null ? i.getStringExtra(EXTRA_GRUND) : "";
        if (aid == null || aid.isEmpty()) {
            finish();
            return;
        }
        String[] ziel = NovaSteuerung.basisUndSchluessel(prefs().getString("url", ""));
        if (ziel == null) {
            finish();
            return;
        }
        basis = ziel[0];
        token = ziel[1];

        setContentView(aufbau());
        initStimme();                                   // schon jetzt vorbereiten, damit sie beim Annehmen bereit ist

        zustand = KLINGELT;
        zeige(anlass.isEmpty() ? "ruft an …" : anlass);
        klingeln();
        knoepfeKlingelt();
        haupt.postDelayed(verpasst, RING_MAX);
    }

    @Override
    protected void onDestroy() {
        haupt.removeCallbacksAndMessages(null);
        ruhe();
        try {
            if (erkenner != null) {
                erkenner.destroy();
                erkenner = null;
            }
        } catch (Exception ignored) {
        }
        try {
            if (stimme != null) {
                stimme.stop();
                stimme.shutdown();
                stimme = null;
            }
        } catch (Exception ignored) {
        }
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (zustand == KLINGELT) ablehnen();
        else auflegen();
    }

    private SharedPreferences prefs() {
        return getSharedPreferences("nova", MODE_PRIVATE);
    }

    private void ueberSperre() {
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
            KeyguardManager km = (KeyguardManager) getSystemService(Context.KEYGUARD_SERVICE);
            if (km != null) km.requestDismissKeyguard(this, null);
        } else {
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                    | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
                    | WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD);
        }
    }

    // ---------------------------------------------------------------- Oberflaeche
    private int dp(int d) {
        return (int) (d * getResources().getDisplayMetrics().density);
    }

    private View aufbau() {
        LinearLayout w = new LinearLayout(this);
        w.setOrientation(LinearLayout.VERTICAL);
        w.setGravity(Gravity.CENTER);
        w.setBackgroundColor(0xFF111318);
        w.setPadding(dp(28), dp(48), dp(28), dp(40));

        View kugel = new View(this);
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setGradientType(GradientDrawable.RADIAL_GRADIENT);
        g.setColors(new int[]{0xFFEDE9FE, 0xFF7C3AED, 0xFF4F46E5});
        g.setGradientRadius(dp(66));
        kugel.setBackground(g);
        LinearLayout.LayoutParams kp = new LinearLayout.LayoutParams(dp(120), dp(120));
        kp.bottomMargin = dp(22);
        w.addView(kugel, kp);

        TextView titel = new TextView(this);
        titel.setText("Nova");
        titel.setTextColor(Color.WHITE);
        titel.setTextSize(28);
        titel.setGravity(Gravity.CENTER);
        w.addView(titel);

        status = new TextView(this);
        status.setTextColor(0xFFB9B9C6);
        status.setTextSize(16);
        status.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        sp.topMargin = dp(10);
        sp.bottomMargin = dp(40);
        w.addView(status, sp);

        knoepfe = new LinearLayout(this);
        knoepfe.setOrientation(LinearLayout.HORIZONTAL);
        knoepfe.setGravity(Gravity.CENTER);
        w.addView(knoepfe, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        return w;
    }

    private Button knopf(String text, int farbe, View.OnClickListener klick) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextColor(Color.WHITE);
        b.setAllCaps(false);
        b.setTextSize(17);
        GradientDrawable g = new GradientDrawable();
        g.setColor(farbe);
        g.setCornerRadius(dp(14));
        b.setBackground(g);
        b.setPadding(dp(14), dp(14), dp(14), dp(14));
        b.setOnClickListener(klick);
        return b;
    }

    private void knoepfeKlingelt() {
        knoepfe.removeAllViews();
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(dp(8), 0, dp(8), 0);
        knoepfe.addView(knopf("Ablehnen", 0xFFC62828, v -> ablehnen()), lp);
        knoepfe.addView(knopf("Annehmen", 0xFF2E7D32, v -> annehmen()),
                new LinearLayout.LayoutParams(lp));
    }

    private void knoepfeVerbunden() {
        knoepfe.removeAllViews();
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(220),
                ViewGroup.LayoutParams.WRAP_CONTENT);
        knoepfe.addView(knopf("Auflegen", 0xFFC62828, v -> auflegen()), lp);
    }

    private void zeige(String t) {
        if (status != null) status.setText(t);
    }

    // ---------------------------------------------------------------- Klingeln
    private void klingeln() {
        try {
            Uri u = RingtoneManager.getActualDefaultRingtoneUri(this, RingtoneManager.TYPE_RINGTONE);
            if (u == null) u = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
            if (u != null) {
                klingel = new MediaPlayer();
                klingel.setDataSource(this, u);
                klingel.setAudioAttributes(new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_NOTIFICATION_RINGTONE)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build());
                klingel.setLooping(true);
                klingel.prepare();
                klingel.start();
            }
        } catch (Exception ignored) {
        }
        try {
            long[] muster = {0, 800, 900};
            if (Build.VERSION.SDK_INT >= 31) {
                VibratorManager vm = (VibratorManager) getSystemService(Context.VIBRATOR_MANAGER_SERVICE);
                vib = vm != null ? vm.getDefaultVibrator() : null;
            } else {
                vib = (Vibrator) getSystemService(Context.VIBRATOR_SERVICE);
            }
            if (vib != null && vib.hasVibrator()) {
                if (Build.VERSION.SDK_INT >= 26) vib.vibrate(VibrationEffect.createWaveform(muster, 0));
                else vib.vibrate(muster, 0);
            }
        } catch (Exception ignored) {
        }
    }

    private void ruhe() {
        try {
            if (klingel != null) {
                klingel.stop();
                klingel.release();
                klingel = null;
            }
        } catch (Exception ignored) {
        }
        try {
            if (vib != null) vib.cancel();
        } catch (Exception ignored) {
        }
    }

    // ---------------------------------------------------------------- Annehmen / Ablehnen / Auflegen
    private void annehmen() {
        if (zustand != KLINGELT) return;
        haupt.removeCallbacks(verpasst);
        ruhe();
        zustand = VERBUNDEN;
        knoepfeVerbunden();
        zeige("Verbunden …");
        netz(() -> {
            JSONObject r = AnrufNetz.aktion(basis, token, neu("annehmen"));
            if (!r.optBoolean("ok", false)) {
                haupt.post(() -> ende("Annehmen ging nicht."));
                return;
            }
            JSONArray s = r.optJSONArray("saetze");
            haupt.post(() -> spricheAlle(s, true));          // Begruessung, danach zuhoeren
        });
    }

    private void ablehnen() {
        netzStumm("ablehnen");
        ende(null);
    }

    private void auflegen() {
        netzStumm("auflegen");
        ende(null);
    }

    private void ende(String meldung) {
        if (zustand == AUS) return;
        zustand = AUS;
        haupt.removeCallbacks(verpasst);
        ruhe();
        try {
            if (erkenner != null) erkenner.cancel();
        } catch (Exception ignored) {
        }
        try {
            if (stimme != null) stimme.stop();
        } catch (Exception ignored) {
        }
        AnrufMelder.weg(this);
        if (meldung != null) zeige(meldung);
        haupt.postDelayed(this::finish, meldung != null ? 1200 : 150);
    }

    // ---------------------------------------------------------------- Gespraech
    private void zuhoeren() {
        if (zustand != VERBUNDEN) return;
        zeige("Ich höre …");
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            zeige("Keine Spracherkennung auf diesem Handy (Google-App installieren).");
            return;
        }
        if (erkenner == null) {
            erkenner = SpeechRecognizer.createSpeechRecognizer(this);
            erkenner.setRecognitionListener(new Hoerer());
        }
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "de-DE");
        i.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
        i.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
        try {
            erkenner.startListening(i);
        } catch (Exception e) {
            haupt.postDelayed(this::zuhoeren, 1200);
        }
    }

    private class Hoerer implements RecognitionListener {
        @Override public void onReadyForSpeech(Bundle b) { }
        @Override public void onBeginningOfSpeech() { }
        @Override public void onRmsChanged(float v) { }
        @Override public void onBufferReceived(byte[] b) { }
        @Override public void onEndOfSpeech() { }
        @Override public void onPartialResults(Bundle b) { }
        @Override public void onEvent(int t, Bundle b) { }

        @Override
        public void onError(int fehler) {
            if (zustand != VERBUNDEN) return;
            if (fehler == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
                zeige("Nova darf das Mikrofon nicht benutzen – in der App erlauben.");
                return;
            }
            long warte = fehler == SpeechRecognizer.ERROR_RECOGNIZER_BUSY ? 1200 : 400;
            haupt.postDelayed(AnrufActivity.this::zuhoeren, warte);        // weiter zuhoeren
        }

        @Override
        public void onResults(Bundle b) {
            ArrayList<String> treffer = b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
            String text = treffer != null && !treffer.isEmpty() ? treffer.get(0).trim() : "";
            if (text.isEmpty()) {
                haupt.postDelayed(AnrufActivity.this::zuhoeren, 300);
                return;
            }
            sagen(text);
        }
    }

    private void sagen(String text) {
        if (zustand != VERBUNDEN) return;
        zeige("„" + text + "“");
        netz(() -> {
            JSONObject b = neu("sagen").put("text", text);
            JSONObject r = AnrufNetz.aktion(basis, token, b);
            if (!r.optBoolean("ok", false)) {
                if ("beendet".equals(r.optString("status"))) haupt.post(() -> ende(null));
                else haupt.post(AnrufActivity.this::zuhoeren);
                return;
            }
            int z = r.optInt("z", 0);
            haupt.post(() -> {
                abgeholt = 0;
                zeige("Nova …");
                antwortHolen(z);
            });
        });
    }

    private void antwortHolen(int z) {
        if (zustand != VERBUNDEN) return;
        netz(() -> {
            JSONObject r = AnrufNetz.antwort(basis, token, aid, z, abgeholt, 20);
            JSONArray s = r.optJSONArray("saetze");
            int ab = r.optInt("ab", abgeholt);
            boolean fertig = r.optBoolean("fertig", false);
            boolean beendet = "beendet".equals(r.optString("status"));
            haupt.post(() -> {
                if (zustand != VERBUNDEN) return;
                if (s != null) for (int k = 0; k < s.length(); k++) sprich(s.optString(k));
                abgeholt = Math.max(abgeholt, ab);
                if (beendet) redeEnde();
                else if (fertig) redeHoeren();
                else antwortHolen(z);                 // naechste Saetze abholen
            });
        });
    }

    // ---------------------------------------------------------------- Vorlesen (TextToSpeech)
    private void initStimme() {
        if (stimme != null) return;
        stimme = new TextToSpeech(this, s -> {
            if (s == TextToSpeech.SUCCESS && stimme != null) {
                stimme.setLanguage(Locale.GERMANY);
                stimmeBereit = true;
            }
        });
        stimme.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) { }
            @Override public void onDone(String id) { haupt.post(() -> ttsFertig(id)); }
            @Override public void onError(String id) { haupt.post(() -> ttsFertig(id)); }
        });
    }

    private void spricheAlle(JSONArray saetze, boolean dannHoeren) {
        if (!stimmeBereit) {
            haupt.postDelayed(() -> spricheAlle(saetze, dannHoeren), 250);
            return;
        }
        if (saetze != null) for (int k = 0; k < saetze.length(); k++) sprich(saetze.optString(k));
        if (dannHoeren) redeHoeren();
    }

    private void sprich(String satz) {
        if (satz == null || satz.trim().isEmpty() || stimme == null) return;
        if (!stimmeBereit) {
            final String s = satz;
            haupt.postDelayed(() -> sprich(s), 200);
            return;
        }
        String id = "s" + (sprechZaehler++);
        letzteId = id;
        stimme.speak(satz, TextToSpeech.QUEUE_ADD, null, id);
    }

    private void redeHoeren() {
        nachRedeHoeren = true;
        pruefeNachRede();
    }

    private void redeEnde() {
        nachRedeEnde = true;
        pruefeNachRede();
    }

    private void pruefeNachRede() {
        // Schon alles gesprochen (oder keine Stimme)? Dann sofort weiter, sonst wartet ttsFertig auf den letzten Satz.
        if (!stimmeBereit || letzteId.equals(letztFertigeId) || letzteId.isEmpty()) nachReden();
    }

    private void ttsFertig(String id) {
        letztFertigeId = id;
        if (id.equals(letzteId)) nachReden();
    }

    private void nachReden() {
        if (zustand != VERBUNDEN) {
            nachRedeEnde = nachRedeHoeren = false;
            return;
        }
        if (nachRedeEnde) {
            nachRedeEnde = false;
            ende(null);
        } else if (nachRedeHoeren) {
            nachRedeHoeren = false;
            zuhoeren();
        }
    }

    // ---------------------------------------------------------------- Netz
    private JSONObject neu(String aktion) {
        try {
            return new JSONObject().put("aktion", aktion).put("aid", aid);
        } catch (Exception e) {
            return new JSONObject();
        }
    }

    private void netzStumm(String aktion) {
        final String a = aktion;
        netz(() -> AnrufNetz.aktion(basis, token, neu(a)));
    }

    private interface Aufgabe {
        void run() throws Exception;
    }

    private void netz(Aufgabe a) {
        new Thread(() -> {
            try {
                a.run();
            } catch (Exception e) {
                haupt.post(() -> {
                    if (zustand == VERBUNDEN) ende("Verbindung zu Nova verloren.");
                });
            }
        }, "nova-anruf").start();
    }
}
