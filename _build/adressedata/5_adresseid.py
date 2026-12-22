"""Adresse-id pr. husnummer til opslaget af udbydere i Digitaliseringsstyrelsens API.

Bruges, når adressedata ikke er bygget af CSV-filen med 1_postnumre.py. Id'erne hentes fra Emils egen
side internetudbydere.nu, der er bygget af det samme dataudtræk, og parres på vej og husnummer.

    python3 _build/adressedata/5_adresseid.py assets/adr https://internetudbydere.nu/data/adr
    python3 _build/adressedata/5_adresseid.py assets/adr /sti/til/data/adr

Skriver assets/adr/i/<postnr>.json: {vej: "id id …"} i samme rækkefølge som husnumrene i p/.
Id'et er base64url af de 16 byte i UUID'et (22 tegn). Mangler et id, står der "-".
"""
import glob, json, os, shutil, sys, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

adr, kilde = sys.argv[1], sys.argv[2].rstrip("/")


def hent(sti):
    if not kilde.startswith("http"):
        return json.load(open(f"{kilde}/{sti}", encoding="utf-8"))
    for forsoeg in range(4):
        try:
            r = urllib.request.Request(f"{kilde}/{sti}", headers={"User-Agent": "bredbaandoverblik.dk adressedata"})
            return json.load(urllib.request.urlopen(r, timeout=40))
        except Exception:
            if forsoeg == 3:
                raise
            time.sleep(2 + 3 * forsoeg)


def et(fil):
    navn = os.path.basename(fil)
    d = json.load(open(fil, encoding="utf-8"))
    ids, hus = hent("id/" + navn), hent("p/" + navn)["v"]
    ud, alle, fundet = {}, 0, 0
    for vej, h in d["v"]:
        m = dict(zip((x[:x.rfind(":")] for x in hus.get(vej, "").split(" ")), ids.get(vej, "").split(" ")))
        l = [m.get(x[:x.rfind(":")]) or "-" for x in h.split(" ")]
        alle += len(l); fundet += sum(x != "-" for x in l)
        ud[vej] = " ".join(l)
    json.dump(ud, open(f"{adr}/i/{navn}", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return alle, fundet


shutil.rmtree(f"{adr}/i", ignore_errors=True); os.makedirs(f"{adr}/i")
with ThreadPoolExecutor(4) as p:
    r = list(p.map(et, sorted(glob.glob(f"{adr}/p/*.json"))))
alle, fundet = sum(x[0] for x in r), sum(x[1] for x in r)
print(f"{len(r)} postnumre, id til {fundet} af {alle} adresser ({100 * fundet / alle:.2f} %)")
sys.exit(fundet < 0.98 * alle)
