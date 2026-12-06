package de.nova.handy;

import android.content.Context;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.PixelFormat;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.ArrayDeque;

/**
 * Das "Mitschau-Fenster": ein kleines, verschiebbares Fenster, das IMMER oben schwebt (wie ein
 * Discord-Mini-Fenster) - auch wenn Nova gerade eine ANDERE App bedient. Es zeigt live, was die
 * Handy-Steuerung (NovaSteuerung) gerade macht ("Geoeffnet: Play Store", "Getippt" ...), damit man
 * zusehen kann, wie Nova einen Auftrag ausfuehrt.
 *
 * Braucht das Recht "Ueber anderen Apps anzeigen" (SYSTEM_ALERT_WINDOW) - einzuschalten auf der
 * Hilfeseite ("Mitschau-Fenster"). Ohne das Recht passiert nichts (kein Absturz).
 *
 * Aussehen bewusst wie Nova: dunkle Karte (#1a1d24), lila Kugel (#7C3AED), heller Text.
 */
final class NovaFenster {
    private static final Handler H = new Handler(Looper.getMainLooper());
    private static WindowManager wm;
    private static View ansicht;
    private static TextView zeilen;
    private static WindowManager.LayoutParams lp;
    private static final ArrayDeque<String> log = new ArrayDeque<>();
    private static int startX, startY;
    private static float rohX, rohY;

    private NovaFenster() {
    }

    static boolean erlaubt(Context c) {
        return Build.VERSION.SDK_INT < 23 || Settings.canDrawOverlays(c);
    }

    static boolean an(Context c) {
        return c.getSharedPreferences("nova", Context.MODE_PRIVATE).getBoolean("fenster", false);
    }

    /** Einen Schritt anzeigen (von NovaSteuerung aufgerufen - evtl. aus einem Hintergrundfaden). */
    static void schritt(Context c, String text) {
        if (text == null || text.isEmpty() || !an(c) || !erlaubt(c)) {
            return;
        }
        final Context app = c.getApplicationContext();
        H.post(() -> {
            sicherstellen(app);
            if (zeilen == null) {
                return;
            }
            synchronized (log) {
                log.addLast(text);
                while (log.size() > 7) {
                    log.removeFirst();
                }
                StringBuilder sb = new StringBuilder();
                for (String s : log) {
                    if (sb.length() > 0) {
                        sb.append('\n');
                    }
                    sb.append("▸ ").append(s);   // kleines Dreieck
                }
                zeilen.setText(sb.toString());
            }
        });
    }

    static void verbergen() {
        H.post(NovaFenster::entfernen);
    }

    private static void entfernen() {
        if (wm != null && ansicht != null) {
            try {
                wm.removeView(ansicht);
            } catch (Exception ignored) {
            }
        }
        ansicht = null;
        zeilen = null;
        synchronized (log) {
            log.clear();
        }
    }

