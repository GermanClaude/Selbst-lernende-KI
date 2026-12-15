package de.nova.handy;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.os.Build;
import android.os.IBinder;

import org.json.JSONObject;

/**
 * Klingel-Waechter: ein schlanker Vordergrund-Dienst, der im Hintergrund auf eingehende App-Anrufe lauscht,
 * wenn die Handy-Steuerung (NovaSteuerung) AUS ist - dann holt niemand sonst die Anrufe ab. Er fragt
 * GET /api/app-anruf?warte=25 (Long-Poll) ab und laesst bei einem Anruf ueber AnrufMelder klingeln.
 *
 * Opt-in (Pref "anruf_wache") ueber die Hilfeseite. Ist die Handy-Steuerung an, braucht man ihn nicht
 * (sie erkennt den Anruf schon im eigenen Long-Poll); laeuft er trotzdem, verhindert AnrufMelder doppeltes
 * Klingeln (Idempotenz pro aid). Start nur aus dem Vordergrund (Hilfeseite) - nach einem Neustart muss der
 * Mensch die App einmal oeffnen (wie bei "Hey Nova"), weil Android Hintergrund-Starts solcher Dienste sperrt.
 */
public class NovaWache extends Service {
    static final String KANAL = "nova_wache";
    static final String AUS = "de.nova.handy.WACHE_AUS";
    private static final int ID = 11;
    private volatile boolean laeuft = false;

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("nova", MODE_PRIVATE);
    }

    static void starten(Context c) {
        Intent i = new Intent(c, NovaWache.class);
        if (Build.VERSION.SDK_INT >= 26) c.startForegroundService(i);
        else c.startService(i);
    }

    static void stoppen(Context c) {
        c.stopService(new Intent(c, NovaWache.class));
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && AUS.equals(intent.getAction())) {
            prefs(this).edit().putBoolean("anruf_wache", false).apply();
            stopSelf();
            return START_NOT_STICKY;
        }
        if (Build.VERSION.SDK_INT >= 30) {
            startForeground(ID, mitteilung(), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } else {
            startForeground(ID, mitteilung());
        }
        if (!laeuft) {
            laeuft = true;
            Thread t = new Thread(this::schleife, "nova-wache");
            t.setDaemon(true);
            t.start();
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        laeuft = false;
        super.onDestroy();
    }

    private void schleife() {
        long pause = 2000;
        while (laeuft) {
            String[] ziel = NovaSteuerung.basisUndSchluessel(prefs(this).getString("url", ""));
            if (ziel == null) {
                schlafen(15000);
                continue;
            }
            try {
                JSONObject anruf = AnrufNetz.klingelPoll(ziel[0], ziel[1], 25);
                pause = 2000;
                if (anruf != null) AnrufMelder.eingehend(this, anruf.toString());
            } catch (Exception e) {
                schlafen(pause);
                pause = Math.min(pause * 2, 60000);
            }
        }
    }

    private static void schlafen(long ms) {
        try {
            Thread.sleep(ms);
        } catch (InterruptedException ignored) {
        }
    }

    private Notification mitteilung() {
        NotificationManager nm = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel(KANAL) == null) {
            nm.createNotificationChannel(new NotificationChannel(KANAL, "Nova wartet auf Anrufe",
                    NotificationManager.IMPORTANCE_LOW));
        }
        int flag = Build.VERSION.SDK_INT >= 23 ? PendingIntent.FLAG_IMMUTABLE : 0;
        PendingIntent oeffnen = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), flag);
        PendingIntent aus = PendingIntent.getService(this, 1,
                new Intent(this, NovaWache.class).setAction(AUS), flag);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, KANAL)
                : new Notification.Builder(this);
        return b.setSmallIcon(R.drawable.ic_nova).setContentTitle("Nova")
                .setContentText("Bereit für Anrufe von Nova.")
                .setContentIntent(oeffnen).setOngoing(true)
                .addAction(new Notification.Action.Builder(null, "Aus", aus).build()).build();
    }
}
