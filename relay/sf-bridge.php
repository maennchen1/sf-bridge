<?php
/**
 * SF-Bridge – Empfangsskript
 *
 * Nimmt die Meldungen des STARFACE-Moduls „SF-Bridge“ an (POST) und gibt den
 * letzten Stand je Anlage an Zabbix ab (GET). Keine Datenbank, eine JSON-Datei
 * je Anlage. Lizenz: MIT, siehe LICENSE.
 *
 * https://github.com/maennchen1/sf-bridge
 */

declare(strict_types=1);

const SFB_VERSION = '1.1.0';
const SFB_MAX_BYTES = 2048;

// Erlaubte Messwerte: Name => Typ. Unbekannte Felder werden verworfen.
const SFB_FELDER = [
	'lizenz_gueltig' => 'bool',
	'uptime_s' => 'int',
	'disk_pct' => 'int',
	'disk_free_mb' => 'int',
	'mem_avail_mb' => 'int',
	'mem_total_mb' => 'int',
	'load1' => 'float',
	'cpu_kerne' => 'int',
	'cpu_pct' => 'int',
	'backup_log_zeit' => 'int',
	'zert_web_ende' => 'int',
	'zert_sip_ende' => 'int',
	'leitungen_gesamt' => 'int',
	'leitungen_registriert' => 'int',
	'telefone_online' => 'int',
	'telefone_offline' => 'int',
	'gespraeche_aktiv' => 'int',
	'kanaele_aktiv' => 'int',
	'module_library' => 'int',
	'module_konfigurationen' => 'int',
];

function sfb_antwort(int $status, array $daten): never
{
	http_response_code($status);
	header('Content-Type: application/json; charset=utf-8');
	header('Cache-Control: no-store');
	header('X-Content-Type-Options: nosniff');
	echo json_encode($daten, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT), "\n";
	exit;
}

function sfb_config(): array
{
	$datei = getenv('SF_BRIDGE_CONFIG') ?: __DIR__ . '/config.php';
	if (!is_file($datei)) {
		sfb_antwort(500, ['fehler' => 'config.php fehlt (Vorlage: config.example.php)']);
	}
	$config = require $datei;
	$token = (string) ($config['lese_token'] ?? '');
	if (strlen($token) < 32 || str_contains($token, 'HIER-')) {
		sfb_antwort(500, ['fehler' => 'lese_token in config.php fehlt oder ist kürzer als 32 Zeichen']);
	}
	foreach (($config['anlagen'] ?? []) as $kennung => $schluessel) {
		if (!preg_match('/^[a-z0-9][a-z0-9-]{0,62}$/', (string) $kennung)) {
			sfb_antwort(500, ['fehler' => 'Ungültige Anlagenkennung in config.php (nur a-z, 0-9, -)']);
		}
		if (strlen((string) $schluessel) < 32 || str_contains((string) $schluessel, 'HIER-')) {
			sfb_antwort(500, ['fehler' => "Schlüssel der Anlage $kennung fehlt oder ist kürzer als 32 Zeichen"]);
		}
	}
	$config['datenordner'] = rtrim((string) ($config['datenordner'] ?? __DIR__ . '/daten'), '/');
	$config['mindestabstand_s'] = (int) ($config['mindestabstand_s'] ?? 60);
	return $config;
}

function sfb_datenordner(string $ordner): void
{
	if (!is_dir($ordner) && !mkdir($ordner, 0700, true) && !is_dir($ordner)) {
		sfb_antwort(500, ['fehler' => 'Datenordner kann nicht angelegt werden']);
	}
	// Schutz, falls der Ordner im Webroot liegt (Apache).
	$htaccess = $ordner . '/.htaccess';
	if (!is_file($htaccess)) {
		@file_put_contents($htaccess, "Require all denied\n");
	}
}

function sfb_anlage_zum_schluessel(array $anlagen, string $schluessel): ?string
{
	$treffer = null;
	// Alle Einträge vergleichen, damit die Laufzeit nichts verrät.
	foreach ($anlagen as $kennung => $soll) {
		if (hash_equals((string) $soll, $schluessel)) {
			$treffer = (string) $kennung;
		}
	}
	return $treffer;
}

function sfb_wert(mixed $wert, string $typ): int|float|bool|null
{
	return match ($typ) {
		'bool' => is_bool($wert) ? $wert : (($wert === 0 || $wert === 1) ? (bool) $wert : null),
		'int' => (is_int($wert) || (is_float($wert) && floor($wert) === $wert)) ? (int) $wert : null,
		'float' => (is_int($wert) || is_float($wert)) ? (float) $wert : null,
		default => null,
	};
}

