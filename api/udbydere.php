<?php
/* bredbaandoverblik.dk: udbydere på én adresse, alle teknologier.
 *
 * Spørger Digitaliseringsstyrelsens officielle API (tjekditnet.dk, "API-funktion med
 * selskabsnavne") om én adresse ad gangen, når en besøgende vælger en adresse.
 * Ingen scraping: API'et er lavet til netop dette (opslag på enkelte adresser).
 *
 * uid ligger i config.php, som deploy-workflowet skriver fra GitHub-secret
 * TJEKDITNET_UID. Filen er ikke i git.
 */
declare(strict_types=1);
header('Content-Type: application/json; charset=utf-8');
header('X-Robots-Tag: noindex');

function svar(int $kode, array $data): void { http_response_code($kode); echo json_encode($data, JSON_UNESCAPED_UNICODE); exit; }

$cfg = __DIR__ . '/config.php';
if (!is_file($cfg)) svar(503, ['fejl' => 'ikke sat op']);
require $cfg; // definerer $TJEKDITNET_UID
if (empty($TJEKDITNET_UID)) svar(503, ['fejl' => 'ikke sat op']);

$id = strtolower((string)($_GET['id'] ?? ''));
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

$url = 'https://tjekditnet.dk/pls/wopdprod/tdn_feed_provider?uid=' . rawurlencode($TJEKDITNET_UID)
     . '&adgadrid=' . rawurlencode($id) . '&format=xml';
$xml = false;
if (function_exists('curl_init')) {
    $c = curl_init($url);
    curl_setopt_array($c, [CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => 5, CURLOPT_CONNECTTIMEOUT => 3, CURLOPT_USERAGENT => 'bredbaandoverblik.dk adressetjek']);
    $xml = curl_exec($c);
    if (curl_getinfo($c, CURLINFO_HTTP_CODE) !== 200) $xml = false;
    curl_close($c);
} else {
    $xml = @file_get_contents($url, false, stream_context_create(['http' => ['timeout' => 5, 'header' => "User-Agent: bredbaandoverblik.dk adressetjek\r\n"]]));
}
if ($xml === false || trim($xml) === '') svar(502, ['fejl' => 'ingen svar fra tjekditnet']);

libxml_use_internal_errors(true);
$doc = simplexml_load_string($xml, 'SimpleXMLElement', LIBXML_NONET);
if ($doc === false) svar(502, ['fejl' => 'uforståeligt svar']);

$alle = [];
$pr = [];
// Ethvert element med download_udt_privat_mbits er én teknologi. Samme læsning som på internetudbydere.nu.
foreach ($doc->xpath('//*[download_udt_privat_mbits]') ?: [] as $d) {
    $tek = '';
    foreach (['teknologi', 'teknologi_navn', 'tekn', 'type', 'navn'] as $f) {
        if (isset($d->$f) && trim((string)$d->$f) !== '') { $tek = trim((string)$d->$f); break; }
    }
    if ($tek === '') $tek = $d->getName();
    foreach ($d->xpath('.//udbyder/navn') ?: [] as $u) {
        $navn = trim((string)$u);
        if ($navn !== '') { $alle[$navn] = true; $pr[$tek][$navn] = true; }
    }
}
$ud = json_encode(['udbydere' => array_keys($alle), 'pr_teknologi' => (object)array_map('array_keys', $pr), 'dato' => date('j.n.Y')], JSON_UNESCAPED_UNICODE);
if ($alle) file_put_contents($cf, $ud);   // et tomt svar gemmes ikke, det kan være en fejl hos kilden
echo $ud;
