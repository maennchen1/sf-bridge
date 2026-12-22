#!/usr/bin/env python3
"""Erzeugt zabbix/sf-bridge-vorlage.yaml (Zabbix 7.0). Aufruf: python3 zabbix/vorlage-bauen.py

Die Vorlage wird erzeugt statt von Hand gepflegt, damit Schlüssel, Auslöser und UUIDs
zusammenpassen. Die UUIDs sind fest (uuid5), ein erneuter Import ersetzt also nur.
"""
import os
import uuid

T = 'SF-Bridge STARFACE'
NS = uuid.UUID('6f1c1d2e-8a1b-4c55-9a8e-5b2f0c7e2d10')


def uid(name):
	# Zabbix verlangt UUIDs der Version 4; fest abgeleitet, damit ein erneuter Import ersetzt.
	return uuid.UUID(bytes=uuid.uuid5(NS, name).bytes, version=4).hex


MAKROS = [
	('{$SFBRIDGE.URL}', 'https://ihr-server.de/relay/sf-bridge.php', 'Adresse des Empfangsskripts'),
	('{$SFBRIDGE.ANLAGE}', 'beispiel-anlage', 'Kennung der Anlage aus config.php'),
	('{$SFBRIDGE.TOKEN}', '', 'Lese-Token aus config.php (am Host als Geheimtext setzen)'),
	('{$SFBRIDGE.NODATA}', '15m', 'Alarm, wenn so lange keine Meldung der Anlage kam'),
	('{$SFBRIDGE.DISK.WARN}', '85', 'Platte belegt in %, Warnung'),
	('{$SFBRIDGE.DISK.CRIT}', '95', 'Platte belegt in %, hoch'),
	('{$SFBRIDGE.BACKUP.MAX}', '26h', 'Höchstalter des Backup-Protokolls'),
	('{$SFBRIDGE.CERT.MIN}', '30d', 'Mindestrestlaufzeit der Zertifikate (Web und SIP)'),
	('{$SFBRIDGE.PHONES.OFFLINE.MAX}', '20', 'Telefone offline in %, Warnung nach 30 Minuten'),
	('{$SFBRIDGE.MEM.MIN}', '10', 'Arbeitsspeicher frei in %, Warnung nach 15 Minuten'),
	('{$SFBRIDGE.CPU.MAX}', '90', 'CPU-Last in %, Warnung nach 15 Minuten'),
	('{$SFBRIDGE.LINES.WINDOW}', '24h', 'Zeitraum für den Höchststand angemeldeter Leitungen'),
]


def wert(schluessel, name, pfad, einheit='', typ='UNSIGNED', vorverarbeitung=None, beschreibung='', fehler_verwerfen=True):
	pre = [{'type': 'JSONPATH', 'parameters': [pfad]}]
	if fehler_verwerfen:
		pre[0]['error_handler'] = 'DISCARD_VALUE'
	pre += vorverarbeitung or []
	item = {
		'uuid': uid('item ' + schluessel),
		'name': name,
		'type': 'DEPENDENT',
		'key': schluessel,
		'delay': '0',
		'history': '31d',
		'value_type': typ,
		'description': beschreibung,
		'preprocessing': pre,
		'master_item': {'key': 'sfbridge.raw'},
		'tags': [{'tag': 'component', 'value': 'starface'}],
	}
	if einheit:
		item['units'] = einheit
	if typ in ('CHAR', 'TEXT'):
		item['trends'] = '0'
	return item


MB = [{'type': 'MULTIPLIER', 'parameters': ['1048576']}]

