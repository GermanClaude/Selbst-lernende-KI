package de.nova.handy;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertNull;

import org.junit.Test;

/**
 * Reiner JVM-Test (kein Geraet noetig): {@code ./gradlew testReleaseUnitTest} bzw. {@code ... test}.
 * Prueft die sicherheits-/verbindungskritische Adress-Zerlegung und die Wachwort-Normalisierung.
 */
public class NovaLogikTest {

    @Test
    public void termuxLoopbackMitPort() {
        assertArrayEquals(new String[]{"http://127.0.0.1:8765", "abc123"},
                NovaLogik.basisUndSchluessel("http://127.0.0.1:8765/?t=abc123"));
    }

    @Test
    public void cloudHttpsOhnePort() {
        assertArrayEquals(new String[]{"https://nova-xyz.onrender.com", "deadbeef"},
                NovaLogik.basisUndSchluessel("https://nova-xyz.onrender.com/?t=deadbeef"));
    }

    @Test
    public void localhostOhnePfadNurQuery() {
        assertArrayEquals(new String[]{"http://localhost:8765", "x"},
                NovaLogik.basisUndSchluessel("http://localhost:8765?t=x"));
    }

    @Test
    public void mehrereParameterTokenWirdGefunden() {
        assertArrayEquals(new String[]{"https://h", "TOK"},
                NovaLogik.basisUndSchluessel("https://h/pfad?a=1&t=TOK&b=2"));
    }

    @Test
    public void tokenMitPlusWirdZuLeerzeichen() {   // wie frueher Uri.getQueryParameter; Server macht es rueckgaengig
        assertArrayEquals(new String[]{"https://h", "ab cd"},
                NovaLogik.basisUndSchluessel("https://h/?t=ab+cd"));
    }

    @Test
    public void prozentKodiertesPlus() {
        assertArrayEquals(new String[]{"https://h", "ab+cd"},
                NovaLogik.basisUndSchluessel("https://h/?t=ab%2Bcd"));
    }

    @Test
    public void fragmentHinterTokenWirdAbgeschnitten() {
        assertArrayEquals(new String[]{"https://h", "TOK"},
                NovaLogik.basisUndSchluessel("https://h/?t=TOK#abschnitt"));
    }

    @Test
    public void grossesSchemaWirdKleinNormalisiert() {
        assertArrayEquals(new String[]{"https://h", "t1"},
                NovaLogik.basisUndSchluessel("HTTPS://h/?t=t1"));
    }

    @Test
    public void ipv6MitPort() {
        assertArrayEquals(new String[]{"http://[::1]:8765", "z"},
                NovaLogik.basisUndSchluessel("http://[::1]:8765/?t=z"));
    }

    @Test
    public void ohneTokenIstNull() {
        assertNull(NovaLogik.basisUndSchluessel("https://h/?a=1"));
        assertNull(NovaLogik.basisUndSchluessel("https://h/?t="));
    }

    @Test
    public void falschesSchemaIstNull() {
        assertNull(NovaLogik.basisUndSchluessel("ftp://h/?t=x"));
        assertNull(NovaLogik.basisUndSchluessel("javascript:alert(1)"));
    }

    @Test
    public void leerOderNullIstNull() {
        assertNull(NovaLogik.basisUndSchluessel(null));
        assertNull(NovaLogik.basisUndSchluessel(""));
        assertNull(NovaLogik.basisUndSchluessel("kein-schema"));
    }

    @Test
    public void ohneHostIstNull() {
        assertNull(NovaLogik.basisUndSchluessel("http:///?t=x"));
    }

    @Test
    public void wachwortNormalisierung() {
        assertEquals("hey nova", NovaLogik.normalWort("Hey Nova"));
        assertEquals("hey nova", NovaLogik.normalWort("  Hey,  Nova!  "));
        assertEquals("computer bitte", NovaLogik.normalWort("Computer – bitte"));
        assertEquals("", NovaLogik.normalWort(null));
    }
}
