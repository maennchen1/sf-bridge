# SF-Bridge

Systemwerte einer **STARFACE**-Telefonanlage in **Zabbix** überwachen, ohne Zugang von außen zur Anlage
und ohne Benutzerlizenz.

Ein Modul auf der Anlage meldet alle paar Minuten Version, Lizenz, Leitungen, Telefone, Auslastung,
Platte, Backup und Zertifikate an ein kleines PHP-Skript auf einem Webserver Ihrer Wahl. Zabbix holt die
Werte dort ab.

```
STARFACE-Anlage ──POST──▶ sf-bridge.php (Ihr Webserver) ◀──GET── Zabbix
   Modul SF-Bridge          eine JSON-Datei je Anlage          Vorlage „SF-Bridge STARFACE“
```

Gedacht für STARFACE-Partner und Administratoren, die mehrere Anlagen betreuen. Die Anlage baut die
Verbindung selbst nach außen auf. Deshalb braucht es keine Portfreigabe, kein VPN und keinen
REST-Benutzer, für den eine Lizenz anfällt.

![Telefone online und offline in Zabbix](doc/bilder/zabbix-telefone.png)

![CPU-Auslastung und Last in Zabbix](doc/bilder/zabbix-cpu-last.png)

![Einstellungen des Moduls auf der STARFACE](doc/bilder/starface-modul-einstellungen.png)

Weitere Bilder: [Arbeitsspeicher](doc/bilder/zabbix-arbeitsspeicher.png). Aufgenommen an unserer
STARFACE 11. Die Werte sind dieselben, die Zabbix-Vorlage dort ist unsere hausinterne Vorgängerin; daher die
anderen Namen in der Legende.

## Voraussetzungen

| | Mindestens | Getestet mit |
|---|---|---|
| STARFACE | 11.0 (ältere nicht geprüft) | 11.0.0.15 (VM Edition) |
| PHP (Empfangsskript) | 8.1 | 8.1 (Syntax), 8.5 (Tests) |
| Webserver | jeder mit PHP und HTTPS, z. B. Apache, nginx | eingebauter PHP-Server (`php -S`), ohne HTTPS im Büronetz |
| Zabbix (Server und Oberfläche) | 7.0 | 7.4 |

Außerdem nötig:

- **Anlage:** Admin-Zugang zum Import des Moduls. Die Anlage muss den Webserver per HTTPS erreichen,
  also ausgehend auf Port 443. Ein Zugang von außen zur Anlage ist nicht nötig, ebenso kein
  REST-Benutzer und keine zusätzliche Benutzerlizenz.
- **Webserver:** Schreibrecht für PHP im Datenordner. Es braucht keine Datenbank und keine
  PHP-Erweiterung außer den mitgelieferten.
- **Zabbix:** Der Zabbix-Server oder sein Proxy muss das Empfangsskript per HTTPS erreichen. Auf dem
  Host läuft kein Agent; alle Werte kommen über ein Item vom Typ „HTTP-Agent“.

## Inhalt

| Ordner | Was |
|---|---|
| `relay/` | `sf-bridge.php`, das Empfangsskript (PHP ab 8.1, ohne Datenbank), und `config.example.php` |
| `modul/` | `SF-Bridge.sfm` zum Import in die Anlage, daneben der entpackte Quelltext |
| `zabbix/` | `sf-bridge-vorlage.yaml` (Zabbix ab 7.0) und das Skript, das sie erzeugt |
| `test/` | `relay-test.sh`, Tests des Empfangsskripts mit dem eingebauten PHP-Server |

## Einrichtung

### 1. Empfangsskript

1. Den Ordner `relay/` auf einen Webserver mit HTTPS legen, z. B. so, dass das Skript unter
   `https://ihr-server.de/relay/sf-bridge.php` erreichbar ist. Diese Adresse brauchen Sie später im Modul
   und in Zabbix.
