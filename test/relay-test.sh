#!/bin/sh
# Testet relay/sf-bridge.php mit dem eingebauten PHP-Server. Aufruf: sh test/relay-test.sh
set -u
cd "$(dirname "$0")/.." || exit 1
tmp=$(mktemp -d)
port=18765
key=$(printf 'k%.0s' $(seq 1 40))
tok=$(printf 't%.0s' $(seq 1 40))
cat > "$tmp/config.php" <<EOF
<?php return ['lese_token' => '$tok', 'anlagen' => ['test-anlage' => '$key'], 'datenordner' => '$tmp/daten', 'mindestabstand_s' => 60];
EOF
SF_BRIDGE_CONFIG="$tmp/config.php" php -S 127.0.0.1:$port -t relay >"$tmp/server.log" 2>&1 &
pid=$!
trap 'kill $pid 2>/dev/null; rm -rf "$tmp"' EXIT
sleep 1
url="http://127.0.0.1:$port/sf-bridge.php"
fehler=0
pruefe() { # Name, erwarteter Status, tatsächlicher Status
	if [ "$2" = "$3" ]; then echo "ok    $1 ($3)"; else echo "FEHLER $1: erwartet $2, bekommen $3"; fehler=1; fi
}
werte='"lizenz_gueltig":true,"uptime_s":383836,"disk_pct":50,"disk_free_mb":14967,"mem_avail_mb":2675,"mem_total_mb":5937,"load1":0.16,"cpu_kerne":4,"cpu_pct":0,"backup_log_zeit":1797465612,"zert_web_ende":1604734501,"zert_sip_ende":2427880949,"leitungen_gesamt":2,"leitungen_registriert":2,"telefone_online":15,"telefone_offline":0,"gespraeche_aktiv":0,"kanaele_aktiv":0,"module_library":16,"module_konfigurationen":5'

s=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data-binary "{\"format\":1,\"version\":\"11.0.0.15\",\"key\":\"falsch\",\"werte\":{}}" "$url"); pruefe "falscher Schlüssel" 403 "$s"
s=$(curl -s -o "$tmp/a.json" -w '%{http_code}' -X POST --data-binary "{\"format\":1,\"version\":\"11.0.0.15\",\"key\":\"$key\",\"werte\":{$werte,\"fremd\":1,\"disk_pct\":\"x\"}}" "$url"); pruefe "gültige Meldung" 200 "$s"
grep -q '"fremd"' "$tmp/a.json" && grep -q '"disk_pct"' "$tmp/a.json" && echo "ok    Verworfene Felder gemeldet" || { echo "FEHLER verworfen: $(cat "$tmp/a.json")"; fehler=1; }
s=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data-binary "{\"version\":\"11.0.0.15\",\"key\":\"$key\",\"werte\":{}}" "$url"); pruefe "zu häufig" 429 "$s"
s=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data-binary "$(head -c 3000 /dev/zero | tr '\0' 'x')" "$url"); pruefe "zu groß" 413 "$s"
s=$(curl -s -o /dev/null -w '%{http_code}' "$url?anlage=test-anlage"); pruefe "Abholen ohne Token" 401 "$s"
s=$(curl -s -o "$tmp/g.json" -w '%{http_code}' -H "Authorization: Bearer $tok" "$url?anlage=test-anlage"); pruefe "Abholen mit Token" 200 "$s"
grep -q '"cpu_kerne": 4' "$tmp/g.json" && grep -q '"alter_s"' "$tmp/g.json" && grep -q '"lizenz_gueltig": true' "$tmp/g.json" && grep -q '"module_library": 16' "$tmp/g.json" && grep -q '"module_konfigurationen": 5' "$tmp/g.json" && echo "ok    Werte und alter_s geliefert" || { echo "FEHLER Inhalt: $(cat "$tmp/g.json")"; fehler=1; }
s=$(curl -s -o /dev/null -w '%{http_code}' -H "X-SF-Bridge-Token: $tok" "$url?anlage=gibtsnicht"); pruefe "unbekannte Anlage" 404 "$s"
s=$(curl -s -o "$tmp/l.json" -w '%{http_code}' -H "X-SF-Bridge-Token: $tok" "$url"); pruefe "Anlagenliste" 200 "$s"
s=$(curl -s -o /dev/null -w '%{http_code}' -X PUT "$url"); pruefe "falsche Methode" 405 "$s"
[ -f "$tmp/daten/.htaccess" ] && echo "ok    .htaccess im Datenordner" || { echo "FEHLER .htaccess fehlt"; fehler=1; }
if grep -qi 'warning\|fatal\|deprecated' "$tmp/server.log"; then echo "FEHLER PHP-Meldungen:"; grep -i 'warning\|fatal\|deprecated' "$tmp/server.log"; fehler=1; fi
[ $fehler = 0 ] && echo "Alle Tests bestanden." || echo "Tests fehlgeschlagen."
exit $fehler
