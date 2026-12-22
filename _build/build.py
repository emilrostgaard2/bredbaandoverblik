#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Bygger bredbaandoverblik.dk som statiske HTML-sider.

    python3 _build/bredbaand.py   # henter tilbud på alle teknologier fra Adtraction (kræver kanal-id)
    python3 _build/build.py       # bygger alle sider, sitemap, robots, .htaccess
    python3 _build/validate.py    # skal sige "Validering OK" før upload

Samme motor som fibernetoverblik.dk og 5goverblik.dk: data i data/, tekst og skabelon i _build/,
færdig HTML i roden. Alle tilbud står i HTML'en fra start.
"""
import datetime as dt
import hashlib
import html
import json
import os
import re
import struct
import sys

ROD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tekster as T  # noqa: E402


def laes(navn):
    with open(os.path.join(ROD, "data", navn), encoding="utf-8") as f:
        return json.load(f)


SITE = laes("site.json")
DOM = SITE["domaene"]
BASE = f"https://{DOM}"
I_DAG = dt.date.today()
I_DAG_ISO = I_DAG.isoformat()

MDR = ["januar", "februar", "marts", "april", "maj", "juni", "juli", "august",
       "september", "oktober", "november", "december"]


def maaned():
    return f"{MDR[I_DAG.month - 1]} {I_DAG.year}"


def dato(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day}. {MDR[d.month - 1]} {d.year}"


def e(t):
    return html.escape(str(t), quote=True)


def gen(navn):
    return navn + "'" if navn[-1].lower() in "sxz" else navn + "s"


def kr(n):
    return f"{int(round(n)):,}".replace(",", ".")


# ---------------------------------------------------------------- data

SELSKABER = {s["slug"]: s for s in laes("selskaber.json")["selskaber"]}
UDEN_PRIS = laes("selskaber.json").get("uden_offentlig_pris", [])
FEED = laes("bredbaand.json")
MANUEL = laes("manuelle_priser.json")


TEK = {  # rækkefølge, navn i tabel, langt navn, hvor det kommer ind, felt i adresseprofilen
    "fiber": ("Fiber", "Fiber", "Fiberboks", 0),
    "coax": ("Kabel", "Kabel-tv-net (coax)", "Antennestik", 2),
    "5g": ("5G", "5G-internet", "Trådløs router med SIM-kort", 5),
    "4g": ("4G", "4G-internet", "Trådløs router med SIM-kort", 5),
    "dsl": ("DSL", "Telefonstik (DSL)", "Telefonstik", 4),
}


def rens_link(a):
    """Sporingslinks bruges kun, når feedet er hentet med sidens egen kanal."""
    l = a.get("link") or ""
    return bool("/t/t?" in l or "adtraction" in l)


def indlaes_tilbud():
    """Feedets tilbud på alle teknologier + håndaflæste tilbud + rettelser. Udløbne poster tæller ikke."""
    ud = []
    for a in FEED.get("abonnementer", []):
        if a.get("teknologi") not in TEK:
            continue
        a = dict(a)
        sel = SELSKABER.get(a["udbyder"], {})
        a["udbyder_navn"] = sel.get("navn", a["udbyder_navn"])
        if sel.get("note_pris"):
            a["betingelse"] = sel["note_pris"]
        a["kilde_tekst"] = f"Pris fra {gen(a['udbyder_navn'])} datafeed hos Adtraction, hentet {dato(FEED['hentet'])}"
        a["kilde_url"] = None
        ud.append(a)
    for r in MANUEL.get("rettelser", []):
        if I_DAG_ISO > r["udloeber"]:
            continue
        for a in ud:
            if a["udbyder"] == r["udbyder"] and all(a.get(k) == v for k, v in r["match"].items()):
                if all(a.get(k) == v for k, v in r["saet"].items()):
                    continue
                a.update(r["saet"])
                a["kilde_tekst"] = f"Pris aflæst på {r['kilde']} {dato(r['aflaest'])}"
                a["kilde_url"] = r["url"]
    for t in MANUEL.get("tilbud", []):
        if I_DAG_ISO > t["udloeber"]:
            continue
        a = {k: v for k, v in t.items() if k not in ("robot_tekst",)}
        a["kilde_tekst"] = f"Pris aflæst på {t['kilde']} {dato(t['aflaest'])}"
        a["kilde_url"] = t["url"]
        ud.append(a)
    for a in ud:
        a["provision"] = rens_link(a)
        for felt, n in (("aar1", 12), ("mdr6", 6)):
            m = min(a.get("intro_mdr") or 0, n) if a.get("intro_pris") else 0
            a[felt] = (a["intro_pris"] or 0) * m + a["pris"] * (n - m) + (a.get("oprettelse") or 0)
    ud.sort(key=lambda a: (a["aar1"], 0 if a["provision"] else 1, -a["ned"], a["udbyder"]))
    return ud


TILBUD = indlaes_tilbud()


def har_provision(slug):
    return any(a["provision"] for a in TILBUD if a["udbyder"] == slug)


def opdater_historik():
    """Skriver dagens priser fra feedet ind i data/prishistorik.json (én måling pr. dag)."""
    sti = os.path.join(ROD, "data", "prishistorik.json")
    try:
        h = json.load(open(sti, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        h = {"maalinger": []}
    dato_feed = FEED.get("hentet")
    if dato_feed and not any(m["dato"] == dato_feed for m in h["maalinger"]):
        h["maalinger"].append({"dato": dato_feed, "priser": {
            a["id"]: {"pris": a["pris"], "intro": a.get("intro_pris"), "mdr": a.get("intro_mdr") or 0,
                      "tek": a["teknologi"], "udbyder": a["udbyder"]}
            for a in FEED.get("abonnementer", [])}})
        h["maalinger"].sort(key=lambda m: m["dato"])
        json.dump(h, open(sti, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
    return h


HIST = opdater_historik()


def aendringer(tid):
    """[(dato, (pris, intro, mdr))] hver gang tilbuddets pris ændrede sig."""
    ud = []
    for m in HIST["maalinger"]:
        v = m["priser"].get(tid)
        if not v:
            continue
        t = (v["pris"], v.get("intro"), v.get("mdr") or 0)
        if not ud or ud[-1][1] != t:
            ud.append((m["dato"], t))
    return ud


def kort_dato(iso):
    d = dt.date.fromisoformat(iso)
    return f"{d.day}. {MDR[d.month - 1][:3]}."


def historik_tekst(a):
    ae = aendringer(a.get("id", ""))
    if not ae:
        return ""
    if len(ae) == 1:
        return f"Prisen har ikke ændret sig siden {kort_dato(ae[0][0])}"
    d, (p, i, m) = ae[-1]
    pp = ae[-2][1][0]
    if p != pp:
        return f"Normalprisen ændret {kort_dato(d)} fra {kr(pp)} til {kr(p)} kr./md."
    return f"Kampagnen ændret {kort_dato(d)}"


def aar1_hist(v):
    m = min(v.get("mdr") or 0, 12) if v.get("intro") else 0
    return (v.get("intro") or 0) * m + v["pris"] * (12 - m)


def historik_maerke(a):
    """Mærke og lille graf ud fra de daglige målinger. Kun når feedets seneste pris er den, der vises."""
    tid = a.get("id", "")
    serie = [(m["dato"], m["priser"][tid]) for m in HIST["maalinger"] if tid in m["priser"]]
    if len(serie) < 5 or serie[-1][1]["pris"] != a["pris"] or (serie[-1][1].get("intro") or 0) != (a.get("intro_pris") or 0):
        return ""
    ys = [aar1_hist(v) for _, v in serie]
    nu, lo, hi = ys[-1], min(ys), max(ys)
    if lo == hi:
        kl, t = "n", f"Uændret siden {kort_dato(serie[0][0])}"
    elif nu == lo:
        kl, t = "g", f"Laveste pris siden {kort_dato(serie[0][0])}"
    else:
        d = max(serie[i][0] for i in range(len(ys)) if ys[i] == lo)
        kl, t = "r", f"{kr(nu - lo)} kr. dyrere end {kort_dato(d)}"
    W, H = 70, 18
    sp = hi - lo or 1
    pts = " ".join(f"{i * W / (len(ys) - 1):.1f},{H - 3 - (y - lo) * (H - 6) / sp:.1f}" for i, y in enumerate(ys))
    farve = {"g": "#0b63a8", "n": "#6b7d8d", "r": "#b13d17"}[kl]
    return (f'<span class="hm hm-{kl}"><svg viewBox="0 0 {W} {H}" width="{W}" height="{H}" aria-hidden="true">'
            f'<polyline points="{pts}" fill="none" stroke="{farve}" stroke-width="2"/></svg>{t}</span>')


def mindstepris(a):
    b = a.get("binding") or 0
    if not b:
        return None
    m = min(a.get("intro_mdr") or 0, b) if a.get("intro_pris") else 0
    return (a.get("intro_pris") or 0) * m + a["pris"] * (b - m) + (a.get("oprettelse") or 0)


def egenskaber(a):
    s = SELSKABER.get(a["udbyder"], {})
    t = "5g" if a["teknologi"] == "4g" else a["teknologi"]
    f = s.get("fakta", {}).get(t, {}) if a["teknologi"] != "4g" else {}
    ford = " ".join(a.get("fordele") or []).lower()
    router = f.get("router") or next((x for x in a.get("fordele") or [] if re.search("router|modem", x, re.I)), "")
    wifi = f.get("wifi") or ("Wifi 6" if "wifi 6" in ford else "")
    garanti = next((x for x in a.get("fordele") or [] if x.lower().startswith("garanteret")), "")
    d = a.get("data")
    if a["teknologi"] in ("5g", "4g"):
        data = "Fri data" if d == "fri" else f"{kr(d)} GB om måneden" if d else (f.get("data") or "")
    else:
        data = ""
    return {"router": router, "wifi": wifi, "garanti": garanti, "f": f, "s": s, "data": data}


def detaljer(a):
    g = egenskaber(a)
    f, s = g["f"], g["s"]
    io = lambda x: e(x) if x else '<span class="io">Ikke oplyst</span>'
    mp = mindstepris(a)
    mobil = a["teknologi"] in ("5g", "4g")
    ppm = f"{a['pris'] / a['ned']:.2f}".replace(".", ",")
    t24 = tot_mdr(a, 24)
    hastighed = f"{kr(a['ned'])}/{kr(a['op'])} Mbit/s" + ("" if a["teknologi"] == "fiber" else ", op til")
    kol = [
        ("Penge", [("Mindstepris i bindingen, med oprettelse" if mp is not None else "Mindstepris",
                    f"{kr(mp)} kr." if mp is not None else "Ingen binding, så du betaler måned for måned"),
                   ("Når kampagnen er slut", f"{kr(a['pris'])} kr./md."), ("To år i alt", f"{kr(t24)} kr."),
                   ("Pris pr. Mbit/s til normalpris", f"{ppm} kr.")]),
        ("Forbindelse", [("Kommer ind via", TEK[a["teknologi"]][2]), ("Hastighed ned/op", hastighed)] +
         ([("Data", io(g["data"]))] if mobil else [("Garanteret hastighed", io(g["garanti"]))])),
        ("Udstyr", [("Router", io(g["router"])), ("Wifi", io(g["wifi"])), ("Ekstra wifi", io(f.get("ekstra_wifi")))]),
        ("Aftale", [("Binding", f"{a['binding']} mdr." if a.get("binding") else "Ingen"), ("Opsigelse", io(f.get("opsigelse"))),
                    ("Levering", io(f.get("levering"))),
                    ("Kundeservice", io(f.get("kundeservice") or (("Telefon " + f["telefon"]) if f.get("telefon") else "")))]),
    ]
    m_ = min(a.get("intro_mdr") or 0, 24) if a.get("intro_pris") else 0
    fb = (f'<div class="det-fb"><p class="det-h">24 måneder delt op</p>{fordeling_bar(a)}'
          f'<p class="det-fb-l"><span><i class="fb-opr"></i>Oprettelse {kr(a.get("oprettelse") or 0)} kr.</span>'
          + (f'<span><i class="fb-kamp"></i>{m_} mdr. à {kr(a["intro_pris"])} kr. = {kr(a["intro_pris"] * m_)} kr.</span>' if m_ else "")
          + f'<span><i class="fb-norm"></i>{24 - m_} mdr. à {kr(a["pris"])} kr. = {kr(a["pris"] * (24 - m_))} kr.</span>'
          f'<span><b>I alt {kr(t24)} kr.</b></span></p></div>')
    RAA = ("Router", "Wifi", "Ekstra wifi", "Opsigelse", "Garanteret hastighed", "Data", "Levering", "Kundeservice")
    h = fb + "".join(f'<div><p class="det-h">{o}</p><dl>' + "".join(f"<dt>{k}</dt><dd>{v if k in RAA else e(v)}</dd>" for k, v in l) + "</dl></div>" for o, l in kol)
    geb = s.get("gebyrer_coax") if a["teknologi"] == "coax" else (s.get("gebyrer") if a["teknologi"] == "fiber" else None)
    if geb:
        h += ('<div class="det-geb"><p class="det-h">Gebyrer hos ' + e(s.get("navn", "")) + "</p><ul>" +
              "".join(f"<li>{e(n)}: <b>{e(v)}</b></li>" for n, v in geb["linjer"][:5]) +
              f'</ul><small>{kilde(geb["kilde"], "Prisliste")}, aflæst {dato(geb["aflaest"])}. En kampagne kan fravige gebyrerne.</small></div>')
    kl = [e(a["kilde_tekst"])]
    if f.get("url"):
        kl.append(f'{kilde(f["url"], f["url"].split("/")[2].replace("www.", ""))} aflæst {dato(f["aflaest"])}')
    h += f'<p class="det-k">Kilder: {" og ".join(kl)}. »Ikke oplyst« betyder, at jeg ikke har fundet oplysningen hos selskabet.</p>'
    return h


def kampagne_slut(a):
    if not a.get("intro_pris"):
        return ""
    m = I_DAG.month - 1 + a["intro_mdr"]
    return f"Bestiller du i dag, gælder introprisen til omkring {MDR[m % 12]} {I_DAG.year + m // 12}"


def kampagne_slut_kort(a):
    if not a.get("intro_pris"):
        return "Ingen kampagne"
    m = I_DAG.month - 1 + a["intro_mdr"]
    return f"Ca. {MDR[m % 12]} {I_DAG.year + m // 12}"


SELSKABER_MED_TILBUD = sorted({a["udbyder"] for a in TILBUD})


def logo_str(fil):
    """Bredde ved 22 px højde, læst fra filen selv, så <img> får faste mål."""
    sti = os.path.join(ROD, "assets", "logo", fil)
    if fil.endswith(".svg"):
        s = open(sti, encoding="utf-8").read(600)
        m = re.search(r'viewBox="[\d.\-]+ [\d.\-]+ ([\d.]+) ([\d.]+)"', s)
        w, h = float(m.group(1)), float(m.group(2))
    else:
        b = open(sti, "rb").read(64)
        if b[12:16] == b"VP8X":
            w = int.from_bytes(b[24:27], "little") + 1
            h = int.from_bytes(b[27:30], "little") + 1
        elif b[12:16] == b"VP8 ":
            w, h = struct.unpack("<HH", b[26:30])
            w, h = w & 0x3FFF, h & 0x3FFF
        else:
            w, h = 100, 22
    return round(22 * w / h)


def logo(slug, hoejde=22):
    s = SELSKABER.get(slug)
    if not s:
        return ""
    if not s.get("logo"):
        return f'<b class="logo-t">{e(s["navn"])}</b>'
    hoejde = round(hoejde * s.get("logo_skala", 1))
    b = round(logo_str(s["logo"]) * hoejde / 22)
    return (f'<img class="logo" src="/assets/logo/{s["logo"]}" alt="{e(s["navn"])}" '
            f'width="{b}" height="{hoejde}" loading="lazy" decoding="async">')


# ---------------------------------------------------------------- byggesten

def filversion(rel):
    with open(os.path.join(ROD, rel), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]


NAV = [
    ("/", "Sammenlign"),
    ("/billigt-bredbaand/", "Billigt bredbånd"),
    ("/bredbaand-uden-binding/", "Uden binding"),
    ("/kabel-bredbaand/", "Kabel"),
    ("/bredbaand-udbydere/", "Udbydere"),
    ("/hvilket-bredbaand/", "Hvilket bredbånd?"),
]

FOD = [
    ("Sammenlign", [("/", "Bredbånd på din adresse"), ("/billigt-bredbaand/", "Billigt bredbånd"),
                    ("/bredbaand-uden-binding/", "Bredbånd uden binding"), ("/kabel-bredbaand/", "Kabel bredbånd (coax)"),
                    ("/hvilket-bredbaand/", "Hvilket bredbånd skal jeg vælge?")]),
    ("Udbydere", [("/bredbaand-udbydere/", "Alle udbydere"), ("/hiper-bredbaand/", "Hiper bredbånd"), ("/yousee-bredbaand/", "YouSee bredbånd"),
                  ("/norlys-bredbaand/", "Norlys bredbånd"), ("/ewii-bredbaand/", "EWII bredbånd"), ("/fastspeed-bredbaand/", "Fastspeed bredbånd")]),
    ("Om", [("/om-siden/", "Om siden"), ("/om-siden/#metode", "Metode"), ("/om-siden/#annoncer", "Annoncer"),
            ("/privatliv/", "Privatliv og cookies")]),
]

SIDER = []        # (sti, titel) til sitemap
SIDE_HASH = {}    # sti -> hash af indhold, til lastmod
FAQ_SET = {}


MÆRKE_SVG = ('<svg class="mærke-ikon" viewBox="0 0 64 64" aria-hidden="true"><rect width="64" height="64" rx="16" fill="#0b63a8"/>'
             '<g fill="#fff"><rect x="12" y="14" width="26" height="8" rx="4"/><rect x="12" y="28" width="40" height="8" rx="4"/>'
             '<rect x="12" y="42" width="18" height="8" rx="4"/></g></svg>')
MÆRKE_T = '<span class="mærke-t">bredbånd<span>overblik</span></span>'


def header(sti):
    links = "".join(
        f'<a href="{h}"{" aria-current=\"page\"" if h == sti else ""}>{e(t)}</a>' for h, t in NAV)
    return f"""<header class="top">
 <div class="w top-in">
  <a class="mærke" href="/" aria-label="Bredbåndoverblik, forsiden">{MÆRKE_SVG}{MÆRKE_T}</a>
  <button type="button" class="menu-knap" aria-expanded="false" aria-controls="hovedmenu"><span class="menu-ik" aria-hidden="true"></span>Menu</button>
  <nav class="nav" id="hovedmenu" aria-label="Hovedmenu">{links}</nav>
 </div>
