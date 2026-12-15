package de.nova.handy;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import org.json.JSONObject;

/**
 * Zeigt ein eingehender App-Anruf an: eine Vollbild-Mitteilung (Kategorie "Anruf", hohe Prioritaet, auch
 * ueber dem Sperrbildschirm) und startet den Anruf-Bildschirm {@link AnrufActivity}. Den Klingelton und die
 * Vibration macht der Anruf-Bildschirm selbst (darum ist der Mitteilungs-Kanal lautlos - sonst klaenge es
 * doppelt). Genutzt von NovaSteuerung (Handy-Steuerung an) und NovaWache (eigener Klingel-Poll).
 *
 * Hinweis Android 14+: Fuer das Vollbild braucht die App das Recht USE_FULL_SCREEN_INTENT (im Manifest
 * deklariert). Fehlt es, zeigt Android stattdessen eine hochprioritaere Kopf-Mitteilung - Antippen startet
 * dann den Anruf-Bildschirm.
 */
final class AnrufMelder {
    static final String KANAL = "nova_anruf";
    static final int ID = 9;

    // Idempotenz: der Long-Poll liefert "anruf" bis zu 45 s lang - nicht bei jedem Abruf neu klingeln.
    private static volatile String letzteAid;

    private AnrufMelder() {
    }

    /** Ein eingehender Anruf (anruf-JSON vom Server). Mehrfach mit derselben aid -> nur einmal klingeln. */
    static synchronized void eingehend(Context c, String anrufJson) {
        try {
            JSONObject a = new JSONObject(anrufJson);
            String aid = a.optString("aid");
            if (aid.isEmpty() || aid.equals(letzteAid)) return;
            letzteAid = aid;
            String anlass = a.optString("text", "");
            String grund = a.optString("grund", "");
            kanal(c);

            Intent voll = new Intent(c, AnrufActivity.class)
                    .setAction(AnrufActivity.KLINGELN)
                    .putExtra(AnrufActivity.EXTRA_AID, aid)
                    .putExtra(AnrufActivity.EXTRA_ANLASS, anlass)
                    .putExtra(AnrufActivity.EXTRA_GRUND, grund)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
            int flag = (Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0)
                    | PendingIntent.FLAG_UPDATE_CURRENT;
            PendingIntent pi = PendingIntent.getActivity(c, 10, voll, flag);

            Notification.Builder b = Build.VERSION.SDK_INT >= 26
                    ? new Notification.Builder(c, KANAL) : new Notification.Builder(c);
            b.setSmallIcon(R.drawable.ic_nova)
                    .setContentTitle("Nova ruft an")
                    .setContentText(anlass.isEmpty() ? "Zum Annehmen tippen" : anlass)
                    .setCategory(Notification.CATEGORY_CALL)
                    .setOngoing(true)
                    .setAutoCancel(false)
                    .setContentIntent(pi)
                    .setFullScreenIntent(pi, true);
            if (Build.VERSION.SDK_INT >= 21) b.setVisibility(Notification.VISIBILITY_PUBLIC);

            NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
            nm.notify(ID, b.build());

            // Zusaetzlich direkt starten, falls erlaubt (z.B. Bildschirm an). Der Anruf-Bildschirm
            // uebernimmt dann Klingelton und Vibration. Scheitert das (Hintergrund-Start gesperrt),
            // bleibt die Vollbild-Mitteilung oben der Weg.
            try {
                c.startActivity(voll);
            } catch (Exception ignored) {
            }
        } catch (Exception ignored) {
        }
    }

    /** Mitteilung wegnehmen und die aid wieder freigeben (nach Ende/Ablehnen/Verpasst). */
    static void weg(Context c) {
        letzteAid = null;
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        nm.cancel(ID);
    }

    private static void kanal(Context c) {
        if (Build.VERSION.SDK_INT < 26) return;
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm.getNotificationChannel(KANAL) != null) return;
        NotificationChannel k = new NotificationChannel(KANAL, "Nova-Anruf", NotificationManager.IMPORTANCE_HIGH);
        k.setDescription("Klingelt, wenn Nova dich in der App anruft.");
        k.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        k.setSound(null, null);          // Ton macht der Anruf-Bildschirm (sonst doppelt)
        k.enableVibration(false);
        nm.createNotificationChannel(k);
    }
}
