# bredbaandoverblik.dk

Sammenligner bredbånd til hjemmet på tværs af fiber, kabel-tv-net, 5G/4G og DSL. Samme motor som
fibernetoverblik.dk og 5goverblik.dk: Python bygger statisk HTML, og GitHub Actions henter priser,
bygger, validerer og uploader til Simply to gange i døgnet.

## Rollefordeling
- Denne side: »bredbånd«, »billigt bredbånd«, »bredbånd uden binding«, »kabel bredbånd/coax«, »hvilket bredbånd«.
- Fiber-søgeord hører til fibernetoverblik.dk, og 5G-søgeord til 5goverblik.dk. Link dertil i stedet for at lave dybe sider her.
- telemobil.dk beholder »internet«-søgeordene.

## Byg lokalt
```bash
python3 _build/bredbaand.py       # feedet (kræver ADTRACTION_CHANNEL_ID)
python3 _build/build.py           # alle sider, sitemap, robots, .htaccess, delebilleder
python3 _build/validate.py        # skal sige "Validering OK"
python3 _build/prisrobot.py --test
```

## Teknologi i feedet
Feltet er `connection`: `Fiber` → fiber, `Coax` og `Kabel (COAX)` → coax, `5G` og `5G internet` → 5g,
`4G internet` → 4g, `DSL/ADSL/VDSL` → dsl. Datagrænsen har intet felt og læses fra fritekst.

## Annoncelinks
Et link tæller kun som annoncelink, når det er et sporingslink fra feedet. Midlertidigt hentes feedet med
telemobil.dk's kanal (2102885611, Emils valg 22. december 2026). Når siden får sin egen kanal, lægges den som
secret `ADTRACTION_CHANNEL_ID`, og så bruges den i stedet uden andre ændringer.

## Data
| Fil | Indhold |
|---|---|
| `data/bredbaand.json` | Alle tilbud fra feedet. Skrives af `bredbaand.py`. |
| `data/manuelle_priser.json` | `tilbud` og `rettelser` med kilde, url, aflaest, udloeber (14 dage) og robot_tekst. |
| `data/selskaber.json` | Selskaber. `fakta` er delt pr. teknologi, fordi router og levering er forskellig. |
| `data/prishistorik.json` | Én måling pr. dag. Før 22. december 2026 overført fra telemobil.dk (samme feed). |
| `data/daekning.json` | Optælling pr. teknologi og postnummer, skrevet af `_build/adressedata/3_daekning.py`. |
| `data/sidedatoer.json` | Hash og dato pr. side til sitemap `lastmod`. |

## Adressedata
`adressedata.yml` henter Bredbåndskortlægningen, bygger `assets/adr/` (ikke i git) og uploader den.
Tjekditnet.dk må ikke scrapes. Udbydere pr. adresse slås op ét ad gangen af `api/udbydere.php`:
gennem internetudbydere.nu/api/tjek.php, eller direkte hos styrelsen, hvis secret `TJEKDITNET_UID` findes.
`"tjekditnet_api": false` i `data/site.json` slår det fra.

## Secrets
`FTP_SERVER`, `FTP_USERNAME`, `FTP_PASSWORD`, `ADTRACTION_CHANNEL_ID`, `TJEKDITNET_UID`.

Upload sletter ikke filer på serveren. Skal en fil væk, så tilføj `rm -f public_html/<fil>` i lftp-trinnet.