ITEMS = [
	{
		'uuid': uid('item sfbridge.raw'),
		'name': 'Rohdaten vom Empfangsskript',
		'type': 'HTTP_AGENT',
		'key': 'sfbridge.raw',
		'delay': '5m',
		'history': '0',
		'value_type': 'TEXT',
		'trends': '0',
		'timeout': '10s',
		'url': '{$SFBRIDGE.URL}',
		'query_fields': [{'name': 'anlage', 'value': '{$SFBRIDGE.ANLAGE}'}],
		'headers': [{'name': 'Authorization', 'value': 'Bearer {$SFBRIDGE.TOKEN}'}],
		'description': 'Letzte Meldung der Anlage als JSON. Alle anderen Werte werden daraus abgeleitet.',
		'tags': [{'tag': 'component', 'value': 'raw'}],
	},
	wert('sfbridge.alter', 'Alter der letzten Meldung', '$.alter_s', 's', fehler_verwerfen=False),
	wert('sfbridge.version', 'STARFACE-Version', '$.version', typ='CHAR',
		vorverarbeitung=[{'type': 'DISCARD_UNCHANGED_HEARTBEAT', 'parameters': ['1d']}]),
	wert('sfbridge.lizenz', 'Lizenz gültig', '$.werte.lizenz_gueltig',
		vorverarbeitung=[{'type': 'BOOL_TO_DECIMAL', 'parameters': ['']}]),
	wert('sfbridge.uptime', 'Laufzeit', '$.werte.uptime_s', 'uptime'),
	wert('sfbridge.disk.pct', 'Platte belegt', '$.werte.disk_pct', '%', typ='FLOAT'),
	wert('sfbridge.disk.free', 'Platte frei', '$.werte.disk_free_mb', 'B', vorverarbeitung=MB),
	wert('sfbridge.mem.avail', 'Arbeitsspeicher frei', '$.werte.mem_avail_mb', 'B', vorverarbeitung=MB),
	wert('sfbridge.mem.total', 'Arbeitsspeicher gesamt', '$.werte.mem_total_mb', 'B', vorverarbeitung=MB),
	{
		**wert('sfbridge.mem.pct', 'Arbeitsspeicher frei in %', '$.werte', '%', typ='FLOAT'),
		'preprocessing': [{'type': 'JAVASCRIPT', 'parameters': [
			'var w = JSON.parse(value).werte;\n'
			'if (!w || !(w.mem_total_mb > 0) || typeof w.mem_avail_mb !== "number") { throw "keine Angabe"; }\n'
			'return Math.round(1000 * w.mem_avail_mb / w.mem_total_mb) / 10;'
		], 'error_handler': 'DISCARD_VALUE'}],
	},
	wert('sfbridge.load1', 'Last (1 Minute)', '$.werte.load1', typ='FLOAT'),
	wert('sfbridge.cpu.kerne', 'CPU-Kerne', '$.werte.cpu_kerne'),
	wert('sfbridge.cpu.pct', 'CPU-Auslastung', '$.werte.cpu_pct', '%', typ='FLOAT'),
	wert('sfbridge.backup.zeit', 'Backup-Protokoll zuletzt geschrieben', '$.werte.backup_log_zeit', 'unixtime',
		beschreibung='Zeitpunkt, zu dem das Backup-Protokoll zuletzt geschrieben wurde. Zeigt einen Lauf, nicht dessen Erfolg.'),
	wert('sfbridge.zert.web', 'Zertifikat Weboberfläche (Port 50081) gültig bis', '$.werte.zert_web_ende', 'unixtime'),
	wert('sfbridge.zert.sip', 'Zertifikat SIP-TLS (Port 5061) gültig bis', '$.werte.zert_sip_ende', 'unixtime'),
	wert('sfbridge.leitungen.gesamt', 'Leitungen eingerichtet', '$.werte.leitungen_gesamt'),
	wert('sfbridge.leitungen.reg', 'Leitungen angemeldet', '$.werte.leitungen_registriert'),
	wert('sfbridge.telefone.online', 'Telefone online', '$.werte.telefone_online'),
	wert('sfbridge.telefone.offline', 'Telefone offline', '$.werte.telefone_offline'),
	{
		**wert('sfbridge.telefone.offline.pct', 'Telefone offline in %', '$.werte', '%', typ='FLOAT'),
		'preprocessing': [{'type': 'JAVASCRIPT', 'parameters': [
			'var w = JSON.parse(value).werte;\n'
			'if (!w) { throw "keine Angabe"; }\n'
			'var s = (w.telefone_online || 0) + (w.telefone_offline || 0);\n'
			'return s > 0 ? Math.round(1000 * w.telefone_offline / s) / 10 : 0;'
		], 'error_handler': 'DISCARD_VALUE'}],
	},
	wert('sfbridge.gespraeche', 'Gespräche aktiv', '$.werte.gespraeche_aktiv'),
	wert('sfbridge.kanaele', 'Kanäle aktiv', '$.werte.kanaele_aktiv'),
	wert('sfbridge.module.library', 'Module in der Library', '$.werte.module_library',
		vorverarbeitung=[{'type': 'DISCARD_UNCHANGED_HEARTBEAT', 'parameters': ['1d']}],
		beschreibung='Zahl der installierten Module. Ab Modulversion 2.'),
	wert('sfbridge.module.konfig', 'Modul-Konfigurationen', '$.werte.module_konfigurationen',
		vorverarbeitung=[{'type': 'DISCARD_UNCHANGED_HEARTBEAT', 'parameters': ['1d']}],
		beschreibung='Zahl der angelegten Modul-Konfigurationen, aktiv oder nicht. Ab Modulversion 2.'),
]

for i in ITEMS:
	if i['key'] == 'sfbridge.lizenz':
		i['valuemap'] = {'name': 'SF-Bridge Lizenz'}


def k(schluessel):
	return f'/{T}/{schluessel}'