</header>"""


def footer():
    kol = "".join(
        f'<div><p class="fod-h">{e(o)}</p><ul>' +
        "".join(f'<li><a href="{h}"{" rel=\"noopener\"" if h.startswith("http") else ""}>{e(t)}</a></li>' for h, t in l) + "</ul></div>"
        for o, l in FOD)
    return f"""<footer class="fod" data-fast>
 <div class="w fod-in"><div class="fod-om"><p class="mærke mærke-lys">{MÆRKE_SVG}{MÆRKE_T}</p><p>Alle slags bredbånd til hjemmet på én side. Ejes af {e(SITE['firma'])}, {cvr_link()}.</p></div>{kol}</div>
</footer>"""


def figur(navn, alt):
    """Illustration i fuld bredde. Ligger under folden, så den lazy-loades og ikke påvirker LCP."""
    return (f'<figure class="illu"><img src="/assets/billeder/{navn}-1344.webp" '
            f'srcset="/assets/billeder/{navn}-720.webp 720w, /assets/billeder/{navn}-1344.webp 1344w" '
            f'sizes="(max-width: 1180px) 100vw, 1140px" width="1344" height="756" alt="{e(alt)}" loading="lazy" decoding="async"></figure>')


def kort_svar(tekst):
    return f'<div class="kort-svar"><p><strong>Kort svar:</strong> {tekst}</p></div>'


FAQ_TITEL = {"/": "Spørgsmål om bredbånd", "/billigt-bredbaand/": "Spørgsmål om billigt bredbånd",
             "/bredbaand-uden-binding/": "Spørgsmål om bredbånd uden binding", "/kabel-bredbaand/": "Spørgsmål om bredbånd via kabel",
             "/bredbaand-udbydere/": "Spørgsmål om udbydere af bredbånd", "/hvilket-bredbaand/": "Spørgsmål om valg af bredbånd"}


def faqblok(spm, sti, titel=None):
    FAQ_SET[sti] = [q for q, _ in spm]
    pkt = "".join(f'<details class="faq-p"><summary>{e(q)}</summary><div>{a}</div></details>' for q, a in spm)
    return f'<section class="faq" id="faq"><h2>{titel or FAQ_TITEL.get(sti, "Spørgsmål og svar")}</h2>{pkt}</section>'


def faq_jsonld(spm):
    return {
        "@context": "https://schema.org", "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}}
                       for q, a in spm]}


def kilde(url, navn):
    return f'<a href="{e(url)}" rel="noopener" target="_blank">{e(navn)}</a>'


def annonce(orden="pris det første år"):
    if any(a["provision"] for a in TILBUD):
        t = ("Knapper med ordet »Annoncelink« under giver mig provision, hvis du bestiller. "
             f"Listen er sorteret efter {orden}. Er to tilbud lige dyre, står annoncøren øverst. ")
    else:
        t = (f"Lige nu er alle knapper almindelige links, som jeg ikke tjener på. Listen er sorteret efter {orden}. "
             "Får jeg senere provision fra et selskab, står det under knappen. ")
    return f'<p class="annonce" data-fast>Annonceoplysning: {t}<a href="/om-siden/#annoncer">Læs om siden og penge</a></p>'


def binding_tekst(m):
    return "Ingen" if not m else f"{m} mdr."


MAKS_AAR = max([a["aar1"] for a in TILBUD] or [1])


def _billigst(f):
    l = [a for a in TILBUD if f(a)]
    return min(l, key=lambda a: (a["aar1"], 0 if a.get("provision", True) else 1)) if l else None


BILLIGST = _billigst(lambda a: True)
BILLIGST_UB = _billigst(lambda a: not a.get("binding"))


def tot_mdr(a, n):
    """Samlet pris over n måneder: oprettelse + intropris i introperioden + normalpris resten."""
    m = min(a.get("intro_mdr") or 0, n) if a.get("intro_pris") else 0
    return (a.get("oprettelse") or 0) + (a.get("intro_pris") or 0) * m + a["pris"] * (n - m)


B24 = min((tot_mdr(a, 24) for a in TILBUD), default=0)


def pris_maerker(a):
    """Mærker regnet ud af tallene: stigning efter kampagnen, fast pris og billigst over 24 mdr."""
    ud = []
    if a.get("intro_pris"):
        st = round((a["pris"] - a["intro_pris"]) / a["intro_pris"] * 100)
        ud.append(f'<span class="r-tag {"r-tag-op" if st >= 100 else "r-tag-mid"}" title="Fra {kr(a["intro_pris"])} til {kr(a["pris"])} kr./md.">'
                  f'+{st} % efter {a["intro_mdr"]} mdr.</span>')
    else:
        ud.append('<span class="r-tag r-tag-fast">Samme pris hele vejen</span>')
    if tot_mdr(a, 24) == B24:
        ud.append('<span class="r-tag r-tag-24">Billigst over 24 mdr.</span>')
    return '<span class="r-tags">' + "".join(ud) + "</span>"


def fordeling_bar(a, n=24, maks=None):
    """Søjle: oprettelse, kampagnemåneder og normalpris over n måneder."""
    m = min(a.get("intro_mdr") or 0, n) if a.get("intro_pris") else 0
    dele = [("opr", "Oprettelse", a.get("oprettelse") or 0), ("kamp", f"{m} kampagnemåneder", (a.get("intro_pris") or 0) * m),
            ("norm", f"{n - m} måneder til normalpris", a["pris"] * (n - m))]
    t = sum(v for _, _, v in dele); maks = maks or t
    seg = "".join(f'<i class="fb-{k}" style="width:{100 * v / maks:.2f}%" title="{e(nn)}: {kr(v)} kr."></i>' for k, nn, v in dele if v)
    return f'<span class="fb" role="img" aria-label="{e(", ".join(f"{nn} {kr(v)} kr." for _, nn, v in dele if v))}">{seg}</span>'



def knap_html(a, kort=False):
    navn = a.get("udbyder_navn") or SELSKABER[a["udbyder"]]["navn"]
    if a["provision"]:
        return (f'<a class="knap" href="{e(a["link"])}" rel="sponsored nofollow noopener" target="_blank" '
                f'data-ud="{e(a["udbyder"])}">Se tilbud</a>' + ("" if kort else "<small>Annoncelink</small>"))
    u = f"Almindeligt link til {e(navn)}" if har_provision(a["udbyder"]) else f"Jeg får ikke provision fra {e(navn)}"
    return (f'<a class="knap knap-alm" href="{e(a["link"])}" rel="noopener" target="_blank">Gå til {e(navn)}</a>'
            + ("" if kort else f"<small>{u}</small>"))


def tilbudsraekke(a, skjult=False):
    s = SELSKABER.get(a["udbyder"], {})
    navn = a["udbyder_navn"]
    lg = logo(a["udbyder"])
    side = (f'<a href="/{a["udbyder"]}-bredbaand/" aria-label="{e(navn)}, om selskabet">{lg}</a>' if s.get("side")
            else f'<span aria-label="{e(navn)}">{lg}</span>')
    maerke = ""
    if a["aar1"] == BILLIGST["aar1"]:
        maerke = '<span class="maerke">Billigst første år</span>'
    elif a is BILLIGST_UB:
        maerke = '<span class="maerke">Billigst uden binding</span>'
    maerke += pris_maerker(a)
    kil = (kilde(a["kilde_url"], a["kilde_tekst"]) if a.get("kilde_url") else e(a["kilde_tekst"]))
    note = f'. <span class="r-note">{e(a["betingelse"])}</span>' if a.get("betingelse") else ""
    bredde = max(8, round(100 * a["aar1"] / MAKS_AAR))
    skj = " hidden" if skjult else ""
    ks = kampagne_slut(a)
    ekstra = (historik_maerke(a) + (f'<span class="r-ekstra">{e(ks)}.</span> ' if ks else ""))
    g = egenskaber(a)
    mp = mindstepris(a)
    t = a["teknologi"]
    bnd = "Ingen" if not a.get("binding") else f'{a["binding"]} mdr.'
    if a.get("intro_pris"):
        md = f'<b class="tal">{kr(a["intro_pris"])} kr.</b><span class="r-u">i {a["intro_mdr"]} mdr., så {kr(a["pris"])}&nbsp;kr.</span>'
    else:
        md = f'<b class="tal">{kr(a["pris"])} kr.</b><span class="r-u">fast pris</span>'
    fri = 1 if t not in ("5g", "4g") or a.get("data") == "fri" or g["data"] in ("Fri data", "Ubegrænset data") else 0
    hu = "Mbit/s" if t == "fiber" else "Mbit/s, op til"
    return f"""<tr data-tilbud data-t="{t}" data-udbyder="{e(navn)}" data-ned="{a['ned']}" data-binding="{a.get('binding') or 0}" data-aar="{a['aar1']}" data-pris="{a['pris']}" data-intro="{a.get('intro_pris') or 0}" data-mdr="{a.get('intro_mdr') or 0}" data-opr="{a.get('oprettelse') or 0}" data-prov="{1 if a['provision'] else 0}" data-navn="{e(a['navn'])}" data-op="{a['op']}" data-slut="{e(kampagne_slut_kort(a))}" data-router="{1 if g['router'] else 0}" data-fri="{fri}" data-data="{e(g['data'] or ('Ingen grænse nævnt' if t in ('5g', '4g') else 'Fast forbindelse'))}" data-min="{mp if mp is not None else a['pris']}"{' class="foerst"' if a is BILLIGST else ''}{skj}>
 <td class="r-n"><label class="sml-v"><input type="checkbox" aria-label="Sammenlign {e(navn)} {e(a['navn'])}"><span class="nr tal">{{nr}}</span><span class="sml-txt">Sammenlign</span></label></td>
 <th scope="row" class="r-navn-c"><span class="r-navn"><span class="r-logo">{side}</span><small>{e(a['navn'])}</small>{maerke}</span></th>
 <td class="r-c r-tek" data-l="Teknologi"><span class="tek tek-{t}">{TEK[t][0]}</span></td>
 <td class="r-c" data-l="Hastighed"><b class="tal">{kr(a['ned'])}/{kr(a['op'])}</b><span class="r-u">{hu}</span></td>
 <td class="r-c" data-l="Pris pr. md.">{md}</td>
 <td class="r-c" data-l="Oprettelse"><b class="tal">{kr(a.get('oprettelse') or 0)} kr.</b></td>
 <td class="r-c" data-l="Binding"><b>{bnd}</b></td>
 <td class="r-c r-aar"><span class="aar tal">{kr(a['aar1'])} kr.</span><span class="mb" aria-hidden="true"><i style="width:{bredde}%"></i></span></td>
 <td class="r-knap">{knap_html(a)}<button type="button" class="det-knap" aria-expanded="false">Detaljer</button></td>