2. `relay/config.example.php` als `relay/config.php` kopieren und ausfüllen:
   - `lese_token`: ein Zufallswert für Zabbix, z. B. aus `openssl rand -hex 32`.
   - `anlagen`: je Anlage eine Kennung (z. B. `kunde-meier`) und ein eigener Zufallswert als Schlüssel.
   - `datenordner`: wohin das Skript die Meldungen schreibt (siehe „Wo die Daten liegen“). Vorgabe ist
     `relay/daten/`. Besser ist ein Ordner außerhalb des Webroots.
3. Prüfen, ob es antwortet. Ohne gültigen Token kommt `401`:

   ```
   curl -i https://ihr-server.de/relay/sf-bridge.php
   ```

Das Skript nimmt nur bekannte Felder mit dem richtigen Typ an, höchstens 2 KB je Meldung und eine
Meldung je Anlage im Mindestabstand (Vorgabe 60 Sekunden). Unbekannte Felder werden verworfen und in der
Antwort genannt.

#### Wo die Daten liegen

Das Skript nutzt keine Datenbank. Je Anlage schreibt es eine Datei `<datenordner>/<kennung>.json`, also mit
der Vorgabe z. B. `relay/daten/kunde-meier.json`. Jede neue Meldung ersetzt die Datei; es gibt keinen
Verlauf, den führt Zabbix. Inhalt:

```json
{"format":1,"anlage":"kunde-meier","modul_format":1,"version":"11.0.0.15","empfangen":1797590400,
 "werte":{"lizenz_gueltig":true,"uptime_s":86400,"disk_pct":41, "…": "…"}}
```

Gespeichert werden nur die Felder aus der Tabelle unten, keine IP-Adresse und kein Schlüssel. Der Ordner
wird mit den Rechten 0700 angelegt. Liegt er im Webroot, legt das Skript eine `.htaccess` mit
`Require all denied` hinein. Das wirkt nur unter Apache; unter nginx den Ordner selbst sperren oder ihn
außerhalb des Webroots anlegen.

### 2. Modul auf der Anlage

1. Admin-Oberfläche › Module › Modul-Library › **Modul importieren** › „Modul mittels Upload
   installieren“ › `modul/SF-Bridge.sfm`.
2. Module › Modul-Konfiguration › neue Instanz von **SF-Bridge** anlegen:
   - **Schluessel**: der Schlüssel dieser Anlage aus `config.php`
   - **URL**: z. B. `https://ihr-server.de/relay/sf-bridge.php`
   - **Zeitplan**: Vorgabe alle 5 Minuten
3. Instanz aktivieren. Die erste Meldung kommt beim nächsten Lauf des Zeitplans. Das Protokoll der Instanz
   zeigt „SF-Bridge gemeldet, HTTP-Status: 200“.

Getestet mit STARFACE 11.0. Das Modul läuft mit den Rechten des Moduldienstes und liest nur Werte, die
die Anlage selbst bereitstellt.

Wer das Modul im Moduldesigner ändert, behält am besten die Modulkennung. Zu ihr gehört der Wert
`noLicenseId` im Moduldeskriptor. Bei einer selbst erfundenen Kennung meldet die Anlage beim Aktivieren
„Unzureichende Modullizenz“. Eine neue Kennung mit gültigem Wert entsteht, wenn man das Modul in der
Modul-Library der Anlage klont.

### 3. Zabbix

1. Datenerfassung › Vorlagen › Importieren › `zabbix/sf-bridge-vorlage.yaml`.
2. Je Anlage einen Host ohne Schnittstelle anlegen, die Vorlage **SF-Bridge STARFACE** verknüpfen und
   am Host diese Makros setzen:

   | Makro | Wert |
   |---|---|
   | `{$SFBRIDGE.URL}` | Adresse des Empfangsskripts, z. B. `https://ihr-server.de/relay/sf-bridge.php` |
   | `{$SFBRIDGE.ANLAGE}` | Kennung der Anlage aus `config.php` |
   | `{$SFBRIDGE.TOKEN}` | `lese_token` aus `config.php`, als Geheimtext |