    private static int dp(Context c, int d) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, d, c.getResources().getDisplayMetrics());
    }

    private static void sicherstellen(Context c) {
        if (ansicht != null) {
            return;
        }
        wm = (WindowManager) c.getSystemService(Context.WINDOW_SERVICE);
        int typ = Build.VERSION.SDK_INT >= 26 ? WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
                : WindowManager.LayoutParams.TYPE_PHONE;
        lp = new WindowManager.LayoutParams(dp(c, 232), WindowManager.LayoutParams.WRAP_CONTENT, typ,
                WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE | WindowManager.LayoutParams.FLAG_NOT_TOUCH_MODAL,
                PixelFormat.TRANSLUCENT);
        lp.gravity = Gravity.TOP | Gravity.START;
        lp.x = dp(c, 12);
        lp.y = dp(c, 84);

        LinearLayout box = new LinearLayout(c);
        box.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(Color.parseColor("#F21A1D24"));
        bg.setCornerRadius(dp(c, 16));
        bg.setStroke(dp(c, 1), Color.parseColor("#3A2E4D"));
        box.setBackground(bg);
        int pad = dp(c, 12);
        box.setPadding(pad, pad, pad, pad);

        LinearLayout kopf = new LinearLayout(c);
        kopf.setOrientation(LinearLayout.HORIZONTAL);
        kopf.setGravity(Gravity.CENTER_VERTICAL);
        View kugel = new View(c);
        GradientDrawable k = new GradientDrawable();
        k.setShape(GradientDrawable.OVAL);
        k.setColor(Color.parseColor("#7C3AED"));
        kugel.setBackground(k);
        LinearLayout.LayoutParams kp = new LinearLayout.LayoutParams(dp(c, 14), dp(c, 14));
        kp.rightMargin = dp(c, 8);
        kopf.addView(kugel, kp);
        TextView titel = new TextView(c);
        titel.setText("Nova");
        titel.setTextColor(Color.parseColor("#E7E7EE"));
        titel.setTextSize(13);
        kopf.addView(titel, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        TextView zu = new TextView(c);
        zu.setText("✕");                 // X
        zu.setTextColor(Color.parseColor("#B9B9C6"));
        zu.setTextSize(15);
        zu.setPadding(dp(c, 8), 0, dp(c, 2), 0);
        zu.setOnClickListener(v -> verbergen());
        kopf.addView(zu);
        box.addView(kopf);

        zeilen = new TextView(c);
        zeilen.setText("wartet auf einen Auftrag …");
        zeilen.setTextColor(Color.parseColor("#B9B9C6"));
        zeilen.setTextSize(12);
        zeilen.setLineSpacing(dp(c, 2), 1f);
        LinearLayout.LayoutParams zp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        zp.topMargin = dp(c, 8);
        box.addView(zeilen, zp);

        LinearLayout knoepfe = new LinearLayout(c);
        knoepfe.setOrientation(LinearLayout.HORIZONTAL);
        TextView oeffnen = knopf(c, "Öffnen", "#7C3AED");
        oeffnen.setOnClickListener(v -> {
            try {
                c.startActivity(new Intent(c, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            } catch (Exception ignored) {
            }
        });
        LinearLayout.LayoutParams op = new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f);
        op.rightMargin = dp(c, 8);
        knoepfe.addView(oeffnen, op);
        TextView stopp = knopf(c, "Stopp", "#2A2E38");
        stopp.setOnClickListener(v -> {
            c.getSharedPreferences("nova", Context.MODE_PRIVATE).edit().putBoolean("steuern_pause", true).apply();
            schritt(c, "Steuerung pausiert.");
        });
        knoepfe.addView(stopp, new LinearLayout.LayoutParams(0, LinearLayout.LayoutParams.WRAP_CONTENT, 1f));
        LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT, LinearLayout.LayoutParams.WRAP_CONTENT);
        bp.topMargin = dp(c, 10);
        box.addView(knoepfe, bp);

        kopf.setOnTouchListener((v, e) -> {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    startX = lp.x;
                    startY = lp.y;
                    rohX = e.getRawX();
                    rohY = e.getRawY();
                    return true;
                case MotionEvent.ACTION_MOVE:
                    lp.x = startX + (int) (e.getRawX() - rohX);
                    lp.y = startY + (int) (e.getRawY() - rohY);
                    try {
                        wm.updateViewLayout(ansicht, lp);
                    } catch (Exception ignored) {
                    }
                    return true;
                default:
                    return false;
            }
        });

        ansicht = box;
        try {
            wm.addView(ansicht, lp);
        } catch (Exception e) {
            ansicht = null;
            zeilen = null;
        }
    }

    private static TextView knopf(Context c, String text, String farbe) {
        TextView t = new TextView(c);
        t.setText(text);
        t.setTextColor(Color.WHITE);
        t.setTextSize(12);
        t.setGravity(Gravity.CENTER);
        GradientDrawable g = new GradientDrawable();
        g.setColor(Color.parseColor(farbe));
        g.setCornerRadius(dp(c, 10));
        t.setBackground(g);
        t.setPadding(dp(c, 12), dp(c, 8), dp(c, 12), dp(c, 8));
        return t;
    }
}