</tr>
<tr class="r-kilde" data-kilde-for{skj}><td colspan="9">{ekstra}{kil}{note}</td></tr>
<tr class="r-det" hidden><td colspan="9"><div class="det">{detaljer(a)}</div></td></tr>"""


TABELLER_PAA_SIDE = {}


def tilbudstabel(liste, overskrift, sti, synlige=8, undertekst="", filtre=True, periodevaelger=True, adresse=False):
    """Højst to sammenligningsbokse pr. side. Alle rækker står i HTML'en;
    knapper og filtre fjerner/sætter kun hidden."""
    TABELLER_PAA_SIDE[sti] = TABELLER_PAA_SIDE.get(sti, 0) + 1
    if TABELLER_PAA_SIDE[sti] > 2:
        raise SystemExit(f"{sti}: mere end to sammenligningsbokse")
    tid = f"t{TABELLER_PAA_SIDE[sti]}"
    rk = "".join(tilbudsraekke(a, i >= synlige).replace("{nr}", str(i + 1), 1) for i, a in enumerate(liste))
    mere = (f'<div class="mere"><button type="button" class="vis-alle" data-vis="{tid}">Vis alle {len(liste)} tilbud</button></div>'
            if len(liste) > synlige else "")
    under = f'<p class="tab-under">{undertekst}</p>' if undertekst else ""
    teks = [t for t in TEK if any(a["teknologi"] == t for a in liste)]
    faner = chips = ""
    if filtre and len(teks) > 1:
        faner = ('<div class="faner" role="group" aria-label="Vælg teknologi"><button type="button" class="on" aria-pressed="true" data-ft="">Alle <small>' + str(len(liste)) + "</small></button>" +
                 "".join(f'<button type="button" aria-pressed="false" data-ft="{t}">{TEK[t][0]} <small>{sum(a["teknologi"] == t for a in liste)}</small></button>' for t in teks) + "</div>")
    vk = []
    for v, t, test in (("n1000", "Mindst 1.000 Mbit/s", lambda a: a["ned"] >= 1000), ("ub", "Uden binding", lambda a: not a.get("binding")),
                       ("opr0", "0 kr. i oprettelse", lambda a: not a.get("oprettelse")), ("router", "Router nævnt", lambda a: egenskaber(a)["router"]),
                       ("fast", "Kun kabel i væggen", lambda a: a["teknologi"] not in ("5g", "4g"))):
        n = sum(1 for a in liste if test(a))
        if filtre and len(liste) > 3 and 0 < n < len(liste):
            vk.append(f'<label><input type="checkbox" data-v="{v}"> {t}</label>')
    vis_kun = (f'<div class="vis-kun" role="group" aria-label="Vis kun"><span>Vis kun</span>{"".join(vk)}</div>' if vk else "")
    sorter = ('<label class="sorter-l">Sortér <select class="sorter"><option value="aar">Samlet pris i perioden</option>'
              '<option value="pris">Månedspris efter kampagnen</option><option value="min">Mindstepris i bindingen</option>'
              '<option value="t24">Samlet pris over 24 mdr.</option><option value="ned">Hurtigst først</option>'
              '<option value="ppm">Pris pr. Mbit/s</option><option value="bind">Kortest binding</option></select></label>') if filtre else ""
    periode = ('<div class="periode" role="group" aria-label="Regn prisen over"><span>Regn over</span>'
               '<button type="button" data-p="6">6 mdr.</button><button type="button" data-p="12" class="on">12 mdr.</button>'
               '<button type="button" data-p="24">24 mdr.</button></div>') if periodevaelger else ""
    return f"""<section class="sammenligning boks-hvid" data-sammenligning id="{tid}">
 <div class="lh"><div><h2>{overskrift}</h2>{under}</div>{faner}</div>
 {tabel_adr(tid + "-adr") if adresse else ""}
 <div class="vaerktoej">{periode}{sorter}</div>
 {vis_kun}
 {annonce()}
 <div class="adr-bjaelke" hidden></div>
 <table class="tilbud">
  <caption class="sr">{re.sub("<[^>]+>", "", overskrift)}: teknologi, hastighed, pris, oprettelse og binding, {maaned()}</caption>
  <thead><tr><th scope="col"><span class="sr">Placering</span>#</th><th scope="col">Udbyder</th><th scope="col">Teknologi</th><th scope="col">Hastighed</th><th scope="col">Pris pr. md.</th><th scope="col">Oprettelse</th><th scope="col">Binding</th><th scope="col" class="aar-h">Første år</th><th scope="col"><span class="sr">Bestil</span></th></tr></thead>
  <tbody>{rk}</tbody>
 </table>
 {mere}
