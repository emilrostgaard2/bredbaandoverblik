# -*- coding: utf-8 -*-
"""Validerer det byggede site. Fejl stopper deploy; advarsler gør ikke.

Kør fra projektroden:  python3 _build/validate.py
"""

import os
import re
import sys
import glob
import json
from html.parser import HTMLParser

ROD = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPRING = {".git", ".github", "_build", "data", "assets", "node_modules", "api", "_raw_logo"}
with open(os.path.join(ROD, "data", "site.json"), encoding="utf-8") as _f:
    DOM = json.load(_f)["domaene"]

# Ord og vendinger, som siden ikke bruger (redaktionelle regler)
FORBUDT = ["afgørende", "uanset om du", "skræddersyet", "i sidste ende", "kort sagt", "det handler om",
           "markant", "nøglen til", "essentiel", "lynhurtig"]
# Andre sammenligningssider må der ikke linkes til
SAMMENLIGNERE = ["internet-udbydere.dk", "bredbaandsguiden", "tjekbredbaand", "giraffy", "pricerunner",
                 "mobilsiden.dk", "samlino", "bytt.no", "//bredbaand.dk", "bredbånd.dk", "billigtbredbaand", "billigstbredbaand", "internetmatch", "prispanda", "speedtest"]
# Ejerens egne søstersider må kun linkes i forfatterboksen på forsiden, hvor ejerskabet står åbent
SOESTERSIDER = ["https://fibernetoverblik.dk/", "https://5goverblik.dk/"]
SAETNINGER = {}

fejl = []
advarsler = []


class Sideparser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.titel = ""
        self.i_titel = False
        self.beskrivelse = ""
        self.kanonisk = ""
        self.h1 = []
        self.i_h1 = False
        self.billeder = []
        self.links = []
        self.jsonld = []
        self.i_jsonld = False
        self.h_niveauer = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "body":
            self.i_body = True
        if tag == "title" and not getattr(self, "i_body", False):
            self.i_titel = True
        elif tag == "meta":
            if a.get("name") == "description":
                self.beskrivelse = a.get("content", "")
        elif tag == "link" and a.get("rel") == "canonical":
            self.kanonisk = a.get("href", "")
        elif tag == "h1":
            self.i_h1 = True
            self.h_niveauer.append(1)
        elif tag in ("h2", "h3", "h4"):
            self.h_niveauer.append(int(tag[1]))
        elif tag == "img":
            self.billeder.append(a)
        elif tag == "a" and a.get("href"):
            self.links.append(a)
        elif tag == "script" and a.get("type") == "application/ld+json":
            self.i_jsonld = True

    def handle_endtag(self, tag):
        if tag == "title":
            self.i_titel = False
        elif tag == "h1":
            self.i_h1 = False
        elif tag == "script":
            self.i_jsonld = False

    def handle_data(self, d):
        if self.i_titel:
            self.titel += d
        if self.i_h1:
            self.h1.append(d)
        if self.i_jsonld:
            self.jsonld.append(d)


def find_sider():
    for rod, mapper, filer in os.walk(ROD):
        mapper[:] = [m for m in mapper if m not in SPRING and not m.startswith(".")]
        for f in filer:
            # Bekræftelsesfiler fra partnernetværk er ikke sider
            if f.endswith(".html"):
                yield os.path.join(rod, f)


def url_af(filsti):
    rel = os.path.relpath(filsti, ROD)
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel[: -len("index.html")]
    return "/" + rel


def ordantal(html):
    tekst = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    tekst = re.sub(r"<style.*?</style>", " ", tekst, flags=re.S)
    tekst = re.sub(r"<[^>]+>", " ", tekst)
    return len(tekst.split())


