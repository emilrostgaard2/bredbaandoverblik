<?php
/* bredbaandoverblik.dk: udbydere på én adresse, alle teknologier.
 *
 * Spørger Digitaliseringsstyrelsens officielle API (tjekditnet.dk, "API-funktion med
 * selskabsnavne") om én adresse ad gangen, når en besøgende vælger en adresse.
 * Ingen scraping: API'et er lavet til netop dette (opslag på enkelte adresser).
 *
 * Ligger GitHub-secret TJEKDITNET_UID, skriver deploy-workflowet den i config.php (ikke i git).
 */
declare(strict_types=1);
ini_set('display_errors', '0');   // en advarsel foran svaret gør JSON ulæselig
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex');

function svar(int $kode, array $data): void { http_response_code($kode); echo json_encode($data, JSON_UNESCAPED_UNICODE); exit; }

// Findes config.php, spørges API'et direkte. Ellers hentes styrelsens svar gennem Emils egen side internetudbydere.nu,
// som allerede har et bruger-id. Nøglen kommer altså hverken i dette lager eller i browseren.
$TJEKDITNET_UID = '';
$cfg = __DIR__ . '/config.php';
if (is_file($cfg)) require $cfg;

$id = strtolower((string)($_POST['id'] ?? $_GET['id'] ?? ''));
if (!preg_match('/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/', $id)) svar(400, ['fejl' => 'ugyldigt id']);

// Kun egne sider må kalde (afviser andres brug af proxyen)
$ref = (string)($_SERVER['HTTP_REFERER'] ?? '');
if ($ref !== '' && strpos($ref, 'https://bredbaandoverblik.dk/') !== 0) svar(403, ['fejl' => 'forbudt']);

$mappe = __DIR__ . '/cache';
if (!is_dir($mappe)) @mkdir($mappe, 0700, true);

// Enkel hastighedsbegrænsning: højst 20 opslag pr. minut pr. IP (IP gemmes kun som hash i 1 minut)
$ipfil = $mappe . '/ip-' . substr(hash('sha256', ($_SERVER['REMOTE_ADDR'] ?? '') . date('YmdHi')), 0, 20);
$n = is_file($ipfil) ? (int)file_get_contents($ipfil) : 0;
if ($n >= 20) svar(429, ['fejl' => 'for mange opslag']);
file_put_contents($ipfil, (string)($n + 1));
foreach (glob($mappe . '/ip-*') ?: [] as $f) { if (filemtime($f) < time() - 120) @unlink($f); }

// Svar gemmes i 7 dage pr. adresse, så samme adresse ikke slås op igen
$cf = $mappe . '/a-' . $id . '.json';
if (is_file($cf) && filemtime($cf) > time() - 7 * 86400) { echo file_get_contents($cf); exit; }

$url = $TJEKDITNET_UID !== ''
     ? 'https://tjekditnet.dk/pls/wopdprod/tdn_feed_provider?uid=' . rawurlencode($TJEKDITNET_UID) . '&adgadrid=' . rawurlencode($id) . '&format=xml'
     : 'https://internetudbydere.nu/api/tjek.php?raa=1&id=' . rawurlencode($id);
$xml = false;
if (function_exists('curl_init')) {
    $c = curl_init($url);
    curl_setopt_array($c, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 7, CURLOPT_CONNECTTIMEOUT => 3, CURLOPT_USERAGENT => 'bredbaandoverblik.dk adressetjek']);
    $xml = curl_exec($c);
    if (curl_getinfo($c, CURLINFO_HTTP_CODE) !== 200) $xml = false;
} else {
    $xml = @file_get_contents($url, false, stream_context_create(['http' => ['timeout' => 7, 'header' => "User-Agent: bredbaandoverblik.dk adressetjek\r\n"]]));
}
if ($xml === false || trim($xml) === '') svar(502, ['fejl' => 'ingen svar fra tjekditnet']);

libxml_use_internal_errors(true);
$doc = simplexml_load_string($xml, 'SimpleXMLElement', LIBXML_NONET);
if ($doc === false) svar(502, ['fejl' => 'uforståeligt svar']);

$alle = [];
$pr = [];
$mobil = [];
foreach ($doc->xpath('/daekninger/daekning') ?: [] as $d) {
    $tek = trim((string)$d->teknologi);
    if (isset($d->download_mbits)) {   // mobilt bredbånd: ét net pr. operatør
        $net = trim((string)$d->{'operatør'});
        if ($net !== '') $mobil[$net] = (int)$d->download_mbits;
        continue;
    }
    foreach ($d->xpath('udbydere/udbyder') ?: [] as $u) {   // kun udbydere til private, ikke udbydere_kun_erhverv
        $navn = trim((string)$u->navn);
        if ($navn !== '') { $alle[$navn] = true; $pr[$tek][$navn] = true; }
    }
}
$ud = json_encode(['udbydere' => array_keys($alle), 'pr_teknologi' => (object)array_map('array_keys', $pr), 'mobil' => (object)$mobil, 'dato' => date('j.n.Y')], JSON_UNESCAPED_UNICODE);
if ($alle || $mobil) file_put_contents($cf, $ud);   // et tomt svar gemmes ikke, det kan være en fejl hos kilden
echo $ud;