</section>"""




ORG = {"@type": "Organization", "@id": BASE + "/#org", "name": SITE["firma"], "url": BASE + "/",
       "identifier": {"@type": "PropertyValue", "propertyID": "CVR", "value": SITE["cvr"]},
       "founder": {"@type": "Person", "name": SITE["ejer"]},
       "logo": {"@type": "ImageObject", "url": BASE + "/assets/ikon-180.png", "width": 180, "height": 180},
       "sameAs": [f"https://datacvr.virk.dk/enhed/virksomhed/{SITE['cvr']}"]}
WEBSITE = {"@context": "https://schema.org", "@type": "WebSite", "@id": BASE + "/#website", "name": "Bredbåndoverblik",
           "alternateName": ["bredbaandoverblik", "bredbaandoverblik.dk"], "url": BASE + "/", "inLanguage": "da-DK", "publisher": ORG}
LINKEDIN = "https://www.linkedin.com/in/emil-rostgaard-702809195/"
PERSON = {"@type": "Person", "@id": BASE + "/om-siden/#emil", "name": SITE["ejer"], "url": BASE + "/om-siden/#emil",
          "image": BASE + "/assets/billeder/emil-rostgaard-320.jpg", "sameAs": [LINKEDIN],
          "worksFor": {"@type": "Organization", "name": SITE["firma"]}}


VD_IKON = {
    "hast": '<path d="M12 14l4-4"/><path d="M3.3 19a10 10 0 1 1 17.4 0"/>',
    "net": '<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v5M12 12l-6 5M12 12l6 5"/>',
    "kal": '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    "laas": '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    "kvit": '<path d="M6 2h12v20l-3-2-3 2-3-2-3 2z"/><path d="M9 7h6M9 11h6M9 15h4"/>',
    "hus": '<path d="M3 11 12 3l9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-5h4v5"/>',
    "kort": '<path d="M9 3 3 6v15l6-3 6 3 6-3V3l-6 3z"/><path d="M9 3v15M15 6v15"/>',
    "skovl": '<path d="M14 4l6 6"/><path d="M17 7 8 16"/><path d="M5 13l6 6-3 3-6-6z"/>',
    "pil": '<path d="M4 7h13l-3-3M20 17H7l3 3"/>',
    "boks": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M8 7V5a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
}


def vd(id_, ik, titel, teaser, tal, indhold, kilder):
    """Videns-dropdown: svar i første linje, data og kilder. Ikke FAQ."""
    return (f'<details class="vd" id="{id_}"><summary class="vd-s"><span class="vd-ik" aria-hidden="true"><svg viewBox="0 0 24 24" width="22" height="22" fill="none" '
            f'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{VD_IKON[ik]}</svg></span>'
            f'<span class="vd-t"><b>{titel}</b><span>{teaser}</span></span><span class="vd-tal tal">{tal}</span><span class="vd-pil" aria-hidden="true"></span></summary>'
            f'<div class="vd-in">{indhold}<p class="vd-k">Kilder: {kilder}</p></div></details>')


def minificer_css():
    """Fjerner kommentarer og unødvendige mellemrum. Kilden er stadig site.css."""
    s = open(os.path.join(ROD, "assets", "css", "site.css"), encoding="utf-8").read()
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\s*([{};,>])\s*", r"\1", s)
    s = s.replace(";}", "}")
    open(os.path.join(ROD, "assets", "css", "site.min.css"), "w", encoding="utf-8").write(s.strip())


def delebillede(navn, toplinje, titel, stor, bundlinje):
    """Billede til deling (1200 x 630), bygget med dagens tal. Uden Pillow bygges det ikke."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    F = lambda w, s: ImageFont.truetype(os.path.join(ROD, "_build", "fonte", f"InterTight-{w}.ttf"), s)
    im = Image.new("RGB", (1200, 630), "#f3f7fa")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 24, 630), fill="#0b63a8")
    d.rounded_rectangle((80, 60, 136, 116), 14, fill="#0b63a8")
    for y, b in ((73, 23), (85, 35), (97, 16)):
        d.rounded_rectangle((91, y, 91 + b, y + 7), 3, fill="#ffffff")
    d.text((152, 66), "bredbånd", font=F(700, 36), fill="#0f2233")
    d.text((152 + d.textlength("bredbånd", font=F(700, 36)), 66), "overblik", font=F(700, 36), fill="#0b63a8")
    d.text((80, 178), titel, font=F(700, 68), fill="#0f2233")
    d.text((76, 268), stor, font=F(700, 128), fill="#0b63a8")
    # søjler, der står for teknologierne
    for i, b in enumerate((420, 560, 300, 130)):
        d.rounded_rectangle((80, 446 + i * 20, 80 + b, 458 + i * 20), 6, fill=("#0b63a8", "#3f8bc6", "#93c0e2", "#c8dfef")[i])
    d.text((80, 552), bundlinje, font=F(500, 27), fill="#566879")
    d.text((1140, 74), toplinje, font=F(500, 25), fill="#566879", anchor="ra")
    os.makedirs(os.path.join(ROD, "assets", "og"), exist_ok=True)
    im.save(os.path.join(ROD, "assets", "og", navn))
    return f"/assets/og/{navn}"


