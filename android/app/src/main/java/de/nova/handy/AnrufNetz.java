package de.nova.handy;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

/**
 * Netz-Hilfen fuer den App-Anruf (Vertrag: docs/APP-ANRUF.md). Alles mit Header X-KI-Token, JSON.
 * Reine Hilfsklasse ohne Android-Abhaengigkeit - leicht nachvollziehbar und ohne Geraet pruefbar.
 * Alle Aufrufe sind blockierend (Long-Poll) und gehoeren in einen Hintergrundfaden.
 */
final class AnrufNetz {
    private AnrufNetz() {
    }

    /** Eigener Klingel-Long-Poll (ohne Geraetesteuerung). Gibt das anruf-JSON zurueck oder null. */
    static JSONObject klingelPoll(String basis, String token, int warte) throws IOException, JSONException {
        JSONObject j = new JSONObject(get(basis + "/api/app-anruf?warte=" + warte, token, (warte + 10) * 1000));
        return j.optJSONObject("anruf");
    }

    /** Eine Aktion: annehmen/ablehnen/sagen/auflegen/testen. body enthaelt aktion (+aid/+text). */
    static JSONObject aktion(String basis, String token, JSONObject body) throws IOException, JSONException {
        return new JSONObject(post(basis + "/api/app-anruf", token, body.toString()));
    }

    /** Antwort Satz fuer Satz abholen (Long-Poll). z = Aeusserung, ab = schon abgeholte Saetze. */
    static JSONObject antwort(String basis, String token, String aid, int z, int ab, int warte) throws IOException, JSONException {
        String url = basis + "/api/app-anruf/antwort?aid=" + enc(aid) + "&z=" + z + "&ab=" + ab + "&warte=" + warte;
        return new JSONObject(get(url, token, (warte + 10) * 1000));
    }

    // ---------------------------------------------------------------- HTTP
    private static String get(String url, String token, int leseTimeout) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(leseTimeout);
        c.setRequestProperty("X-KI-Token", token);
        try {
            int code = c.getResponseCode();
            String s = lesen(code == 200 ? c.getInputStream() : c.getErrorStream());
            if (code != 200 && s.isEmpty()) throw new IOException("HTTP " + code);
            return s.isEmpty() ? "{}" : s;
        } finally {
            c.disconnect();
        }
    }

    private static String post(String url, String token, String body) throws IOException {
        byte[] b = body.getBytes(StandardCharsets.UTF_8);
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(15000);
        c.setReadTimeout(30000);
        c.setDoOutput(true);
        c.setRequestMethod("POST");
        c.setRequestProperty("X-KI-Token", token);
        c.setRequestProperty("Content-Type", "application/json; charset=utf-8");
        c.setFixedLengthStreamingMode(b.length);
        try {
            try (OutputStream o = c.getOutputStream()) {
                o.write(b);
            }
            int code = c.getResponseCode();
            String s = lesen(code == 200 ? c.getInputStream() : c.getErrorStream());
            if (code != 200 && s.isEmpty()) throw new IOException("HTTP " + code);
            return s.isEmpty() ? "{}" : s;
        } finally {
            c.disconnect();
        }
    }

    private static String lesen(InputStream in) throws IOException {
        if (in == null) return "";
        ByteArrayOutputStream b = new ByteArrayOutputStream();
        byte[] puffer = new byte[8192];
        int n;
        try {
            while ((n = in.read(puffer)) > 0) {
                b.write(puffer, 0, n);
                if (b.size() > 1 << 20) break;
            }
        } finally {
            in.close();
        }
        return new String(b.toByteArray(), StandardCharsets.UTF_8);
    }

    private static String enc(String s) {
        try {
            return URLEncoder.encode(s == null ? "" : s, "UTF-8");
        } catch (Exception e) {
            return "";
        }
    }
}
