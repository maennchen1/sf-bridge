<?php
/**
 * SF-Bridge – Einstellungen. Als config.php neben sf-bridge.php ablegen
 * oder den Pfad in der Umgebungsvariable SF_BRIDGE_CONFIG angeben.
 *
 * Zufallswerte erzeugen, z. B.:  openssl rand -hex 32
 */

return [
	// Token, mit dem Zabbix die Werte abholt (mindestens 32 Zeichen).
	'lese_token' => 'HIER-ZUFALLSWERT-EINTRAGEN',

	// Je Anlage: Kennung => Schlüssel (mindestens 32 Zeichen).
	// Kennung nur Kleinbuchstaben, Ziffern und Bindestrich; sie steht später im Zabbix-Makro {$SFBRIDGE.ANLAGE}.
	// Den Schlüssel tragen Sie im Modul der Anlage unter „Schluessel“ ein.
	'anlagen' => [
		'beispiel-anlage' => 'HIER-ZUFALLSWERT-EINTRAGEN',
	],

	// Ablage der letzten Meldung je Anlage. Am besten außerhalb des Webroots.
	'datenordner' => __DIR__ . '/daten',

	// Kürzester erlaubter Abstand zwischen zwei Meldungen einer Anlage, in Sekunden.
	'mindestabstand_s' => 60,
];