def byline():
    return (f'<p class="byline">Skrevet af <a href="/om-siden/#emil">{e(SITE["ejer"])}</a> · Sidst ændret '
            f'<time datetime="{I_DAG_ISO}">{dato(I_DAG_ISO)}</time> · <a href="/om-siden/#metode">Metode og kilder</a></p>')


def kildeliste(html_):
    """Alle primærkilder, siden linker til, samlet nederst. Partnerlinks og søstersider tæller ikke."""
    set_ = []
    for m in re.finditer(r'<a (class="knap[^"]*" )?href="(https?://[^"]+)" rel="noopener"[^>]*>', html_):
        u = html.unescape(m.group(2))
        if not m.group(1) and u not in set_ and not any(x in u for x in SITE["soestersider"].values()):
            set_.append(u)
    if not set_:
        return ""
    li = "".join(f'<li><a href="{e(u)}" rel="noopener" target="_blank">{e(u.split("//")[1].split("?")[0].rstrip("/"))}</a></li>'
                 for u in set_)
    return (f'<aside class="kilder" data-fast aria-labelledby="kilder-h"><h2 id="kilder-h">Kilder</h2>'
            f'<p>Her er de sider, jeg selv har læst tallene på. Resten kommer fra selskabernes datafeed.</p><ul>{li}</ul></aside>')


CVR_URL = f"https://datacvr.virk.dk/enhed/virksomhed/{SITE['cvr']}"


def cvr_link():
    return f'<a href="{CVR_URL}" rel="noopener" target="_blank">CVR {SITE["cvr"]}</a>'


def soester(noegle):
    """Link til en af ejerens egne søstersider. Bruges kun i forfatterboksen på forsiden."""
    u = SITE["soestersider"][noegle]
    return f'<a href="{e(u)}" rel="noopener">{e(u.split("//")[1].strip("/"))}</a>'


def forfatterboks(sti):
    soestre = f' Jeg står også bag {soester("fiber")} og {soester("5g")}.' if sti == "/" else ""
    return (f'<aside class="forfatter" data-fast aria-label="Om forfatteren"><img class="forf-foto" src="/assets/billeder/emil-rostgaard-96.webp" '
            f'width="54" height="54" alt="{e(SITE["ejer"])}" loading="lazy" decoding="async">'
            f'<div><p class="forf-navn"><a href="/om-siden/#emil">{e(SITE["ejer"])}</a> · <a href="{LINKEDIN}" rel="me noopener">LinkedIn</a></p>'
            f'<p>Ejer af {e(SITE["firma"])}, {cvr_link()}, og af Bredbåndoverblik.{soestre} Fandt du en pris, der ikke passer? '
            f'Send et link til {e(SITE["kontakt"])}, så retter jeg den.</p><p><a href="/om-siden/#regler">Regler for indholdet</a> · '
            f'<a href="/om-siden/#annoncer">Hvad jeg tjener på</a></p></div></aside>')


def brodkrumme(sti, navn):
    if sti == "/":
        return "", None
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "Forside", "item": BASE + "/"},
        {"@type": "ListItem", "position": 2, "name": navn, "item": BASE + sti}]}
    return f'<nav class="krumme" aria-label="Brødkrumme"><a href="/">Forside</a> <span aria-hidden="true">/</span> {e(navn)}</nav>', ld


OG = {}


def shell(*, sti, titel, beskrivelse, h1, krumme, indhold, faq=None, noindex=False, js_adr=False, ekstra_ld=None, hero=None, og=None):
    css = f"/assets/css/site.min.css?v={filversion('assets/css/site.min.css')}"
    js = f"/assets/js/site.js?v={filversion('assets/js/site.js')}"
    ld = [{"@context": "https://schema.org", "@type": "WebPage", "name": titel, "url": BASE + sti,
           "inLanguage": "da-DK", "dateModified": I_DAG_ISO, "description": beskrivelse,
           "author": PERSON, "publisher": ORG}]
    kr_html, kr_ld = brodkrumme(sti, krumme)
    redaktionel = sti not in ("/404.html", "/privatliv/")
    if redaktionel:
        by = byline()
        if hero:
            hero = hero.replace('<!--byline-->', by)
        else:
            i = indhold.find('class="kort-svar"')
            j = indhold.find("</div>", i) + 6 if i >= 0 else 0
            indhold = indhold[:j] + by + indhold[j:]
        brugt = set(re.findall(r'\bid="([^"]+)"', indhold))
        afs = []
        def _h2(m):
            attr, txt = m.group(1), m.group(2)
            ren = re.sub("<[^>]+>", "", txt).strip()
            mid = re.search(r'\bid="([^"]+)"', attr)
            if mid:
                hid = mid.group(1)
            else:
                hid = re.sub(r"[^a-z0-9]+", "-", ren.lower().replace("æ", "ae").replace("ø", "oe").replace("å", "aa")).strip("-")[:48] or "afsnit"
                hid = re.sub(r"^[0-9-]+", "", hid) or "afsnit"
                while hid in brugt:
                    hid += "-2"
                brugt.add(hid)
                attr = attr + f' id="{hid}"'
            afs.append((hid, ren))
            return f"<h2{attr}>{txt}</h2>"
        indhold = re.sub(r"<h2([^>]*)>(.*?)</h2>", _h2, indhold, flags=re.S)
        indhold = indhold + kildeliste(indhold) + forfatterboks(sti)
        if len(afs) >= 6:
            toc = ('<nav class="toc" aria-label="Indhold på siden"><details><summary class="toc-s"><span class="toc-t">På siden</span>'
                   f'<span class="toc-n">{len(afs)} afsnit</span></summary><ol>' +
                   "".join(f'<li><a href="#{i_}">{e(t_)}</a></li>' for i_, t_ in afs) + "</ol></details></nav>")
            if hero:
                indhold = toc + indhold
            else:
                k_ = indhold.find('<p class="byline">')
                k_ = indhold.find("</p>", k_) + 4 if k_ >= 0 else 0
                indhold = indhold[:k_] + toc + indhold[k_:]
    m_img = re.search(r'<figure class="illu"><img src="([^"]+)"[^>]*alt="([^"]+)"', indhold)
    if m_img:
        ld[0]["primaryImageOfPage"] = {"@type": "ImageObject", "url": BASE + m_img.group(1), "width": 1344, "height": 756,
                                       "caption": html.unescape(m_img.group(2))}
    if sti == "/":
        ld.append(WEBSITE)
    else:
        ld[0]["isPartOf"] = {"@id": BASE + "/#website"}
    if kr_ld:
        ld.append(kr_ld)
    if faq:
        ld.append(faq_jsonld(faq))
    if ekstra_ld:
        ld.extend(ekstra_ld)
    ldtxt = "".join(f'<script type="application/ld+json">{json.dumps(x, ensure_ascii=False)}</script>' for x in ld)
    adr_js = (f'<script src="/assets/js/adressetjek.js?v={filversion("assets/js/adressetjek.js")}" defer></script>'
              if js_adr else "")
    robots = '<meta name="robots" content="noindex,follow">' if noindex else ""
    side = f"""<!DOCTYPE html>
<html lang="da" class="ingen-js">
<head>
<meta charset="utf-8">
<script>document.documentElement.classList.remove("ingen-js")</script>
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0f2233">
<title>{e(titel)}</title>
<meta name="description" content="{e(beskrivelse)}">
{"" if noindex else f'<link rel="canonical" href="{BASE}{sti}">'}
{robots}
<meta property="og:type" content="website">
<meta property="og:title" content="{e(titel)}">
<meta property="og:description" content="{e(beskrivelse)}">
<meta property="og:url" content="{BASE}{sti}">
<meta property="og:locale" content="da_DK">
{(f'<meta property="og:image" content="{BASE}{og or OG.get("std")}?v={I_DAG_ISO}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta name="twitter:card" content="summary_large_image">') if (og or OG.get("std")) else ""}
<meta property="article:modified_time" content="{I_DAG_ISO}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/ikon-32.png" sizes="32x32" type="image/png">
<link rel="icon" href="/assets/ikon-96.png" sizes="96x96" type="image/png">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/assets/ikon-180.png">
<link rel="preload" href="/assets/fonts/inter-tight-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/inter-tight-latin-600-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{css}">
{ldtxt}
</head>
<body>
<a class="spring" href="#indhold">Spring til indhold</a>
{header(sti)}
<main id="indhold">
<div class="w">
{kr_html}
{hero if hero else f'<h1 class="serif">{e(h1)}</h1>'}
{indhold}
</div>
</main>
{footer()}
<script src="{js}" defer></script>
{adr_js}
</body>
</html>
"""
    side = re.sub(r"\n\s*\n", "\n", side)
    if sti == "/404.html":
        maal = os.path.join(ROD, "404.html")
    else:
        mappe = os.path.join(ROD, sti.strip("/"))
        os.makedirs(mappe, exist_ok=True)
        maal = os.path.join(mappe, "index.html")
    with open(maal, "w", encoding="utf-8") as f:
        f.write(side)
    if not noindex and sti != "/404.html":
        SIDER.append(sti)
        m_ = re.search(r"(?s)<main.*?</main>", side)
        kerne = re.sub(r'<p class="byline">.*?</p>', "", m_.group(0) if m_ else side)
        kerne = kerne.replace(I_DAG_ISO, "").replace(dato(I_DAG_ISO), "")
        SIDE_HASH[sti] = hashlib.sha1(kerne.encode()).hexdigest()[:16]