Die Schwellen der Auslöser stehen als Makros in der Vorlage und lassen sich je Host überschreiben.

## Werte

| Feld | Bedeutung | Auslöser (Vorgabe) |
|---|---|---|
| `version` | STARFACE-Version | neue Version (Info) |
| `lizenz_gueltig` | Lizenz gültig | ungültig (hoch) |
| `uptime_s` | Laufzeit | Neustart (Info) |
| `disk_pct`, `disk_free_mb` | Platte belegt, frei | über 85 % (Warnung), über 95 % (hoch) |
| `mem_avail_mb`, `mem_total_mb` | Arbeitsspeicher | unter 10 % frei für 15 Minuten |
| `load1`, `cpu_kerne`, `cpu_pct` | Last und CPU | über 90 % für 15 Minuten |
| `backup_log_zeit` | Backup-Protokoll zuletzt geschrieben | älter als 26 Stunden |
| `zert_web_ende`, `zert_sip_ende` | Ablauf der Zertifikate (Web, SIP-TLS) | Web oder SIP unter 30 Tagen |
| `leitungen_gesamt`, `leitungen_registriert` | Leitungen eingerichtet und angemeldet | weniger angemeldet als zuvor höchstens (hoch) |
| `telefone_online`, `telefone_offline` | Telefone | mehr als 20 % offline für 30 Minuten |
| `gespraeche_aktiv`, `kanaele_aktiv` | laufende Gespräche und Kanäle | – |
| `module_library`, `module_konfigurationen` | installierte Module und angelegte Modul-Konfigurationen (ab Modulversion 2) | Zahl der Module geändert (hoch) |

Dazu kommt ein Alarm, wenn die Anlage länger als 15 Minuten nicht gemeldet hat.

Drei Werte haben Grenzen:

- **Leitungen:** Verglichen wird mit dem Höchststand der letzten 24 Stunden, nicht mit der Zahl
  eingerichteter Leitungen. Eine Leitung wie STARFACE Connect ist fast nie angemeldet und würde sonst
  ständig Alarm auslösen.
- **Backup:** Gemessen wird, wann das Backup-Protokoll zuletzt geschrieben wurde, nicht ob die Sicherung
  gelang.
- **Module:** Gemeldet wird nur die Zahl. Wird ein Modul gegen ein anderes getauscht, bleibt sie gleich, und es
  gibt keinen Alarm.

Die Zahl der Benutzer meldet das Modul nicht. Dafür bräuchte es Zugangsdaten zur Anlage.

## Sicherheit

- Jede Anlage hat einen eigenen Schlüssel. Zabbix liest mit einem eigenen Token. Mit dem Schlüssel einer
  Anlage lässt sich nichts lesen.
- Schlüssel werden in konstanter Zeit verglichen (`hash_equals`).
- Gespeichert wird nur die letzte Meldung je Anlage, ohne IP-Adresse und ohne Verlauf.
- Die Moduldatei enthält keinen Schlüssel. Er wird erst in der Instanz auf der Anlage eingetragen.

## Tests

Der Kettentest lief am 18.12.2026 im Büronetz: Anlage (STARFACE 11.0.0.15) → Empfangsskript → Zabbix 7.4
mit dieser Vorlage. Alle 18 Felder kamen an, Zabbix leitete alle 22 abgeleiteten Werte ab.


```
sh test/relay-test.sh
```

Startet `php -S` auf 127.0.0.1, schickt gültige und ungültige Meldungen und prüft die Antworten.

## Lizenz und Marken

MIT, siehe [LICENSE](LICENSE).

SF-Bridge ist ein Projekt der [maennchen1.de](https://maennchen1.de), STARFACE Certified Partner. Es ist **kein Produkt der STARFACE
GmbH**, und STARFACE leistet dafür keinen Support. STARFACE ist eine eingetragene Marke der STARFACE GmbH.
Zabbix ist eine Marke der Zabbix LLC.