def ausloeser(name, ausdruck, stufe, beschreibung='', abhaengig=None, manuell=False):
	t = {
		'uuid': uid('trigger ' + name),
		'expression': ausdruck,
		'name': name,
		'priority': stufe,
		'description': beschreibung,
		'tags': [{'tag': 'scope', 'value': 'availability'}],
	}
	if manuell:
		t['manual_close'] = 'YES'
	if abhaengig:
		t['dependencies'] = [{'name': abhaengig, 'expression': next(x['expression'] for x in TRIGGERS if x['name'] == abhaengig)}]
	return t


TRIGGERS = []
TRIGGERS += [
	ausloeser('STARFACE: keine Meldung seit {$SFBRIDGE.NODATA}',
		f'last({k("sfbridge.alter")})>{{$SFBRIDGE.NODATA}} or nodata({k("sfbridge.alter")},{{$SFBRIDGE.NODATA}})=1',
		'HIGH', 'Die Anlage meldet nicht mehr, oder Zabbix erreicht das Empfangsskript nicht. Alle anderen Werte sind dann veraltet.'),
	ausloeser('STARFACE: Platte über {$SFBRIDGE.DISK.CRIT} % belegt',
		f'last({k("sfbridge.disk.pct")})>{{$SFBRIDGE.DISK.CRIT}}', 'HIGH'),
]
TRIGGERS += [
	ausloeser('STARFACE: Platte über {$SFBRIDGE.DISK.WARN} % belegt',
		f'last({k("sfbridge.disk.pct")})>{{$SFBRIDGE.DISK.WARN}}', 'WARNING',
		abhaengig='STARFACE: Platte über {$SFBRIDGE.DISK.CRIT} % belegt'),
	ausloeser('STARFACE: Leitung abgemeldet',
		f'max({k("sfbridge.leitungen.reg")},15m)<max({k("sfbridge.leitungen.reg")},{{$SFBRIDGE.LINES.WINDOW}})', 'HIGH',
		'Seit 15 Minuten sind weniger Leitungen angemeldet als zuvor höchstens. Verglichen wird mit dem Höchststand, '
		'nicht mit der Zahl eingerichteter Leitungen, weil z. B. STARFACE Connect fast nie angemeldet ist.'),
	ausloeser('STARFACE: Lizenz ungültig', f'last({k("sfbridge.lizenz")})=0', 'HIGH'),
	ausloeser('STARFACE: Backup-Protokoll älter als {$SFBRIDGE.BACKUP.MAX}',
		f'last({k("sfbridge.backup.zeit")})>0 and now()-last({k("sfbridge.backup.zeit")})>{{$SFBRIDGE.BACKUP.MAX}}', 'WARNING',
		'Gemessen wird nur, wann das Backup-Protokoll zuletzt geschrieben wurde, nicht ob die Sicherung gelang.'),
	ausloeser('STARFACE: Web-Zertifikat läuft in weniger als {$SFBRIDGE.CERT.MIN} ab',
		f'last({k("sfbridge.zert.web")})>0 and last({k("sfbridge.zert.web")})-now()<{{$SFBRIDGE.CERT.MIN}}', 'WARNING'),
	ausloeser('STARFACE: SIP-Zertifikat läuft in weniger als {$SFBRIDGE.CERT.MIN} ab',
		f'last({k("sfbridge.zert.sip")})>0 and last({k("sfbridge.zert.sip")})-now()<{{$SFBRIDGE.CERT.MIN}}', 'WARNING'),
	ausloeser('STARFACE: mehr als {$SFBRIDGE.PHONES.OFFLINE.MAX} % der Telefone offline',
		f'min({k("sfbridge.telefone.offline.pct")},30m)>{{$SFBRIDGE.PHONES.OFFLINE.MAX}}', 'WARNING'),
	ausloeser('STARFACE: Arbeitsspeicher unter {$SFBRIDGE.MEM.MIN} % frei',
		f'max({k("sfbridge.mem.pct")},15m)<{{$SFBRIDGE.MEM.MIN}}', 'WARNING'),
	ausloeser('STARFACE: CPU über {$SFBRIDGE.CPU.MAX} %',
		f'min({k("sfbridge.cpu.pct")},15m)>{{$SFBRIDGE.CPU.MAX}}', 'WARNING'),
	ausloeser('STARFACE: neu gestartet', f'last({k("sfbridge.uptime")})<10m or (count({k("sfbridge.uptime")},#2)=2 and change({k("sfbridge.uptime")})<0)', 'INFO'),
	ausloeser('STARFACE: neue Version {ITEM.LASTVALUE1}',
		f'count({k("sfbridge.version")},#2)=2 and last({k("sfbridge.version")},#1)<>last({k("sfbridge.version")},#2)', 'INFO',
		'Die Anlage meldet eine andere Version als zuvor.', manuell=True),
	ausloeser('STARFACE: Zahl der Module geändert, jetzt {ITEM.LASTVALUE1}',
		f'count({k("sfbridge.module.library")},#2)=2 and last({k("sfbridge.module.library")},#1)<>last({k("sfbridge.module.library")},#2)', 'HIGH',
		'In der Modul-Library kam ein Modul dazu oder fiel weg. War das nicht beabsichtigt, die Library sofort prüfen: '
		'Über fremde Module lässt sich eine Anlage übernehmen. Schließt sich nach spätestens einem Tag.', manuell=True),
]