# ---------------------------------------------------------------- adressetjek

DAEKNING = laes("daekning.json") if os.path.exists(os.path.join(ROD, "data", "daekning.json")) else None
KORT = laes("kommunekort.json") if os.path.exists(os.path.join(ROD, "data", "kommunekort.json")) else None


KORT_TEK = [("f", "Fiber", 3, "fiber"), ("k", "Kabel", 4, "bredbånd over kabel-tv-nettet"), ("x", "DSL", 5, "bredbånd over telefonstikket"),
            ("w", "Fast trådløst", 6, "fast trådløst bredbånd"), ("m", "Mobilt 1.000", 7, "mobilt bredbånd på 1.000 Mbit/s")]


def kort_farve(a):
    """0-100 % på samme skala for alle teknologier, så kortene kan sammenlignes."""
    st = [(0, (237, 242, 246)), (.25, (190, 217, 236)), (.5, (116, 173, 215)), (.75, (38, 121, 184)), (1, (8, 58, 102))]
    a = max(0, min(1, a))
    for (a0, c0), (a1, c1) in zip(st, st[1:]):
        if a <= a1:
            t = (a - a0) / (a1 - a0)
            return "#%02x%02x%02x" % tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))


def kort_png(km):
    """Fiber og kabel side om side som billede til deling, indlejring og Google Billeder."""
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        return None
    F = lambda w, s_: ImageFont.truetype(os.path.join(ROD, "_build", "fonte", f"InterTight-{w}.ttf"), s_)
    S_, W_, H_ = 2, 1600, 900
    im = Image.new("RGB", (W_ * S_, H_ * S_), "#ffffff")
    d = ImageDraw.Draw(im)
    T_ = sum(r[1] for r in km)
    d.text((60 * S_, 40 * S_), "Hvor kan du få fiber, og hvor kan du få kabel?", font=F(700, 46 * S_), fill="#0f2233")
    for n_, (ox, kol, navn_) in enumerate(((60, 2, "Fiber"), (830, 3, "Kabel-tv-net"))):
        andel = {r[0]: r[kol] / r[1] for r in km if r[1]}
        sk, oy = .78, 190
        d.text((ox * S_, 122 * S_), f"{navn_}: {pct(sum(r[kol] for r in km), T_)} % af adresserne", font=F(600, 27 * S_), fill="#0b63a8")
        for n, path in KORT["kommuner"].items():
            for del_ in path.split("Z"):
                pts = [(float(x), float(y)) for x, y in re.findall(r"(-?\d+) (-?\d+)", del_)]
                if len(pts) > 2:
                    d.polygon([((ox + x * sk) * S_, (oy + y * sk) * S_) for x, y in pts],
                              fill=kort_farve(andel[n]) if n in andel else "#dde3e8", outline="#ffffff")
        d.rounded_rectangle(((ox + 800 * sk) * S_, (oy + 40 * sk) * S_, (ox + 905 * sk) * S_, (oy + 175 * sk) * S_), 10 * S_, outline="#d5e1ea", width=2 * S_)
    for i in range(400):
        d.line(((60 + i) * S_, 800 * S_, (60 + i) * S_, 814 * S_), fill=kort_farve(i / 399), width=S_)
    for t_, x_, an in (("0 %", 60, "la"), ("50 %", 260, "ma"), ("100 %", 460, "ra")):
        d.text((x_ * S_, 822 * S_), t_, font=F(500, 16 * S_), fill="#566879", anchor=an)
    d.text((1540 * S_, 806 * S_), "bredbaandoverblik.dk", font=F(700, 22 * S_), fill="#0b63a8", anchor="ra")
    d.text((1540 * S_, 840 * S_), f"Tal: Digitaliseringsstyrelsens Bredbåndskortlægning {SITE['bbk']['aar']}. Kommunegrænser: DAGI.", font=F(500, 16 * S_), fill="#566879", anchor="ra")
    im = im.resize((W_, H_), Image.LANCZOS).quantize(colors=256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    os.makedirs(os.path.join(ROD, "assets", "og"), exist_ok=True)
    im.save(os.path.join(ROD, "assets", "og", "bredbaandskort-kommuner.png"))
    return "/assets/og/bredbaandskort-kommuner.png"


def kort_html(km):
    if not KORT:
        return "", None
    png = kort_png(km)
    kb = sorted(km, key=lambda r: r[3] / r[1])
    ingen = [r for r in kb if r[3] / r[1] < .05]
    embed = (f'<a href="{BASE}/#daekning-kort"><img src="{BASE}/assets/og/bredbaandskort-kommuner.png" width="800" height="450" '
             f'alt="Kort over fiber og kabel pr. kommune i Danmark"></a><br><small>Kort: <a href="{BASE}/">Bredbåndoverblik</a>, '
             "tal fra Bredbåndskortlægningen</small>")
    faner = "".join(f'<button type="button" data-m="{k}" data-tekst="{e(tx)}"{" class=\"on\"" if k == "k" else ""}>{e(n)}</button>' for k, n, _, tx in KORT_TEK)
    html_ = f"""<div class="dkort" id="daekning-kort">
 <div class="dkort-top"><h3>Danmarkskort: skift mellem teknologierne</h3><div class="dkort-fane" role="group" aria-label="Teknologi på kortet">{faner}</div></div>
 <p class="tab-under">Jo mørkere farve, jo flere af kommunens adresser kan få <span class="dkort-tx">bredbånd over kabel-tv-nettet</span>. Tryk på en kommune for at se dens postnumre.</p>
 <figure class="dkort-fig">
  <svg viewBox="15 20 900 675" role="img" aria-labelledby="dkort-tt"><title id="dkort-tt">Kort over bredbåndsteknologier pr. kommune i Danmark</title>
   <rect x="800" y="40" width="105" height="135" rx="10" fill="none" stroke="#d5e1ea" stroke-width="1.5"/><text x="810" y="58" class="dkort-bh">Bornholm</text>
   <g class="dkort-g"></g></svg>{f'<noscript><img src="{png}" width="1600" height="900" alt="Kort over fiber og kabel pr. kommune i Danmark"></noscript>' if png else ""}
  <div class="dkort-tip" hidden></div>
  <div class="dkort-leg" aria-hidden="true"><i></i><span class="dkort-sk"><b>0 %</b><b>50 %</b><b>100 %</b></span></div>
  <figcaption class="lille">Tal: {e(SITE['bbk']['kilde'])}. Kommunegrænser: DAGI, Klimadatastyrelsen.</figcaption>
 </figure>
 <div class="dkort-knap"><button type="button" class="knap knap-alm dkort-del">Del kortet</button><button type="button" class="knap knap-alm dkort-ind" aria-expanded="false">Sæt kortet ind på din side</button>{f'<a class="knap knap-alm" href="{png}" download>Hent som PNG</a>' if png else ""}<a class="knap knap-alm" href="/assets/bredbaand-kommuner.csv" download>Hent tallene (CSV)</a></div>
 <div class="dkort-embed" hidden><label for="dkort-kode">Kopiér koden. Billedet skifter af sig selv, når der kommer nye tal.</label><textarea id="dkort-kode" readonly rows="4">{e(embed)}</textarea></div>
 <div class="dkort-pn" aria-live="polite"></div>
 <p>Fiber findes næsten overalt, men kabel følger de gamle antenneanlæg: Højest ligger {e(kb[-1][0])} med {pct(kb[-1][3], kb[-1][1])} %, {e(kb[-2][0])} med {pct(kb[-2][3], kb[-2][1])} % og {e(kb[-3][0])} med {pct(kb[-3][3], kb[-3][1])} %. {f"I {len(ingen)} kommuner kan under 5 % af adresserne få det." if len(ingen) > 1 else f"Lavest ligger {e(kb[0][0])} med {pct(kb[0][3], kb[0][1])} %."}</p>
</div>"""
    img_ld = ({"@type": "ImageObject", "contentUrl": BASE + png, "url": BASE + png, "name": "Fiber og kabel pr. kommune i Danmark",
               "width": 1600, "height": 900, "creator": ORG, "license": BASE + "/#daekning-brug",
               "acquireLicensePage": BASE + "/#daekning-brug", "creditText": "Bredbåndoverblik"} if png else None)
    return html_, img_ld


def pct(a, b):
    return f"{100 * a / b:.1f}".replace(".", ",") if b else "0"


def kommuner():
    """[kommune, adresser, fiber, kabel, xdsl, fwa, mobil 1000, gigabit, postnumre]. Hvert postnummer tæller i den
    kommune, flest af dets adresser ligger i."""
    k = {}
    for x in DAEKNING["pn"]:
        if not x[1]:
            continue
        r = k.setdefault(x[1], [0] * 8)
        for i in range(7):
            r[i] += x[i + 2]
        r[7] += 1
    return sorted(([n] + v for n, v in k.items() if v[0]), key=lambda r: r[0])


def daekning_afsnit():
    """Dækning pr. teknologi på forsiden. Ét afsnit, ingen undersider pr. by."""
    if not DAEKNING:
        return "", None
    pn, t = DAEKNING["pn"], DAEKNING["tot"]
    A = t["adresser"]
    km = kommuner()
    kol = [2, 3, 4, 5]
    td = lambda r, off=0: "".join(f'<td class="tal">{pct(r[i + off], r[1 + off])} %</td>' for i in kol)
    km_rk = "".join(f'<tr><th scope="row">{e(r[0])}</th><td class="tal">{kr(r[1])}</td>{td(r)}</tr>' for r in km)
    hoved = lambda f: (f'<thead><tr><th scope="col">{f}</th><th scope="col">Adresser</th><th scope="col">Fiber</th><th scope="col">Kabel</th>'
                       '<th scope="col">DSL</th><th scope="col">Fast trådløst</th></tr></thead>')
    kort_h, kort_ld = kort_html(km)
    uden = sorted((x for x in pn if x[2] >= 1500), key=lambda x: -(x[9] / x[2]))[:8]
    rk = "".join(f'<tr><th scope="row">{x[0]} {e(x[1])}</th><td class="tal">{kr(x[2])}</td>{td(x, 1)}</tr>' for x in uden)
    h = f"""<section class="boks-hvid daekning" id="daekning" aria-labelledby="dk-h">
 <h2 id="dk-h">Bredbåndsdækning i Danmark pr. teknologi</h2>
 <p class="tab-under">Optalt adresse for adresse i Bredbåndskortlægningen: {kr(A)} adresser i {kr(len(pn))} postnumre.</p>
 <div class="dk-kpi"><div><b class="tal">{pct(t['to_faste'], A)} %</b>har mindst to faste teknologier at vælge imellem</div><div><b class="tal">{kr(t['kabel_uden_fiber'])}</b>adresser har kabel, men ikke fiber</div><div><b class="tal">{kr(t['ingen_fast'])}</b>adresser har hverken fiber, kabel eller DSL</div></div>
 <h3>Så mange kan få hver teknologi</h3>
 <p class="tab-under">Søjlen er andelen af alle adresser. Til højre står det billigste tilbud lige nu.</p>
 <ul class="tk-l">{tek_start()}</ul>
 <div class="dk-g">
  <div>
   <div class="dk-felt"><label for="dk-s" class="sr">Postnummer</label><input id="dk-s" type="text" inputmode="numeric" maxlength="4" autocomplete="off" placeholder="Postnummer, fx 5000"><button type="button" class="adr-knap">Vis</button></div>
   <div class="dk-res" aria-live="polite"><p class="dk-tom">Skriv dit postnummer, og se andelen af adresser med hver teknologi.</p></div>
   <p class="dk-n">Gælder hele postnummeret. Din egen adresse slår du op i <a href="#adr-felt">feltet øverst</a>.</p>
  </div>
  <div>
   <h3>Her mangler flest en fast forbindelse</h3>
   <div class="mini-rul"><table class="enkel dk-t"><caption class="sr">Postnumre med over 1.500 adresser og størst andel uden fast forbindelse</caption>{hoved("Postnummer")}<tbody>{rk}</tbody></table></div>
   <p class="lille">Postnumre med mindst 1.500 adresser, sorteret efter andelen helt uden fiber, kabel og DSL.</p>
  </div>
 </div>
 {kort_h}
 <details class="dk-kom"><summary class="dk-s">Alle {len(km)} kommuner i en tabel</summary>
  <p class="tab-under">Kommunetallet er postnumrene lagt sammen. Et postnummer, der ligger i to kommuner, tæller kun med i den, hvor flest af adresserne er.</p>
  <div class="tabel-rul"><table class="enkel dk-t"><caption class="sr">Andel af adresser med hver teknologi pr. kommune</caption>{hoved("Kommune")}<tbody>{km_rk}</tbody></table></div></details>
 <h3>Forbehold ved tallene</h3>
 <p>En adresse tæller med, når mindst ét selskab har indberettet, at det kan levere teknologien til private dér. Alle adresser har mobilt bredbånd i kortlægningen, så på kortet viser jeg i stedet, hvor det når 1.000 Mbit/s. Kortlægningen skelner ikke mellem 4G og 5G.</p>
 <div class="dk-dl"><a class="knap knap-alm" href="/assets/bredbaand-postnumre.csv" download>Hent alle postnumre (CSV)</a>
 <p class="dk-cit" id="daekning-brug"><b>Må jeg bruge tallene?</b> Ja, også i artikler. Skriv »Bredbåndoverblik på baggrund af Digitaliseringsstyrelsens Bredbåndskortlægning«, og link hertil.</p></div>
</section>"""
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": "Bredbåndsteknologier pr. postnummer og kommune i Danmark",
          "description": f"Andel af adresser med fiber, kabel-tv-net, xDSL og fast trådløst bredbånd i {len(pn)} postnumre og {len(km)} kommuner, optalt i Bredbåndskortlægningen {SITE['bbk']['aar']}.",
          "url": BASE + "/#daekning", "creator": ORG, "isBasedOn": "https://tjekditnet.dk/",
          "spatialCoverage": "Danmark", "dateModified": I_DAG_ISO,
          "license": {"@type": "CreativeWork", "name": "Fri brug med kildehenvisning til Bredbåndoverblik og Digitaliseringsstyrelsens Bredbåndskortlægning",
                      "url": BASE + "/#daekning-brug"},
          **({"image": kort_ld} if kort_ld else {}),
          "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": BASE + "/assets/bredbaand-postnumre.csv"},
                           {"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": BASE + "/assets/bredbaand-kommuner.csv"}]}
    return h, ld


