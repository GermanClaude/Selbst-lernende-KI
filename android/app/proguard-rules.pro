# R8/ProGuard-Regeln fuer die Nova-Handy-App (release, minifyEnabled true).
# Ziel: so viel wie moeglich entfernen/verschleiern, ohne das zu brechen, was von aussen
# aufgerufen wird (JavaScript-Bruecke, Android-Komponenten).

# --- JavaScript-Bruecke (WebView <-> App) ---------------------------------
# Die Hilfeseite ruft NovaApp.verbinden(), NovaApp.deinstallieren() usw. ueber den Namen auf.
# Diese Methoden duerfen NICHT umbenannt oder entfernt werden. Der Standard-Android-Proguard hat
# diese Regel schon; wir setzen sie zur Sicherheit noch einmal explizit.
-keepclassmembers class * {
    @android.webkit.JavascriptInterface <methods>;
}
-keep class de.nova.handy.MainActivity$Bruecke { *; }

# --- org.json --------------------------------------------------------------
# org.json liegt in der Android-Plattform (android.jar), nicht in der App - wird also nicht
# entfernt. Falls eine kuenftige Abhaengigkeit es doch mitbringt, hier absichern:
-dontwarn org.json.**
-keep class org.json.** { *; }

# --- Android-Komponenten ---------------------------------------------------
# Aus dem Manifest referenzierte Klassen haelt das Android-Plugin automatisch; explizit zur
# Sicherheit (werden vom System ueber den Namen geladen).
-keep class de.nova.handy.MainActivity { *; }
-keep class de.nova.handy.NovaSteuerung { *; }
-keep class de.nova.handy.NovaHoeren { *; }
-keep class de.nova.handy.NovaStart { *; }

# Bedienungshilfe-Callbacks und Spracherkennung werden vom System aufgerufen.
-keepclassmembers class * extends android.accessibilityservice.AccessibilityService { *; }

# Zeilennummern fuer verstaendliche Absturzberichte behalten (Namen trotzdem verschleiern).
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