def graph(name, linien):
	farben = ['1A7C11', 'F63100', '2774A4', 'A54F10', 'FC6EA3', '6C59DC']
	return {
		'uuid': uid('graph ' + name),
		'name': name,
		'graph_items': [
			{'sortorder': str(n), 'color': farben[n % len(farben)], 'item': {'host': T, 'key': s}}
			for n, s in enumerate(linien)
		],
	}


GRAPHS = [
	graph('STARFACE: CPU und Last', ['sfbridge.cpu.pct', 'sfbridge.load1']),
	graph('STARFACE: Arbeitsspeicher', ['sfbridge.mem.avail', 'sfbridge.mem.total']),
	graph('STARFACE: Platte', ['sfbridge.disk.pct']),
	graph('STARFACE: Leitungen', ['sfbridge.leitungen.reg', 'sfbridge.leitungen.gesamt']),
	graph('STARFACE: Telefone', ['sfbridge.telefone.online', 'sfbridge.telefone.offline']),
	graph('STARFACE: Gespräche und Kanäle', ['sfbridge.gespraeche', 'sfbridge.kanaele']),
]

VORLAGE = {
	'zabbix_export': {
		'version': '7.0',
		'template_groups': [{'uuid': uid('group'), 'name': 'Templates/Telephony'}],
		'templates': [{
			'uuid': uid('template'),
			'template': T,
			'name': T,
			'description': 'SF-Bridge: Werte einer STARFACE-Anlage über das Empfangsskript. '
				'Je Anlage ein Host mit dieser Vorlage; am Host {$SFBRIDGE.URL}, {$SFBRIDGE.ANLAGE} und '
				'{$SFBRIDGE.TOKEN} setzen. Lizenz MIT. https://github.com/maennchen1/sf-bridge',
			'vendor': {'name': 'maennchen1', 'version': '7.0-1'},
			'groups': [{'name': 'Templates/Telephony'}],
			'items': ITEMS,
			'macros': [
				{'macro': m, 'value': v, 'description': b, **({'type': 'SECRET_TEXT'} if 'TOKEN' in m else {})}
				for m, v, b in MAKROS
			],
			'valuemaps': [{
				'uuid': uid('valuemap lizenz'),
				'name': 'SF-Bridge Lizenz',
				'mappings': [{'value': '0', 'newvalue': 'ungültig'}, {'value': '1', 'newvalue': 'gültig'}],
			}],
		}],
		'triggers': TRIGGERS,
		'graphs': GRAPHS,
	}
}


def yaml_text(s, einzug):
	s = str(s)
	if '\n' in s:
		zeilen = s.split('\n')
		return '|-\n' + '\n'.join(einzug + '  ' + z for z in zeilen)
	return "'" + s.replace("'", "''") + "'"


def yaml(obj, einzug=''):
	zeilen = []
	if isinstance(obj, dict):
		for key, wert in obj.items():
			if isinstance(wert, (dict, list)) and wert:
				zeilen.append(f'{einzug}{key}:')
				zeilen.append(yaml(wert, einzug + '  '))
			elif isinstance(wert, (dict, list)):
				zeilen.append(f'{einzug}{key}: ' + ('{}' if isinstance(wert, dict) else '[]'))
			else:
				zeilen.append(f'{einzug}{key}: {yaml_text(wert, einzug)}')
	else:
		for eintrag in obj:
			if isinstance(eintrag, dict):
				inhalt = yaml(eintrag, einzug + '  ').split('\n')
				inhalt[0] = einzug + '- ' + inhalt[0][len(einzug) + 2:]
				zeilen.append('\n'.join(inhalt))
			else:
				zeilen.append(f'{einzug}- {yaml_text(eintrag, einzug)}')
	return '\n'.join(zeilen)


ziel = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'sf-bridge-vorlage.yaml')
with open(ziel, 'w', encoding='utf-8') as f:
	f.write(yaml(VORLAGE) + '\n')
print(ziel, len(ITEMS), 'Werte,', len(TRIGGERS), 'Auslöser,', len(GRAPHS), 'Diagramme')