def skriv_daekning():
    if not DAEKNING:
        return
    pn = DAEKNING["pn"]
    with open(os.path.join(ROD, "assets", "daekning.json"), "w", encoding="utf-8") as f:
        json.dump({x[0]: x[1:] for x in pn}, f, ensure_ascii=False, separators=(",", ":"))
    hov = "adresser;fiber;fiber_pct;kabel;kabel_pct;xdsl;xdsl_pct;fast_traadloest;fast_traadloest_pct;mobil_1000_mbit;mobil_1000_mbit_pct\n"
    ln = lambda n, v: str(n) + "".join(f";{x};{pct(x, n)}" for x in v) + "\n"
    with open(os.path.join(ROD, "assets", "bredbaand-postnumre.csv"), "w", encoding="utf-8-sig") as f:
        f.write("postnummer;kommune;" + hov)
        for x in pn:
            f.write(f"{x[0]};{x[1]};" + ln(x[2], x[3:8]))
    with open(os.path.join(ROD, "assets", "bredbaand-kommuner.csv"), "w", encoding="utf-8-sig") as f:
        f.write("kommune;" + hov)
        for r in kommuner():
            f.write(f"{r[0]};" + ln(r[1], r[2:7]))


def adr_felt(fid, eks=None, knap="Tjek adressen"):
    ek = f" data-eksempler='{e(eks)}'" if eks else ""
    return f"""<div class="adr-felt">
   <label for="{fid}" class="sr">Din adresse</label>
   <input id="{fid}" type="text" autocomplete="off" spellcheck="false" inputmode="search"
    role="combobox" aria-expanded="false" aria-controls="{fid}-l" aria-autocomplete="list"
    placeholder="Fx Vindegade 57, 5000 Odense"{ek}>
   <button type="button" class="adr-knap">{knap}</button>
   <ul id="{fid}-l" role="listbox" hidden></ul>
  </div>"""


def tabel_adr(fid, tekst="Vis kun det, min adresse kan få", knap="Tjek"):
    lbl = f'<span class="tab-adr-l">{tekst}</span>' if tekst else ""
    return (f'<div class="adr tab-adr" data-mode="tabel" data-api="{1 if SITE.get("tjekditnet_api") else 0}">{lbl}{adr_felt(fid, knap=knap)}'
            f'<div class="tab-adr-res" aria-live="polite" hidden></div></div>')


def tek_start():
    """Hele landet: andel af adresser og billigste tilbud pr. teknologi."""
    t = DAEKNING["tot"]; A = t["adresser"]
    rk = ""
    for navn, felt, teks in (("Fiber", "fiber", ("fiber",)), ("Kabel", "kabel", ("coax",)), ("Mobilt bredbånd", "mobil", ("5g", "4g")),
                             ("DSL", "xdsl", ("dsl",)), ("Fast trådløst", "fwa", ())):
        b = _billigst(lambda a: a["teknologi"] in teks)
        p = 100 * t[felt] / A
        pris = (f'<b>{kr(b["aar1"])} kr.</b><span>første år hos {e(b["udbyder_navn"])}</span>' if b else "<b>Ingen tilbud</b><span>i sammenligningen</span>")
        rk += (f'<li class="tk-r"><span class="tk-n"><b>{navn}</b></span><span class="tk-b"><span class="tk-s"><i style="width:{max(p, .8):.1f}%"></i>'
               f'<em class="tal">{pct(t[felt], A)} %</em></span></span><span class="tk-p">{pris}</span></li>')
    return rk


