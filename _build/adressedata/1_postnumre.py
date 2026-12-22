"""Bygger adressetjekkets data pr. postnummer fra Digitaliseringsstyrelsens
officielle dataudtræk (tjekditnet.dk, menuen Dataudtræk), hastigheder udbudt til private.

    python3 _build/adressedata/1_postnumre.py <csv> assets/adr

Skriver:
  assets/adr/p/<postnr>.json   hastighedsprofiler og husnumre pr. vej (samme format som telemobil.dk)
  assets/adr/i/<postnr>.json   adgangsadresse-id pr. husnummer, i samme rækkefølge som i p/
                               (bruges kun til opslaget af selskaber gennem Digitaliseringsstyrelsens API)
"""
import csv, json, os, collections, shutil, sys
src, ud = sys.argv[1], sys.argv[2]


def n(v):
    v = (v or "").strip().replace(",", ".")
    try:
        return int(float(v)) if v else 0
    except ValueError:
        return 0


pr = collections.defaultdict(lambda: {"kom": collections.Counter(), "prof": {}, "veje": collections.OrderedDict(),
                                      "ids": collections.OrderedDict()})
with open(src, encoding="utf-8-sig", newline="") as f:
    prøve = f.read(4096); f.seek(0)
    sep = ";" if prøve.count(";") > prøve.count(",") else ","
    for row in csv.DictReader(f, delimiter=sep):
        p = row["postnr"].strip()
        if not p.isdigit():
            continue
        d = pr[p]; d["kom"][row["kommunenavn"]] += 1
        t = (n(row["download_fiber"]), n(row["upload_fiber"]), n(row["download_kabel_tv"]), n(row["upload_kabel_tv"]),
             n(row["download_xdsl"]), n(row["download_mobil"]), n(row["upload_mobil"]), n(row["download_fasttraadloest"]))
        pi = d["prof"].setdefault(t, len(d["prof"]))
        d["veje"].setdefault(row["vejnavn"], []).append(f'{row["husnr"]}:{pi}')
        d["ids"].setdefault(row["vejnavn"], []).append((row.get("adgadr_id") or "").replace("-", ""))
for under in ("p", "i"):
    sti = os.path.join(ud, under)
    if os.path.exists(sti):
        shutil.rmtree(sti)
    os.makedirs(sti)
tot = 0
for p, d in pr.items():
    obj = {"p": p, "k": d["kom"].most_common(1)[0][0], "f": [list(t) for t in sorted(d["prof"], key=d["prof"].get)],
           "v": [[v, " ".join(h)] for v, h in d["veje"].items()]}
    s = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    open(f"{ud}/p/{p}.json", "w", encoding="utf-8").write(s)
    ids = {v: " ".join(i) for v, i in d["ids"].items()}
    s2 = json.dumps(ids, ensure_ascii=False, separators=(",", ":"))
    open(f"{ud}/i/{p}.json", "w", encoding="utf-8").write(s2)
    tot += len(s) + len(s2)
print("postnumre", len(pr), "MB i alt", round(tot / 1e6, 1))