function sfb_annehmen(array $config): never
{
	$roh = file_get_contents('php://input', false, null, 0, SFB_MAX_BYTES + 1);
	if ($roh === false || $roh === '') {
		sfb_antwort(400, ['fehler' => 'Leere Meldung']);
	}
	if (strlen($roh) > SFB_MAX_BYTES) {
		sfb_antwort(413, ['fehler' => 'Meldung größer als ' . SFB_MAX_BYTES . ' Bytes']);
	}
	$meldung = json_decode($roh, true);
	if (!is_array($meldung)) {
		sfb_antwort(400, ['fehler' => 'Kein gültiges JSON']);
	}
	$kennung = sfb_anlage_zum_schluessel($config['anlagen'] ?? [], (string) ($meldung['key'] ?? ''));
	if ($kennung === null) {
		sfb_antwort(403, ['fehler' => 'Unbekannter Schlüssel']);
	}

	$datei = $config['datenordner'] . '/' . $kennung . '.json';
	if (is_file($datei) && time() - (int) filemtime($datei) < $config['mindestabstand_s']) {
		sfb_antwort(429, ['fehler' => 'Zu häufig, Mindestabstand ' . $config['mindestabstand_s'] . ' s']);
	}

	$verworfen = [];
	$version = $meldung['version'] ?? null;
	if (!is_string($version) || !preg_match('/^\d{1,4}(\.\d{1,6}){0,4}$/', $version)) {
		$version = null;
		$verworfen[] = 'version';
	}
	$werte = [];
	foreach ((is_array($meldung['werte'] ?? null) ? $meldung['werte'] : []) as $name => $wert) {
		$typ = SFB_FELDER[$name] ?? null;
		$sauber = $typ === null ? null : sfb_wert($wert, $typ);
		if ($sauber === null) {
			$verworfen[] = (string) $name;
			continue;
		}
		$werte[$name] = $sauber;
	}

	$satz = [
		'format' => 1,
		'anlage' => $kennung,
		'modul_format' => is_int($meldung['format'] ?? null) ? $meldung['format'] : 0,
		'version' => $version,
		'empfangen' => time(),
		'werte' => $werte,
	];
	sfb_datenordner($config['datenordner']);
	$tmp = $datei . '.' . bin2hex(random_bytes(4)) . '.tmp';
	if (file_put_contents($tmp, json_encode($satz, JSON_UNESCAPED_SLASHES)) === false || !rename($tmp, $datei)) {
		@unlink($tmp);
		sfb_antwort(500, ['fehler' => 'Speichern fehlgeschlagen']);
	}
	sfb_antwort(200, ['ok' => true, 'anlage' => $kennung, 'verworfen' => $verworfen]);
}

function sfb_lese_token(): string
{
	$auth = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
	if (preg_match('/^Bearer\s+(\S+)$/i', $auth, $m)) {
		return $m[1];
	}
	return (string) ($_SERVER['HTTP_X_SF_BRIDGE_TOKEN'] ?? '');
}

function sfb_abgeben(array $config): never
{
	if (!hash_equals((string) $config['lese_token'], sfb_lese_token())) {
		sfb_antwort(401, ['fehler' => 'Lese-Token fehlt oder ist falsch']);
	}
	$kennung = (string) ($_GET['anlage'] ?? '');

	// Ohne Kennung: Liste aller Anlagen (für die Übersicht oder eine Zabbix-Erkennung).
	if ($kennung === '') {
		$liste = [];
		foreach (array_keys($config['anlagen'] ?? []) as $k) {
			$datei = $config['datenordner'] . '/' . $k . '.json';
			$satz = is_file($datei) ? json_decode((string) file_get_contents($datei), true) : null;
			$liste[] = [
				'anlage' => (string) $k,
				'version' => $satz['version'] ?? null,
				'alter_s' => is_array($satz) ? time() - (int) $satz['empfangen'] : null,
			];
		}
		sfb_antwort(200, ['sf_bridge' => SFB_VERSION, 'anlagen' => $liste]);
	}

	if (!array_key_exists($kennung, $config['anlagen'] ?? [])) {
		sfb_antwort(404, ['fehler' => 'Anlage unbekannt']);
	}
	$datei = $config['datenordner'] . '/' . $kennung . '.json';
	$satz = is_file($datei) ? json_decode((string) file_get_contents($datei), true) : null;
	if (!is_array($satz)) {
		sfb_antwort(404, ['fehler' => 'Noch keine Meldung von dieser Anlage']);
	}
	$satz['alter_s'] = time() - (int) $satz['empfangen'];
	sfb_antwort(200, $satz);
}

$config = sfb_config();
match ($_SERVER['REQUEST_METHOD'] ?? '') {
	'POST' => sfb_annehmen($config),
	'GET' => sfb_abgeben($config),
	default => sfb_antwort(405, ['fehler' => 'Nur GET und POST']),
};