def main():
    sider = sorted(find_sider())
    if not sider:
        fejl.append("Ingen HTML-sider fundet — kørte build.py?")
        return rapporter()

    kendte = set()
    for s in sider:
        kendte.add(url_af(s))

    titler = {}
    beskrivelser = {}
    rapport = []

    for filsti in sider:
        url = url_af(filsti)
        with open(filsti, encoding="utf-8") as f:
            html = f.read()

        p = Sideparser()
        p.feed(html)
        titel = p.titel.strip()
        ord_ = ordantal(html)
        rapport.append((url, len(titel), len(p.beskrivelse), ord_))

        # Titel
        if not titel:
            fejl.append(f"{url}: mangler <title>")
        elif not (30 <= len(titel) <= 62) and not url.endswith("404.html"):
            fejl.append(f"{url}: titel er {len(titel)} tegn (skal være 30-62)")
        if titel in titler:
            fejl.append(f"{url}: samme titel som {titler[titel]}")
        titler[titel] = url

        # Beskrivelse
        if not p.beskrivelse:
            fejl.append(f"{url}: mangler meta description")
        elif not (90 <= len(p.beskrivelse) <= 165):
            fejl.append(f"{url}: meta description er {len(p.beskrivelse)} tegn (skal være 90-165)")
        if p.beskrivelse in beskrivelser:
            fejl.append(f"{url}: samme meta description som {beskrivelser[p.beskrivelse]}")
        beskrivelser[p.beskrivelse] = url

        # Kanonisk
        if not p.kanonisk and not url.endswith("404.html"):
            fejl.append(f"{url}: mangler canonical")

        # H1
        if len(p.h1) == 0 and not url.endswith("404.html"):
            fejl.append(f"{url}: mangler H1")

        # Overskriftshierarki — spring på mere end ét niveau
        forrige = None
        for n in p.h_niveauer:
            if forrige and n > forrige + 1:
                advarsler.append(f"{url}: overskrift springer fra h{forrige} til h{n}")
                break
            forrige = n

        # Billeder uden alt
        for b in p.billeder:
            if "alt" not in b:
                fejl.append(f"{url}: <img src={b.get('src')}> mangler alt-tekst")

        # Interne links
        for a in p.links:
            href = a["href"]
            if href.startswith(("http", "mailto:", "tel:", "#")):
                if href.startswith("http") and DOM not in href:
                    rel = a.get("rel", "")
                    if "nofollow" not in rel and "sponsored" not in rel and "noopener" not in rel:
                        advarsler.append(f"{url}: eksternt link uden rel-attribut: {href}")
                continue
            maal = href.split("#")[0].split("?")[0]
            if maal and maal not in kendte and not maal.startswith("/assets/"):
                if not os.path.exists(os.path.join(ROD, maal.strip("/"))):
                    fejl.append(f"{url}: dødt internt link → {maal}")

        # JSON-LD
        if not p.jsonld and not url.endswith("404.html"):
            advarsler.append(f"{url}: ingen JSON-LD struktureret data")
        for blok in p.jsonld:
            try:
                json.loads(blok)
            except json.JSONDecodeError as ex:
                fejl.append(f"{url}: ugyldig JSON-LD ({ex})")

        # Indholdslængde
        if ord_ < 300 and url not in ("/404.html", "/privatliv/"):
            advarsler.append(f"{url}: kun {ord_} ord")

        # Præcis én H1
        if len(re.findall(r"<h1[\s>]", html)) > 1:
            fejl.append(f"{url}: mere end én H1")

        # Canonical skal pege på siden selv (ellers ignorerer Google den)
        noindex = 'content="noindex' in html
        if p.kanonisk and not noindex and not url.endswith("404.html"):
            if p.kanonisk != f"https://{DOM}" + url:
                fejl.append(f"{url}: canonical peger på {p.kanonisk}")

        # Tom ændringsdato
        if '<meta property="article:modified_time" content="">' in html:
            fejl.append(f"{url}: tom article:modified_time")

        # Skabelonrester og tal, der ikke giver mening
        synlig = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        synlig = re.sub(r"<[^>]+>", " ", synlig)
        synlig = re.sub(r"\s+", " ", synlig)
        for moenster, hvad in (
                (r"\[\[", "uerstattet pladsholder [["),
                (r"\bNone\b", "None i teksten"),
                (r"\b9999 GB\b", "9999 GB i stedet for fri data"),
                (r"\bfra 0 til 0\b", "'fra 0 til 0'"),
                (r"(?<![\d.,])1 (selskaber|abonnementer|prisændringer|målinger|produkter|tilbud fra 1)\b", "forkert flertal efter 1"),
                (r"(?<![\d.,])(\d[\d.]*)–\1(?![\d.,])", "interval med samme tal i begge ender"),
                (r"\b5g (internet|bredbånd)\b", "'5g' med lille g"),
                (r"\bTDC NETs\b|\bTN-Networks\b", "forkert genitiv af netnavn"),
                (r"\bkr\.\.", "dobbelt punktum efter kr."),
        ):
            m_ = re.search(moenster, synlig)
            if m_:
                fejl.append(f"{url}: {hvad} — »{synlig[max(0, m_.start() - 40):m_.end() + 30].strip()}«")

        # Påstande vi ikke kan dokumentere (markedsføringsloven § 5)
        for moenster in (r"(?<!ikke )(?<!dækker )(?<!&quot;)hele markedet(?! i vores)", r"(?<!&quot;)alle danske (udbydere|mobilselskaber)",
                         r"\buafhængig(e)? (sammenligning|prissammenligning|side)", r"\btestvinder", r"\bbedst i test"):
            m_ = re.search(moenster, synlig, re.I)
            if m_:
                advarsler.append(f"{url}: udokumenteret påstand — »{synlig[max(0, m_.start() - 50):m_.end() + 20].strip()}«")

        # ---- regler for bredbaandoverblik.dk
        brod = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
        if "404" not in url:
            if 'class="kort-svar"' not in html or html.find('class="kort-svar"') > html.find("</h1>") + 400:
                fejl.append(f"{url}: siden starter ikke med »Kort svar« lige under H1")
        if "—" in synlig:
            fejl.append(f"{url}: lang tankestreg i teksten")
        for ordet in FORBUDT:
            if re.search(r"\b" + ordet, synlig, re.I):
                fejl.append(f"{url}: forbudt ord »{ordet}«")
        if url != "/privatliv/" and re.search(r"\b(vi|vores|os)\b", synlig, re.I):
            m_ = re.search(r"\b(vi|vores|os)\b", synlig, re.I)
            fejl.append(f"{url}: »{m_.group(1)}« i teksten (skriv i første person ental) — »{synlig[max(0, m_.start()-40):m_.end()+30]}«".replace(" — ", ": "))
        if url != "/" and any(x in html for x in SOESTERSIDER):
            fejl.append(f"{url}: søstersider må kun linkes på forsiden")
        if url == "/" and "Jeg står også bag" not in synlig:
            fejl.append("/: ejerskabet af søstersiderne mangler i forfatterboksen")
        if re.search(r"\bmdr\.\.|\b(jan|feb|mar|apr|jun|jul|aug|sep|okt|nov|dec)\.\.", synlig):
            fejl.append(f"{url}: dobbelt punktum efter forkortelse")
        for m_ in re.finditer(r'\bid="(\d[^"]*)"', html):
            fejl.append(f"{url}: id starter med et tal: {m_.group(1)}")
        n_sam = html.count("data-sammenligning")
        if n_sam > 2:
            fejl.append(f"{url}: {n_sam} sammenligningsbokse (højst 2)")
        nav = re.search(r'<nav class="nav".*?</nav>', html, re.S)
        if nav and nav.group(0).count("<a ") > 17:
            fejl.append(f"{url}: menuen har mere end 17 links")
        fod = re.search(r'<footer.*?</footer>', html, re.S)
        if fod and fod.group(0).count("<a ") > 30:
            fejl.append(f"{url}: footeren har mere end 30 links")
        for a in p.links:
            h = a["href"]
            if any(x in h for x in SAMMENLIGNERE):
                fejl.append(f"{url}: link til sammenligningsside {h}")
            if h.startswith("http") and DOM not in h:
                rel = a.get("rel", "")
                if "sponsored" in rel and rel.split() != ["sponsored", "nofollow", "noopener"]:
                    fejl.append(f"{url}: partnerlink skal have rel=\"sponsored nofollow noopener\": {h}")
                if "sponsored" not in rel and "noopener" not in rel:
                    fejl.append(f"{url}: eksternt link uden rel=noopener: {h}")
                if ("/t/t?a=" in h or "adtraction" in h) and "sponsored" not in rel:
                    fejl.append(f"{url}: partnerlink uden sponsored: {h}")
        if "data-tilbud" in html and "Annonceoplysning" not in html:
            fejl.append(f"{url}: tilbud uden annonceoplysning")
        # FAQ-schema skal svare til den synlige FAQ
        synlige_spm = [re.sub(r"<[^>]+>", "", x) for x in re.findall(r"<summary>(.*?)</summary>", html, re.S)]
        schema_spm = []
        for blok in p.jsonld:
            try:
                d = json.loads(blok)
            except json.JSONDecodeError:
                continue
            if d.get("@type") == "FAQPage":
                schema_spm = [q["name"] for q in d["mainEntity"]]
        import html as _h
        if [_h.unescape(x) for x in synlige_spm] != schema_spm:
            fejl.append(f"{url}: FAQ-schema svarer ikke til den synlige FAQ")
        # Sætninger, der går igen på tværs af sider (tabeller, fod og annonce tæller ikke)
        ren = re.sub(r"<table.*?</table>|<footer.*?</footer>|<p class=\"annonce\".*?</p>|<nav.*?</nav>|<aside[^>]*data-fast.*?</aside>|<p class=\"byline\".*?</p>|<div class=\"chips\".*?</div>|<div class=\"vaerktoej\".*?</label></div>|<div class=\"vis-kun\".*?</div>|<p class=\"vd-k\".*?</p>|<div class=\"adr tab-adr\".*?<div class=\"tab-adr-res\"[^>]*></div></div>", " ", brod, flags=re.S)
        ren = re.sub(r"<[^>]+>", " ", ren)
        for st in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", ren)):
            st = st.strip()
            if len(st) > 70:
                SAETNINGER.setdefault(st, set()).add(url)

    for st, u in SAETNINGER.items():
        if len(u) > 1:
            fejl.append(f"Samme sætning på {len(u)} sider ({', '.join(sorted(u))}): »{st[:90]}«")

    # Nødvendige filer
    for f in ("sitemap.xml", "robots.txt", "favicon.svg", ".htaccess", "404.html"):
        if not os.path.exists(os.path.join(ROD, f)):
            fejl.append(f"Mangler fil: {f}")

    # Sitemap-dækning
    smsti = os.path.join(ROD, "sitemap.xml")
    if os.path.exists(smsti):
        with open(smsti, encoding="utf-8") as f:
            sm = f.read()
        noindex_sider = set()
        for s in sider:
            with open(s, encoding="utf-8") as f:
                if 'content="noindex' in f.read(4000):
                    noindex_sider.add(url_af(s))
        for u in kendte:
            if u == "/404.html" or u in noindex_sider:
                continue
            if f"<loc>https://{DOM}{u}</loc>" not in sm:
                advarsler.append(f"{u}: ikke med i sitemap.xml")
        for u in noindex_sider:
            if f"<loc>https://{DOM}{u}</loc>" in sm:
                fejl.append(f"{u}: noindex-side står i sitemap.xml")

    # Prisløfter i titel og beskrivelse skal kunne findes i prisdata.
    # "fra 0 kr./md." opstår, når en kategori ikke har nogen abonnementer —
    # og et forkert prisløfte i søgeresultatet er værre end ingen pris.
    with open(os.path.join(ROD, "data", "_tilbud.json"), encoding="utf-8") as f:
        _ab = json.load(f)
    _gyldige = {a["pris"] for a in _ab if a.get("pris")}
    _gyldige |= {a["intro_pris"] for a in _ab if a.get("intro_pris")}
    _gyldige |= {a["aar1"] for a in _ab}
    _laveste = min(_gyldige) if _gyldige else 0
    for sti_html in sorted(glob.glob(os.path.join(ROD, "**", "index.html"), recursive=True)):
        _h = open(sti_html, encoding="utf-8").read()
        _url = "/" + os.path.relpath(sti_html, ROD).replace("index.html", "")
        _t = re.search(r"<title>(.*?)</title>", _h, re.S)
        _d = re.search(r'name="description" content="(.*?)"', _h, re.S)
        for _felt, _tekst in (("titel", _t.group(1) if _t else ""),
                              ("beskrivelse", _d.group(1) if _d else "")):
            for _tal in re.findall(r"(?<![\d.])(\d{1,3}(?:\.\d{3})+|\d{1,5}) kr", _tekst):
                _n = int(_tal.replace(".", ""))
                if _n == 0:
                    fejl.append(f"{_url}: {_felt} lover 0 kr. — kategorien har "
                                f"ingen abonnementer")
                elif _n < _laveste:
                    fejl.append(f"{_url}: {_felt} lover {_n} kr., men laveste "
                                f"pris i data er {_laveste} kr.")
                elif _n not in _gyldige:
                    fejl.append(f"{_url}: {_felt} nævner {_n} kr., som ikke findes i prisdata")

    # Verificeringsflag
    with open(os.path.join(ROD, "data", "site.json"), encoding="utf-8") as f:
        site = json.load(f)
    if not site.get("data_verificeret"):
        advarsler.append("data_verificeret er false — priser og netværk er ikke kontrolleret")

    # Oversigt
    print(f"\n{'URL':<42}{'Titel':>7}{'Beskr.':>8}{'Ord':>7}")
    print("-" * 64)
    for url, lt, lb, ord_ in sorted(rapport):
        print(f"{url:<42}{lt:>7}{lb:>8}{ord_:>7}")
    print("-" * 64)
    print(f"{len(rapport)} sider, {sum(r[3] for r in rapport):,} ord i alt".replace(",", "."))

    return rapporter()


def rapporter():
    if advarsler:
        print(f"\n{len(advarsler)} advarsler:")
        for a in advarsler:
            print(f"  ! {a}")
    if fejl:
        print(f"\n{len(fejl)} FEJL:")
        for f in fejl:
            print(f"  x {f}")
        sys.exit(1)
    print("\nValidering OK.")
    return 0


if __name__ == "__main__":
    main()
