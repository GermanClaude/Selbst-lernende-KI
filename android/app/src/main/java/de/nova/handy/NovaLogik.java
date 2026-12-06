package de.nova.handy;

import java.net.URLDecoder;
import java.util.Locale;

/**
 * Reine Hilfslogik OHNE Android-Abhaengigkeiten - absichtlich so, damit sie als ganz normaler
 * JVM-Test ohne Geraet/Emulator laeuft (siehe app/src/test/java/.../NovaLogikTest.java).
 *
 * Bisher steckte das Parsen der Adresse in NovaSteuerung und nutzte android.net.Uri; das liess
 * sich nicht ohne Geraet testen. NovaSteuerung.basisUndSchluessel und NovaHoeren.normal rufen jetzt
 * hierher durch, das Verhalten bleibt gleich.
 */
final class NovaLogik {
    private NovaLogik() {
    }

    /**
     * Aus der gespeicherten Adresse (z.B. https://host/?t=SCHLUESSEL) wird {Basis, Schluessel} - sonst null.
     * Basis = schema://host[:port] (ohne Pfad/Query). Nur http/https. Der Schluessel wird url-dekodiert
     * (wie zuvor Uri.getQueryParameter: "+" -> Leerzeichen, "%XX" -> Zeichen); der Server normalisiert ihn.
     */
    static String[] basisUndSchluessel(String url) {
        if (url == null || url.isEmpty()) {
            return null;
        }
        int schemaEnde = url.indexOf("://");
        if (schemaEnde <= 0) {
            return null;
        }
        String schema = url.substring(0, schemaEnde);
        String schemaKlein = schema.toLowerCase(Locale.ROOT);
        if (!"http".equals(schemaKlein) && !"https".equals(schemaKlein)) {
            return null;
        }
        String rest = url.substring(schemaEnde + 3);
        int autoEnde = rest.length();
        for (int i = 0; i < rest.length(); i++) {
            char c = rest.charAt(i);
            if (c == '/' || c == '?' || c == '#') {
                autoEnde = i;
                break;
            }
        }
        String autoritaet = rest.substring(0, autoEnde);
        String danach = rest.substring(autoEnde);
        int at = autoritaet.lastIndexOf('@');          // evtl. user:pass@ abschneiden
        if (at >= 0) {
            autoritaet = autoritaet.substring(at + 1);
        }
        String host;
        int port = -1;
        if (autoritaet.startsWith("[")) {              // IPv6, z.B. [::1]:8765
            int zu = autoritaet.indexOf(']');
            if (zu < 0) {
                return null;
            }
            host = autoritaet.substring(0, zu + 1);
            int dp = autoritaet.indexOf(':', zu);
            if (dp >= 0) {
                port = zahl(autoritaet.substring(dp + 1));
            }
        } else {
            int dp = autoritaet.indexOf(':');
            if (dp >= 0) {
                host = autoritaet.substring(0, dp);
                port = zahl(autoritaet.substring(dp + 1));
            } else {
                host = autoritaet;
            }
        }
        if (host.isEmpty()) {
            return null;
        }
        String token = null;
        int frage = danach.indexOf('?');
        if (frage >= 0) {
            String query = danach.substring(frage + 1);
            int raute = query.indexOf('#');
            if (raute >= 0) {
                query = query.substring(0, raute);
            }
            for (String teil : query.split("&")) {
                if (teil.isEmpty()) {
                    continue;
                }
                int g = teil.indexOf('=');
                String name = g >= 0 ? teil.substring(0, g) : teil;
                if (name.equals("t")) {
                    token = dekodieren(g >= 0 ? teil.substring(g + 1) : "");
                    break;
                }
            }
        }
        if (token == null || token.isEmpty()) {
            return null;
        }
        String basis = schemaKlein + "://" + host + (port > 0 ? ":" + port : "");
        return new String[]{basis, token};
    }

    /** Wachwort/Spracherkennung vergleichbar machen: klein, nur Buchstaben/Ziffern/Leerzeichen. */
    static String normalWort(String s) {
        return s == null ? "" : s.toLowerCase(Locale.GERMANY).replaceAll("[^\\p{L}\\p{N} ]", " ")
                .replaceAll("\\s+", " ").trim();
    }

    private static int zahl(String s) {
        try {
            return Integer.parseInt(s.trim());
        } catch (NumberFormatException e) {
            return -1;
        }
    }

    private static String dekodieren(String roh) {
        try {
            return URLDecoder.decode(roh, "UTF-8");
        } catch (Exception e) {
            return roh;
        }
    }
}
