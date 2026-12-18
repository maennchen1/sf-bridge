#!/usr/bin/env python3
"""Einmalige Ableitung von modul/quelle aus dem Modul „Versionsmeldung“ v25 von maennchen1.

Aufruf: python3 modul/aus-versionsmeldung-ableiten.py <Ordner mit module-descriptor.xml>
Ändert den Ordner an Ort und Stelle. Bleibt als Nachweis, was gegenüber dem
internen Modul geändert wurde; künftige Änderungen direkt in modul/quelle.
"""
import hashlib
import re
import sys

ALT_ID = '5cece9e4-67a3-4a08-97cb-2f2e8c11e637'
# Kennung und noLicenseId stammen aus einem Klon, den STARFACE 11.0.0.15 selbst erzeugt hat.
# noLicenseId gehört zur Kennung; eine selbst erfundene Kennung gilt als lizenzpflichtig.
NEU_ID = '630806d0-a5d6-4f1c-8f8e-966eff4ae8bf'
NEU_NOLICENSE = '1264ac56ba57a961a368518d26561f814b19a4b5'

ordner = sys.argv[1]
pfad = f'{ordner}/module-descriptor.xml'
x = open(pfad, encoding='utf-8').read()


def ersetze(alt, neu, anzahl=1):
	global x
	gefunden = x.count(alt)
	if gefunden != anzahl:
		sys.exit(f'Erwartet {anzahl}x, gefunden {gefunden}x: {alt[:80]}')
	x = x.replace(alt, neu)


# Eigene Kennung, damit SF-Bridge neben anderen Modulen bestehen kann.
ersetze(ALT_ID, NEU_ID, 5)
ersetze('name="Versionsmeldung" specVersion="5" vendor="maennchen1" version="25">',
	'name="SF-Bridge" specVersion="5" vendor="maennchen1" version="1">')
ersetze('<value>Versionsmeldung</value>', '<value>SF-Bridge</value>')

ersetze('<noLicenseId>709f107082b7192532ac92179c8ae6c1fceefa74</noLicenseId>', '<noLicenseId>' + NEU_NOLICENSE + '</noLicenseId>')

# writeHash ist SHA-1 der Modulkennung; passt er nicht, gilt das Modul als kennwortgeschützt.
ersetze('<writeHash>' + hashlib.sha1(ALT_ID.encode()).hexdigest() + '</writeHash>',
	'<writeHash>' + hashlib.sha1(NEU_ID.encode()).hexdigest() + '</writeHash>')

# Keine Vorgabe-URL: Ein fremdes Modul darf ab Werk nichts an maennchen1 senden.
ersetze('<value>https://api.maennchen1.de/monitor/</value>', '<value></value>')
ersetze('<defaultValue>https://api.maennchen1.de/monitor/</defaultValue>', '<defaultValue></defaultValue>')

# Formatnummer der Meldung.
ersetze('<value>{"version":"</value>', '<value>{"format":1,"version":"</value>')
ersetze('# maennchen1 Versionsmeldung: Systemwerte', '# SF-Bridge: Systemwerte')
ersetze('<value>Version gemeldet, HTTP-Status: </value>', '<value>SF-Bridge gemeldet, HTTP-Status: </value>')

# Hinweistexte der Einstellungen (je zweimal: Beschreibung und Sprachschlüssel).
SCHLUESSEL_ALT = 'Pflichtfeld: Schluessel aus base2 (Kunde, Reiter STARFACE, Kopierknopf). Ohne gueltigen Schluessel lehnt die API die Meldung ab.'
SCHLUESSEL_NEU = 'Pflichtfeld: Schluessel dieser Anlage aus der config.php des Empfangsskripts (mindestens 32 Zeichen).'
ZEITPLAN_ALT = 'Wie oft die Anlage Version und Werte meldet. Standard alle 5 Minuten (fuer Diagramme in Zabbix). Haeufiger lehnt die API ab (429).'
ZEITPLAN_NEU = 'Wie oft die Anlage meldet. Standard alle 5 Minuten, passend zur Zabbix-Vorlage. Kuerzer als der Mindestabstand im Empfangsskript wird abgelehnt (429).'
URL_ALT = 'Ziel der Versionsmeldung (Monitoring-API von maennchen1). Nur zum Testen aendern.'
URL_NEU = 'Pflichtfeld: Adresse des Empfangsskripts, z. B. https://ihr-server.de/relay/sf-bridge.php'
ersetze(SCHLUESSEL_ALT, SCHLUESSEL_NEU, 2)
ersetze(ZEITPLAN_ALT, ZEITPLAN_NEU, 2)
ersetze(URL_ALT, URL_NEU, 2)

ersetze('    <description></description>\n    <descriptionURL></descriptionURL>\n    <disabled>false</disabled>\n    <inputVars>',
	'    <description>SF-Bridge: meldet Systemwerte der Anlage an ein Empfangsskript fuer Zabbix. MIT-Lizenz. '
	'Kein Produkt der STARFACE GmbH.</description>\n'
	'    <descriptionURL>https://github.com/maennchen1/sf-bridge</descriptionURL>\n'
	'    <disabled>false</disabled>\n    <inputVars>')

# Beschreibungstexte der STARFACE-Bausteine entfernen: Sie gehören STARFACE, nicht uns.
# Der Designer zeigt sie aus seiner eigenen Bausteinbibliothek an.
def ohne_texte(treffer):
	return re.sub(r'<description>.*?</description>', '<description></description>', treffer.group(0), flags=re.S)


x, n = re.subn(r'<functionCall .*?</functionCall>', ohne_texte, x, flags=re.S)
if n != 14:
	sys.exit(f'Erwartet 14 Bausteine, gefunden {n}')

open(pfad, 'w', encoding='utf-8').write(x)

manifest = f'{ordner}/META-INF/MANIFEST.MF'
m = open(manifest, encoding='utf-8').read()
if ALT_ID not in m:
	sys.exit('Kennung nicht im MANIFEST')
open(manifest, 'w', encoding='utf-8').write(m.replace(ALT_ID, NEU_ID))
print('abgeleitet:', pfad)