def adressetjek(h1, kort_svar_tekst):
    eks = json.dumps(["Vindegade 57, 5000 Odense", "Julsøvej 64B, 8600 Silkeborg"], ensure_ascii=False)
    api = "1" if SITE.get("tjekditnet_api") else "0"
    uden = json.dumps([{"n": x["navn"], "u": x["url"]} for x in UDEN_PRIS], ensure_ascii=False)
    t = DAEKNING["tot"]; A = t["adresser"]
    return f"""<section class="adr hero" aria-label="Adressetjek" data-api="{api}" data-uden='{e(uden)}'>
 <div class="hero-v">
  <h1 class="serif">{h1}</h1>
  {kort_svar(kort_svar_tekst)}
  {adr_felt("adr-felt", eks)}
  <p class="lille">{"Adressen bruges kun til opslaget og bliver ikke gemt sammen med din IP-adresse." if api == "1" else "Opslaget sker i din browser. Adressen bliver ikke sendt til mig."}</p>
  <!--byline-->
  <div class="hero-n"><p><b>{pct(t["fiber"], A)} %</b>kan få fiber</p><p><b>{pct(t["kabel"], A)} %</b>kan få kabel</p><p><b>{pct(t["to_faste"], A)} %</b>kan vælge mellem flere faste</p></div>
 </div>
 <div class="adr-resultat" aria-live="polite" hidden></div>
 {hero_kort()}
</section>"""


def hero_kort(start="Odense"):
    """Kommunekortet i heroen. Kortet i dækningsafsnittet kopierer fladerne herfra i browseren, så de kun ligger i siden én gang."""
    if not KORT:
        return ""
    km = kommuner(); data = {r[0]: r for r in km}
    T_ = sum(r[1] for r in km)
    stier = []
    for n, path in KORT["kommuner"].items():
        r = data.get(n)
        if r:
            at = "".join(f' data-{k}="{r[i - 1]}"' for k, _, i, _ in KORT_TEK)
            stier.append(f'<path d="{path}" fill="{kort_farve(r[3] / r[1])}" data-kom="{e(n)}" data-n="{r[1]}"{at}{" class=\"akt\"" if n == start else ""}/>')
        else:
            stier.append(f'<path d="{path}" fill="#dde3e8"/>')
    # Midten af startkommunen i procent af kortet, så skiltet står rigtigt før scriptet er hentet
    pkt = [(float(x), float(y)) for x, y in re.findall(r"(-?\d+) (-?\d+)", KORT["kommuner"][start])]
    x = (min(p[0] for p in pkt) + max(p[0] for p in pkt)) / 2
    y = (min(p[1] for p in pkt) + max(p[1] for p in pkt)) / 2
    r = data[start]
    knapper = "".join(f'<button type="button" data-m="{k}" data-tekst="{tx}" data-sum="{pct(sum(q[i - 1] for q in km), T_)}" aria-pressed="{"true" if k == "k" else "false"}">{n}</button>'
                      for k, n, i, tx in (("f", "Fiber", 3, "fiber"), ("k", "Kabel", 4, "kabel"), ("x", "DSL", 5, "DSL"), ("m", "Mobilt", 7, "1.000 Mbit/s mobilt")))
    return f"""<div class="hero-m">
  <svg viewBox="15 20 900 675" role="img" aria-label="Danmarkskort med andelen af adresser, der kan få hver teknologi, pr. kommune">
   <rect x="800" y="40" width="105" height="135" rx="10" fill="none" stroke="#d5e1ea" stroke-width="1.5"/><text x="810" y="60" class="dkort-bh">Bornholm</text>
   <g class="hero-g">{"".join(stier)}</g></svg>
  <div class="hero-f"><p><b class="hero-sum">{pct(sum(q[3] for q in km), T_)} %</b> kan få <span class="hero-tx">kabel</span></p><div class="hero-fk" role="group" aria-label="Teknologi på kortet">{knapper}</div><div class="hero-sk" aria-hidden="true"><span>0 %</span><i></i><span>100 %</span></div></div>
  <div class="hero-tip" style="left:{(x - 15) / 9:.1f}%;top:{(y - 20) / 6.75:.1f}%"><b>{start}</b><span>Fiber {pct(r[2], r[1])} %</span><span>Kabel {pct(r[3], r[1])} %</span></div>
 </div>"""



# ---------------------------------------------------------------- hjælpere til tal i tekst

def billigst(liste, felt="aar1"):
    return min(liste, key=lambda a: (a[felt], 0 if a.get("provision", True) else 1)) if liste else None


def selskabsnavne(liste):
    n = sorted({a.get("udbyder_navn") or SELSKABER[a["udbyder"]]["navn"] for a in liste}, key=str.lower)
    return ", ".join(n[:-1]) + " og " + n[-1] if len(n) > 1 else (n[0] if n else "")






# ---------------------------------------------------------------- sider

def main():
    for f in ("assets/css/site.css", "assets/js/site.js", "assets/js/adressetjek.js"):
        if not os.path.exists(os.path.join(ROD, f)):
            raise SystemExit(f"Mangler {f}")
    ctx = {k: v for k, v in globals().items() if not k.startswith("_")}
    minificer_css()
    lav = min((a.get("intro_pris") or a["pris"]) for a in TILBUD)
    n_sel = len(SELSKABER_MED_TILBUD)
    OG["std"] = delebillede("bredbaandoverblik.png", dato(I_DAG_ISO), "Sammenlign bredbånd",
                            f"{len(TILBUD)} tilbud", f"Fiber, kabel, 5G og DSL fra {n_sel} udbydere, på din adresse")
    navne_b = " og ".join(sorted({a["udbyder_navn"] for a in TILBUD if a["aar1"] == BILLIGST["aar1"]}))
    OG["billigste"] = delebillede("billigt-bredbaand.png", dato(I_DAG_ISO), "Billigt bredbånd lige nu",
                                  f"{kr(BILLIGST['aar1'])} kr.", f"for hele det første år hos {navne_b}")
    T.byg(ctx)
    skriv_filer()
    skriv_daekning()
    print(f"Bygget {len(SIDER)} indekserbare sider, {len(TILBUD)} tilbud fra {n_sel} selskaber.")


IKON_SVG = MÆRKE_SVG.replace('<svg class="mærke-ikon"', '<svg xmlns="http://www.w3.org/2000/svg"').replace(' aria-hidden="true"', "")


def skriv_filer():
    sti_d = os.path.join(ROD, "data", "sidedatoer.json")
    gl = json.load(open(sti_d, encoding="utf-8")) if os.path.exists(sti_d) else {}
    ny = {}
    for s_ in SIDER:
        h_ = SIDE_HASH.get(s_)
        ny[s_] = gl[s_] if s_ in gl and gl[s_][0] == h_ else [h_, I_DAG_ISO]
    with open(sti_d, "w", encoding="utf-8") as f:
        json.dump(ny, f, ensure_ascii=False, indent=0, sort_keys=True)
    sm = "".join(f"<url><loc>{BASE}{s}</loc><lastmod>{ny[s][1]}</lastmod></url>" for s in sorted(SIDER))
    with open(os.path.join(ROD, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write(f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>\n')
    with open(os.path.join(ROD, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nDisallow: /api/\nSitemap: {BASE}/sitemap.xml\n")
    with open(os.path.join(ROD, ".htaccess"), "w", encoding="utf-8") as f:
        f.write(f"""# Bygget af _build/build.py
RewriteEngine On
# Certifikatudstedelse må ikke sendes videre
RewriteRule ^\\.well-known/ - [L]
RewriteCond %{{HTTPS}} off [OR]
RewriteCond %{{HTTP_HOST}} ^www\\. [NC]
RewriteRule ^ https://{DOM}%{{REQUEST_URI}} [L,R=301]
ErrorDocument 404 /404.html
# Korte og gamle skrivemåder sendes til den rigtige side
Redirect 301 /billigt-bredbaand-tilbud/ https://{DOM}/billigt-bredbaand/
Redirect 301 /coax-bredbaand/ https://{DOM}/kabel-bredbaand/
Redirect 301 /dsl-bredbaand/ https://{DOM}/hvilket-bredbaand/
<IfModule mod_headers.c>
 <FilesMatch "\\.(css|js|woff2|svg|webp)$">
  Header set Cache-Control "public, max-age=31536000, immutable"
 </FilesMatch>
 <FilesMatch "\\.json$">
  Header set Cache-Control "public, max-age=86400"
 </FilesMatch>
 Header always set X-Content-Type-Options "nosniff"
 Header always set Referrer-Policy "strict-origin-when-cross-origin"
</IfModule>
<IfModule mod_deflate.c>
 AddOutputFilterByType DEFLATE text/html text/css application/javascript application/json image/svg+xml
</IfModule>
""")
    with open(os.path.join(ROD, "favicon.svg"), "w", encoding="utf-8") as f:
        f.write(IKON_SVG)
    with open(os.path.join(ROD, "data", "_faq.json"), "w", encoding="utf-8") as f:
        json.dump(FAQ_SET, f, ensure_ascii=False)
    with open(os.path.join(ROD, "data", "_tilbud.json"), "w", encoding="utf-8") as f:
        json.dump(TILBUD, f, ensure_ascii=False, indent=0)


if __name__ == "__main__":
    main()
