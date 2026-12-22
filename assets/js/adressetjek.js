/* bredbaandoverblik.dk, adressetjek med alle teknologier. Bygget på adressetjekket fra fibernetoverblik.dk.
   1) Hastigheder pr. adresse: Bredbåndskortlægningen, delt op pr. postnummer (/assets/adr/p/)
      med et vejindeks pr. to bogstaver (/assets/adr/v/). Opslaget sker i browseren.
      Profil: [fiber ned, fiber op, kabel ned, kabel op, xDSL ned, mobil ned, mobil op, fast trådløst ned]
   2) Selskaber på adressen (når data-api="1"): adressens id sendes til /api/udbydere.php, som
      spørger Digitaliseringsstyrelsens officielle API, ét opslag pr. valgt adresse. Ingen scraping. */
(function () {
var cache = {};
var instanser = [];
function init(rod) {
  var felt = rod.querySelector(".adr-felt input");
  if (!felt) return;
  var liste = rod.querySelector(".adr-felt ul");
  var tabel = rod.getAttribute("data-mode") === "tabel";
  var res = tabel ? rod.querySelector(".tab-adr-res") : rod.querySelector(".adr-resultat");
  var knap = rod.querySelector(".adr-knap");
  var api = rod.getAttribute("data-api") === "1";
  var valgt = null, aktiv = -1, forslag = [], forslagId = 0, opslagId = 0;

  function hent(url) {
    if (!cache[url]) {
      cache[url] = fetch(url).then(function (r) {
        if (r.status === 404) return null;
        if (!r.ok) { delete cache[url]; throw new Error(r.status); }
        return r.json();
      });
    }
    return cache[url];
  }
  function noegle(s) {
    s = s.toLowerCase().replace(/æ/g, "ae").replace(/ø/g, "oe").replace(/å/g, "aa")
      .replace(/é/g, "e").replace(/ü/g, "u").replace(/ö/g, "oe").replace(/ä/g, "ae").replace(/[^a-z0-9]/g, "");
    return (s.slice(0, 2) + "__").slice(0, 2);
  }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function kr(n) { return String(Math.round(n)).replace(/\B(?=(\d{3})+(?!\d))/g, "."); }
  function naturlig(a, b) { return a.localeCompare(b, "da", { numeric: true }); }
  function navnNoegle(s) { return String(s).toLowerCase().replace(/[^a-z0-9æøå]/g, ""); }

  function vis(items) {
    forslag = items; aktiv = -1;
    if (!items.length) { liste.hidden = true; felt.setAttribute("aria-expanded", "false"); return; }
    liste.removeAttribute("data-hint");
    liste.innerHTML = items.map(function (x, i) { return '<li role="option" id="adr-o' + i + '" data-i="' + i + '">' + x.html + "</li>"; }).join("");
    liste.hidden = false; felt.setAttribute("aria-expanded", "true");
  }
  function vaelgFoerste() {
    if (!forslag.length) return false;
    var ps = {}; forslag.forEach(function (x) { ps[x.p || (valgt && valgt.p)] = 1; });
    if (forslag.length > 1 && Object.keys(ps).length > 1) {
      liste.setAttribute("data-hint", "Vejen findes flere steder. Vælg dit postnummer:");
      liste.hidden = false; felt.focus(); return true;
    }
    vaelg(forslag[0]); return true;
  }
  function marker(i) {
    aktiv = i;
    liste.querySelectorAll("li").forEach(function (li, j) { li.classList.toggle("on", j === i); });
    if (i >= 0) felt.setAttribute("aria-activedescendant", "adr-o" + i); else felt.removeAttribute("aria-activedescendant");
  }
  function besked(html) { res.innerHTML = '<p class="svar-k" style="font-size:15px">' + html + "</p>"; res.hidden = false; }
  function fejl() {
    vis([]);
    besked('Adressedata kunne ikke hentes lige nu. Prøv igen om lidt, eller slå adressen op på ' +
      '<a href="https://tjekditnet.dk/" target="_blank" rel="noopener">tjekditnet.dk</a>.');
  }

  /* Husnummer og evt. etage/dør. Kortlægningen gælder hele opgangen, så etagen bruges kun i visningen. */
  var HUS = /^\s*(\d+)\s?([A-Za-zÆØÅæøå](?![A-Za-zÆØÅæøå]))?/;
  var ETAGE = /^[\s,]*((?:st|kl|\d{1,2})\.?\s*(?:th|tv|mf|\d{1,3})?\.?)(?=[\s,]|$)/i;
  var etage = "", auto = false;
  function husDel(rest) {
    var m = rest.match(HUS);
    if (!m) { etage = ""; return null; }
    var e2 = rest.slice(m[0].length).replace(/\b\d{4}\b.*$/, "").match(ETAGE);
    etage = e2 ? e2[1].replace(/\s+/g, " ").trim() : "";
    return (m[1] + (m[2] || "")).toUpperCase();
  }
  function adrTekst(vej, hus, p, k) { return vej + " " + hus + (etage ? ", " + etage : "") + ", " + p + " " + k; }

  function vejForslag(tekst) {
    var del = tekst.replace(/,.*$/, "").replace(/\s+\d.*$/, "").trim();
    if (del.length < 2) return vis([]);
    var pnr = (tekst.match(/\b(\d{4})\b/) || [])[1];
    var hus = husDel(tekst.replace(/^[^\d]*/, "").length ? tekst.slice(tekst.indexOf(del) + del.length) : "");
    var mit = ++forslagId;
    hent("/assets/adr/v/" + noegle(del) + ".json").then(function (veje) {
      if (mit !== forslagId) return;
      var l = del.toLowerCase(), ud = [];
      (veje || []).forEach(function (v) {
        var navn = v[0].toLowerCase();
        if (navn.indexOf(l) !== 0) return;
        v[1].forEach(function (pk) {
          if (pnr && pk[0] !== pnr) return;
          ud.push({ type: "vej", vej: v[0], p: pk[0], k: pk[1], eksakt: navn === l, html: "<b>" + esc(v[0]) + "</b><span>" + pk[0] + " " + esc(pk[1]) + "</span>" });
        });
      });
      ud.sort(function (a, b) { return (b.eksakt - a.eksakt) || a.vej.length - b.vej.length || naturlig(a.vej, b.vej) || naturlig(a.p, b.p); });
      if (!ud.length) { vis([]); return besked("Jeg fandt ingen vej, der starter med »" + esc(del) + "«. Tjek stavningen, eller skriv vejnavnet uden husnummer."); }
      if (!hus) return vis(ud.slice(0, 8));
      // Husnummer skrevet: vis hele adresser i hvert postnummer, hvor nummeret findes
      var kand = ud.filter(function (x) { return x.eksakt; }); if (!kand.length) kand = ud;
      var lt = tekst.toLowerCase();
      var by = kand.filter(function (x) { return lt.indexOf(x.k.toLowerCase()) > del.length; });
      if (by.length) kand = by;
      kand = kand.slice(0, 8);
      Promise.all(kand.map(function (x) {
        return hent("/assets/adr/p/" + x.p + ".json").then(function (d) {
          var hl = d ? husListe(d, x.vej) : [];
          return hl.filter(function (h) { return h.hus.toUpperCase() === hus; }).concat(
                 hl.filter(function (h) { return h.hus.toUpperCase() !== hus && h.hus.toUpperCase().indexOf(hus) === 0; })).slice(0, 3)
            .map(function (h) { return { type: "hus", vej: x.vej, p: x.p, k: x.k, h: h,
              html: "<b>" + esc(x.vej) + " " + esc(h.hus) + (etage ? ", " + esc(etage) : "") + "</b><span>" + x.p + " " + esc(x.k) + "</span>" }; });
        }).catch(function () { return []; });
      })).then(function (lister) {
        if (mit !== forslagId) return;
        var alle = [].concat.apply([], lister);
        if (auto) { auto = false; if (alle.length) return vaelg(alle[0]); }
        vis(alle.length ? alle.slice(0, 8) : ud.slice(0, 8));
        if (!alle.length) besked("<b>" + esc(del) + " " + esc(hus) + "</b> står ikke i Bredbåndskortlægningen. Vælg vejen på listen, eller slå adressen op på " +
          '<a href="https://tjekditnet.dk/" target="_blank" rel="noopener">tjekditnet.dk</a>.');
      });
    }).catch(fejl);
  }
  function husListe(d, vejnavn) {
    var v = d.v.filter(function (x) { return x[0] === (vejnavn || valgt.vej); })[0];
    if (!v) return [];
    return v[1].split(" ").map(function (h, i) { var j = h.lastIndexOf(":"); return { hus: h.slice(0, j), prof: +h.slice(j + 1), i: i }; });
  }
  function husForslag(tekst) {
    var rest = husDel(tekst.slice(valgt.vej.length)) || "";
    var mit = ++forslagId;
    hent("/assets/adr/p/" + valgt.p + ".json").then(function (d) {
      if (mit !== forslagId) return;
      var hus = husListe(d).sort(function (a, b) { return naturlig(a.hus, b.hus); });
      var lig = hus.filter(function (h) { return h.hus.toUpperCase() === rest; });
      var ud = lig.concat(hus.filter(function (h) { return !rest || (h.hus.toUpperCase() !== rest && h.hus.toUpperCase().indexOf(rest) === 0); })).slice(0, 8).map(function (h) {
        return { type: "hus", h: h, html: "<b>" + esc(valgt.vej) + " " + esc(h.hus) + (etage ? ", " + esc(etage) : "") + "</b><span>" + valgt.p + " " + esc(valgt.k) + "</span>" };
      });
      vis(ud);
      if (!ud.length && rest) {
        besked("<b>" + esc(valgt.vej) + " " + esc(rest) + ", " + valgt.p + "</b> står ikke i Bredbåndskortlægningen. " +
          "Nummeret kan være nyt. Slå adressen op på " +
          '<a href="https://tjekditnet.dk/" target="_blank" rel="noopener">tjekditnet.dk</a>, eller spørg udbyderen.');
      }
    }).catch(fejl);
  }
  function opdater() {
    var t = felt.value;
    if (valgt && t.indexOf(valgt.vej) === 0 && (!/\b\d{4}\b/.test(t) || t.indexOf(valgt.p) >= 0)) return husForslag(t);
    valgt = null; vejForslag(t);
  }
  function faerdig() {
    forslagId++; vis([]);
    rod.querySelector(".adr-felt").classList.add("valgt");
    felt.blur();
    
  }
  /* Mobil: resultatet øverst. Computer: rul kun så langt, at resultatet ses under kortet. */
  function tilResultat() {
    var top = res.getBoundingClientRect().top, h = window.innerHeight, smal = window.innerWidth < 981;
    var maal = smal ? 82 : h * 0.42;
    if (top > maal) window.scrollBy({ top: top - maal, behavior: reduceretBev ? "auto" : "smooth" });
  }
  function vaelg(x) {
    if (!x) return;
    if (x.type === "vej") {
      var skrevet = felt.value.replace(/\b\d{4}\b.*$/, "");
      var hus = husDel(skrevet.replace(/,\s*$/, "").slice(skrevet.toLowerCase().indexOf(x.vej.toLowerCase()) >= 0 ? x.vej.length : skrevet.replace(/\s+\d.*$/, "").length));
      valgt = { vej: x.vej, p: x.p, k: x.k };
      felt.value = x.vej + " " + (hus || ""); felt.focus();
      if (!hus) return husForslag(felt.value);
      hent("/assets/adr/p/" + valgt.p + ".json").then(function (d) {
        var h = husListe(d).filter(function (y) { return y.hus.toUpperCase() === hus; })[0];
        if (h) { felt.value = adrTekst(valgt.vej, h.hus, valgt.p, valgt.k); faerdig(); slaaOp(d.f[h.prof], h, d); }
        else husForslag(felt.value);
      }).catch(fejl);
    } else {
      if (x.vej) valgt = { vej: x.vej, p: x.p, k: x.k };
      felt.value = adrTekst(valgt.vej, x.h.hus, valgt.p, valgt.k);
      faerdig();
      hent("/assets/adr/p/" + valgt.p + ".json").then(function (d) { slaaOp(d.f[x.h.prof], x.h, d); }).catch(fejl);
    }
  }

  function kortAdr(tekst) { return '<p class="svar-a">' + esc(felt.value) + "<i>" + tekst + "</i></p>"; }

  /* Postnummeret i tal, regnet ud fra samme kortlægning */
  function statistik(d) {
    var n = 0, fi = 0, ka = 0, to = 0;
    d.v.forEach(function (v) {
      v[1].split(" ").forEach(function (hs) {
        var f = d.f[+hs.slice(hs.lastIndexOf(":") + 1)];
        n++; if (f[0] > 0) fi++; if (f[2] > 0) ka++;
        if ((f[0] > 0) + (f[2] > 0) + (f[4] > 0) > 1) to++;
      });
    });
    return { n: n, fi: fi, ka: ka, to: to };
  }
  function pct(a, b) { return b ? Math.round(100 * a / b) : 0; }

  var uden = [];
  try { uden = JSON.parse(rod.getAttribute("data-uden") || "[]"); } catch (e) {}
  var reduceretBev = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  var TEKNO = [
    { n: "Fiber", ned: 0, op: 1, t: ["fiber"] }, { n: "Kabel", ned: 2, op: 3, t: ["coax"] },
    { n: "Mobilt bredbånd", ned: 5, op: 6, t: ["5g", "4g"] }, { n: "DSL", ned: 4, op: -1, t: ["dsl"] },
    { n: "Fast trådløst", ned: 7, op: -1, t: [] }];
  function tkNavn(r) { return r.querySelector(".tek").textContent; }

  /* Resultatkortets linjer: højeste hastighed og billigste tilbud pr. teknologi. */
  function tekLinjer(f, r, lev) {
    var maks = 1; TEKNO.forEach(function (k) { maks = Math.max(maks, f[k.ned] || 0, k.op < 0 ? 0 : f[k.op] || 0); });
    var b = function (v) { return Math.max(1, 100 * v / maks).toFixed(1); };
    return TEKNO.map(function (k) {
      var ned = f[k.ned] || 0, op = k.op < 0 ? 0 : f[k.op] || 0;
      if (!ned) return '<li class="tk-r nej"><span class="tk-n"><b>' + k.n + '</b><span>Ikke registreret på adressen</span></span><span class="tk-b"></span><span class="tk-p"></span></li>';
      var o = r ? r.rader.filter(function (x) { return k.t.indexOf(x.getAttribute("data-t")) >= 0; }) : [];
      return '<li class="tk-r"><span class="tk-n"><b>' + k.n + "</b><span>" + (k.n === "Mobilt bredbånd" ? "4G eller 5G, målt udendørs" : k.n === "DSL" ? "Lukkes frem til 2029" : k.n === "Kabel" ? "Via antennestikket" : k.n === "Fiber" ? "Via fiberboks" : "Via antenne på huset") + '</span></span><span class="tk-b">' +
        '<span class="tk-s"><i style="width:' + b(ned) + '%"></i><em class="tal">' + kr(ned) + " ned</em></span>" +
        (op ? '<span class="tk-s op"><i style="width:' + b(op) + '%"></i><em class="tal">' + kr(op) + " op</em></span>" : "") + '</span><span class="tk-p">' +
        (o.length ? "<b>" + kr(+o[0].getAttribute("data-aar")) + " kr.</b><span>første år hos " + esc(o[0].getAttribute("data-udbyder")) + "</span>" : lev && lev[k.t[0]] ? "<b>Ingen pris</b><span>leveres af " + esc(lev[k.t[0]].slice(0, 2).join(" og ")) + (lev[k.t[0]].length > 2 ? " m.fl." : "") + "</span>" : "<b>Ingen tilbud</b><span>i sammenligningen</span>") + "</span></li>";
    }).join("");
  }
  function gange(a, b) { var x = a / b; return x >= 10 ? kr(x) : String(Math.round(x * 10) / 10).replace(".", ","); }
  /* Et kort råd, der kun gengiver forholdet mellem tallene. Det kårer ingen teknologi. */
  function raad(f, r) {
    var fi = f[0], ka = f[2], x = f[4], m = f[5], t = [], bil = {};
    if (r) r.rader.forEach(function (o) { var k = o.getAttribute("data-t"); k = k === "4g" ? "5g" : k; if (!bil[k]) bil[k] = +o.getAttribute("data-aar"); });
    if (fi && ka) {
      if (ka > fi) t.push("<b>Kabel henter " + gange(ka, fi) + " gange så hurtigt som fiber her.</b>" + (f[1] > f[3] && f[3] ? " Til gengæld sender fiber " + gange(f[1], f[3]) + " gange så hurtigt." : ""));
      else if (fi > ka) t.push("<b>Fiber henter " + gange(fi, ka) + " gange så hurtigt som kabel her.</b>" + (f[1] && f[3] ? " Upload er " + gange(f[1], f[3]) + " gange så høj." : ""));
      else t.push("<b>Fiber og kabel henter lige hurtigt her.</b>" + (f[1] > f[3] && f[3] ? " Fiber sender " + gange(f[1], f[3]) + " gange så hurtigt." : ""));
      if (bil.fiber && bil.coax && bil.fiber !== bil.coax) t.push("Det billigste " + (bil.coax < bil.fiber ? "kabeltilbud" : "fibertilbud") + " koster " + kr(Math.abs(bil.fiber - bil.coax)) + " kr. mindre det første år.");
    } else if (fi || ka) {
      var v = fi || ka, n = fi ? "Fiber" : "Kabel";
      t.push("<b>" + n + " er den eneste hurtige forbindelse i væggen her.</b>" + (m ? (v > m ? " Den når " + gange(v, m) + " gange så højt som mobilt bredbånd." : " Mobilt bredbånd står til samme eller højere hastighed udendørs.") : ""));
    } else if (x) t.push("<b>DSL er den eneste forbindelse i væggen her, og kobbernettet lukkes frem til 2029.</b>" + (m > x ? " Mobilt bredbånd står til " + gange(m, x) + " gange så høj hastighed." : ""));
    else t.push("<b>Der er hverken fiber, kabel eller DSL registreret her.</b>" + (f[7] ? " Fast trådløst bredbånd står til " + kr(f[7]) + " Mbit/s, og mobilt bredbånd til " + kr(m) + "." : m ? " Mobilt bredbånd står til " + kr(m) + " Mbit/s udendørs." : ""));
    return t.join(" ");
  }

  /* Gennemgang af udbydere: billigste tilbud hos hver, der passer til en teknologi på adressen. */
  /* Udbydere uden priser i tabellen. Kendes listen for adressen, vises kun dem, der står på den. */
  function udenHer(lev) {
    if (!lev) return uden;
    var n = []; ["fiber", "coax", "dsl"].forEach(function (k) { if (lev[k]) n = n.concat(lev[k].map(navnNoegle)); });
    return uden.filter(function (x) { return n.some(function (y) { return y.indexOf(navnNoegle(x.n)) === 0; }); });
  }
  function udbydere(r, lev) {
    var m = {}, orden = [];
    r.alleRader.forEach(function (x) { var u = x.getAttribute("data-udbyder"); if (!m[u]) { m[u] = { rk: x, n: 0, bedst: null, tek: {} }; orden.push(u); } });
    r.rader.forEach(function (x) { var o = m[x.getAttribute("data-udbyder")]; o.n++; o.tek[tkNavn(x)] = 1; if (!o.bedst) o.bedst = x; });
    orden.sort(function (a, b) {
      var x = m[a].bedst, y = m[b].bedst; if (!x || !y) return (x ? 0 : 1) - (y ? 0 : 1);
      return +x.getAttribute("data-aar") - +y.getAttribute("data-aar") || (+y.getAttribute("data-prov")) - (+x.getAttribute("data-prov"));
    });
    return orden.map(function (u) {
      var o = m[u], lg = o.rk.querySelector(".r-logo img");
      var logo = lg ? '<img src="' + lg.getAttribute("src") + '" alt="' + esc(u) + '" style="height:' + Math.round((+lg.getAttribute("height") || 22) * 0.86) + 'px;width:auto">' : "<b>" + esc(u) + "</b>";
      if (!o.bedst) return '<li class="ud-nej"><span class="ud-ik" aria-hidden="true"></span><span class="ud-l">' + logo + '</span><span class="ud-t">' + (lev ? "Leverer ikke på adressen" : "Sælger ikke noget, jeg kender til, der passer her") + '</span></li>';
      var a = o.bedst.querySelector(".r-knap a"), lnk = a ? a.cloneNode(true) : null;
      if (lnk) lnk.textContent = lnk.classList.contains("knap-alm") ? "Gå til" : "Se tilbud";
      return '<li><span class="ud-ik" aria-hidden="true"></span><span class="ud-l">' + logo + '</span><span class="ud-t"><b>' + kr(+o.bedst.getAttribute("data-aar")) +
        " kr.</b> første år<small>" + Object.keys(o.tek).join(", ") + " · " + o.n + " tilbud</small></span>" + (lnk ? '<span class="ud-k">' + lnk.outerHTML + "</span>" : "") + "</li>";
    }).join("") + udenHer(lev).map(function (x) {
      return '<li class="ud-nej"><span class="ud-ik" aria-hidden="true"></span><span class="ud-l"><b>' + esc(x.n) + '</b></span><span class="ud-t">Viser kun pris efter adresse. <a href="' + esc(x.u) + '" target="_blank" rel="noopener">Slå op hos ' + esc(x.n) + "</a></span></li>";
    }).join("");
  }
  function gennemgaa(boks, n) {
    var li = boks.querySelectorAll(".ud-liste li"), st = boks.querySelector(".ud-status");
    var tekst = n + " udbydere gennemgået";
    if (reduceretBev) { li.forEach(function (x) { x.classList.add("ok"); }); st.textContent = tekst; boks.classList.add("faerdig"); return; }
    li.forEach(function (x, i) { setTimeout(function () { x.classList.add("ok"); }, 260 + i * 170); });
    setTimeout(function () { st.textContent = tekst; boks.classList.add("faerdig"); }, 260 + li.length * 170);
  }

  function resultat(f, h, d, stille, lev) {
    if (!stille) instanser.forEach(function (x) { if (x.felt !== felt) x.modtag(felt.value, valgt, f, h, d, lev); });
    if (tabel) return tabelResultat(f, false, lev);
    var r = window.bboSaetAdr ? window.bboSaetAdr(f, gade(), lev) : null;
    var st = statistik(d);
    var antal = TEKNO.filter(function (k) { return f[k.ned] > 0; }).length;
    var nu = r ? r.rader.length : 0, us = r ? new Set(r.alleRader.map(function (x) { return x.getAttribute("data-udbyder"); })).size + udenHer(lev).length : 0;
    res.innerHTML = '<div class="tk-h"><div><p class="svar-a">' + esc(felt.value) + '</p><p class="svar-t serif">' + antal + " af 5 teknologier kan leveres her</p></div>" +
      '<p class="svar-r">' + raad(f, r) + '</p></div><ul class="tk-l">' + tekLinjer(f, r, lev) + "</ul>" +
      '<p class="nabo">I ' + valgt.p + " " + esc(valgt.k) + " kan " + pct(st.fi, st.n) + " % af " + kr(st.n) + " adresser få fiber, " + pct(st.ka, st.n) + " % kabel, og " + pct(st.to, st.n) + " % har mindst to faste teknologier.</p>" +
      '<p class="svar-k">Mbit/s fra Digitaliseringsstyrelsens Bredbåndskortlægning. ' + (etage ? "Den gælder hele opgangen, så etage og dør ændrer ikke tallene. " : "") + "Prisen er det billigste tilbud med teknologien" + (lev ? " fra en udbyder, der leverer på adressen. 5G og 4G skal udbyderen bekræfte" : ". Udbyderen skal bekræfte, at den leverer til dig") + ".</p>" +
      '<div class="res-knap"><a class="knap" href="#t1">Se de ' + nu + ' tilbud, der passer</a><button type="button" class="knap knap-alm del-knap">Del resultatet</button></div><div class="del-boks" hidden></div>' +
      '<details class="ud-d"' + (window.innerWidth > 980 ? " open" : "") + '><summary class="ud-s">Udbyder for udbyder</summary><div class="ud"><p class="ud-h"><span class="ud-status">Gennemgår ' + us + ' udbydere …</span></p><ol class="ud-liste">' + (r ? udbydere(r, lev) : "") + "</ol></div></details>" +
      (lev ? selskaber(lev) : "");
    res.hidden = false;
    if (!stille) tilResultat();
    if (window.bboVisKommune) window.bboVisKommune(valgt.p);
    res.classList.remove("ny"); void res.offsetWidth; res.classList.add("ny");
    var ub = res.querySelector(".ud"); scanKort(function () { if (ub) gennemgaa(ub, us); });
    try { history.replaceState(null, "", "#adr=" + encodeURIComponent(felt.value)); } catch (e) {}
    res.querySelector(".del-knap").addEventListener("click", function () { del(antal, nu, r && r.rader[0]); });
    visStik(nu, r && r.rader[0]);
  }

  /* Scanningen viser opslaget trin for trin: først teknologierne fra kortlægningen, så udbyderne i tabellen. */
  var scanNr = 0, felt0 = rod.querySelector(".adr-felt");
  var IKON = {
    "Fiber": '<path d="M3 12h5l3-6 4 12 2-6h4"/>', "Kabel": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="2.5"/>',
    "Mobilt bredbånd": '<path d="M5 12a10 10 0 0 1 14 0M8 15.5a6 6 0 0 1 8 0"/><circle cx="12" cy="19" r=".8"/>',
    "DSL": '<rect x="5" y="5" width="14" height="13" rx="2"/><path d="M9 9h6v4h-2v2h-2v-2H9z"/>',
    "Fast trådløst": '<path d="M12 21V9M8 21h8M7 11a6 6 0 0 1 0-8M17 11a6 6 0 0 0 0-8"/><circle cx="12" cy="7" r="1.5"/>' };
  function gade() { return felt.value.replace(/,.*$/, ""); }
  function trin(id, pause, antal, goer, slut) {
    var i = 0;
    (function naeste() {
      if (id !== scanNr) return;
      if (i >= antal) return slut();
      goer(i++); setTimeout(naeste, pause);
    })();
  }
  function logo(x, h) {
    var lg = x.querySelector(".r-logo img"), u = x.getAttribute("data-udbyder");
    return lg ? '<img src="' + lg.getAttribute("src") + '" alt="' + esc(u) + '" style="height:' + Math.round((+lg.getAttribute("height") || 22) * h) + 'px;width:auto">' : "<b>" + esc(u) + "</b>";
  }
  function tabelResultat(f, stille, lev) {
    var sek = rod.closest(".sammenligning") || document.querySelector(".sammenligning"), top5 = !rod.closest(".sammenligning") && document.getElementById("top5");
    var r = window.bboTaelAdr(f, sek, lev), id = ++scanNr, alle = r.alleRader.length, n = r.rader.length;
    var m = {}, ud = [];
    r.alleRader.forEach(function (x) { var u = x.getAttribute("data-udbyder"); if (!m[u]) { m[u] = { rk: x, alle: 0, ok: 0 }; ud.push(m[u]); } m[u].alle++; if (r.rader.indexOf(x) >= 0) m[u].ok++; });
    var antal = TEKNO.filter(function (k) { return f[k.ned] > 0; }).length, b = r.rader[0], a = b && b.querySelector(".r-knap a"), k = a && a.cloneNode(true), prov = b && b.querySelector(".r-knap small");
    if (k && k.classList.contains("knap-alm")) k.textContent = "Gå til " + b.getAttribute("data-udbyder");
    res.innerHTML = '<div class="sc"><div class="sc-h"><b class="sc-t">Scanner ' + esc(gade()) + '</b><span class="sc-n"></span></div><div class="sc-bar"><i></i></div>' +
      '<ul class="sc-tk">' + TEKNO.map(function (t) {
        var v = f[t.ned] || 0;
        return '<li class="' + (v ? "ja" : "nej") + '"><svg viewBox="0 0 24 24" aria-hidden="true">' + IKON[t.n] + "</svg><span>" + t.n.replace("Mobilt bredbånd", "Mobilt") + '</span><b class="tal">' + (v ? kr(v) : "Nej") + "</b><small>" + (v ? "Mbit/s" : "ikke her") + "</small></li>";
      }).join("") + '</ul><div class="sc-rum"><ul class="sc-ud">' + ud.map(function (o) { return '<li class="' + (o.ok ? "ja" : "nej") + '">' + logo(o.rk, 0.72) + "</li>"; }).join("") + "</ul>" +
      '<div class="sc-slut">' + (b ? '<div class="sc-b"><div class="sc-l">' + logo(b, 1) + '</div><div class="sc-m"><span>Billigst af dem, der passer</span><b>' + esc(b.getAttribute("data-navn")) + "</b><small>" + esc(b.querySelector(".tek").textContent) + " · " + kr(+b.getAttribute("data-ned")) + "/" + kr(+b.getAttribute("data-op")) + ' Mbit/s</small></div><div class="sc-p"><b class="tal">' + kr(+b.getAttribute("data-aar")) + ' kr.</b><small>første år</small></div><div class="sc-k">' + (k ? k.outerHTML : "") + (prov ? "<small>" + esc(prov.textContent) + "</small>" : "") + "</div></div>" : '<p class="sc-ingen">Ingen af tilbuddene her passer til ' + (lev ? "adressen og dens udbydere" : "teknologierne på adressen") + '.</p>') +
      '<p class="sc-f">' + (n ? '<a href="#' + sek.id + '">Se de ' + n + " tilbud</a>" : "") + '<a href="/#adr=' + encodeURIComponent(felt.value) + '">Se hele adressen</a>' + (n ? "<span>" + (lev ? "Fiber, kabel og DSL er tjekket hos Digitaliseringsstyrelsen. 5G og 4G skal udbyderen bekræfte." : "Udbyderen skal bekræfte, at den kan levere.") + "</span>" : "") + '</p></div></div></div>';
    res.hidden = false;
    var sc = res.firstChild, tk = sc.querySelectorAll(".sc-tk li"), ul = sc.querySelectorAll(".sc-ud li"), stang = sc.querySelector(".sc-bar i"), t1 = sc.querySelector(".sc-t"), t2 = sc.querySelector(".sc-n");
    var alt = tk.length + ul.length, talt = 0, flade = top5 || sek.querySelector(".tilbud");
    function slut() {
      t1.textContent = antal + " af 5 teknologier på " + gade(); t2.textContent = n + " af " + alle + " tilbud passer";
      stang.style.width = "100%"; sc.classList.add("faerdig"); felt0.classList.remove("scanner"); res.removeAttribute("aria-busy");
      flade.classList.remove("scannes");
      if (stille) return;
      window.bboSaetAdr(f, gade(), lev);
      flade.classList.remove("scannet"); void flade.offsetWidth; flade.classList.add("scannet");
    }
    /* Rul, så hele scanningen kan ses, men lad adressefeltet blive på skærmen. */
    if (!stille) {
      var bund = res.getBoundingClientRect().bottom - window.innerHeight + 16, op = felt0.getBoundingClientRect().top - 84;
      if (bund > 0 && op > 0) window.scrollBy({ top: Math.min(bund, op), behavior: reduceretBev ? "auto" : "smooth" });
    }
    if (stille || reduceretBev) { tk.forEach(function (x) { x.classList.add("ok"); }); return slut(); }
    felt0.classList.add("scanner"); flade.classList.add("scannes"); res.setAttribute("aria-busy", "true");
    t2.textContent = "Slår op i Bredbåndskortlægningen";
    trin(id, 210, tk.length, function (i) {
      if (i) tk[i - 1].classList.remove("nu"); tk[i].classList.add("ok", "nu"); stang.style.width = 100 * (i + 1) / alt + "%";
    }, function () {
      tk[tk.length - 1].classList.remove("nu"); sc.classList.add("trin2");
      trin(id, Math.min(110, 1500 / ul.length), ul.length, function (i) {
        talt += ud[i].alle; ul[i].classList.add("ok"); stang.style.width = 100 * (tk.length + i + 1) / alt + "%";
        t2.textContent = talt + " af " + alle + " tilbud tjekket";
      }, function () { setTimeout(function () { if (id === scanNr) slut(); }, 350); });
    });
  }
  if (tabel) document.addEventListener("bbo-adr", function (ev) {
    if (!ev.detail) { scanNr++; res.hidden = true; felt0.classList.remove("valgt", "scanner"); }
  });
  /* Forsiden: resultatkortets linjer tændes én ad gangen, og søjlerne vokser frem. */
  function scanKort(faerdig) {
    var id = ++scanNr, rk = res.querySelectorAll(".tk-r"), t = res.querySelector(".svar-t"), tekst = t.textContent;
    if (reduceretBev) return faerdig();
    res.classList.add("scan"); felt0.classList.add("scanner"); res.setAttribute("aria-busy", "true"); t.textContent = "Scanner adressen";
    setTimeout(function () {
      trin(id, 300, rk.length, function (i) { if (i) rk[i - 1].classList.remove("nu"); rk[i].classList.add("ok", "nu"); }, function () {
        rk[rk.length - 1].classList.remove("nu"); res.classList.remove("scan"); felt0.classList.remove("scanner"); res.removeAttribute("aria-busy"); t.textContent = tekst; faerdig();
      });
    }, 350);
  }
  instanser.push({
    felt: felt,
    modtag: function (tekst, v, f, h, d, lev) {
      felt.value = tekst; valgt = v; vis([]);
      rod.querySelector(".adr-felt").classList.add("valgt");
      opslagId++;
      if (tabel) tabelResultat(f, true, lev); else resultat(f, h, d, true, lev);
    }
  });

  /* Del resultatet: adressen står efter # og sendes derfor ikke til serveren. */
  function del(antal, n, b) {
    var url = location.origin + "/#adr=" + encodeURIComponent(felt.value);
    var titel = antal + " slags bredbånd kan leveres på " + felt.value.replace(/,.*$/, "");
    var tekst = titel + ". " + n + " tilbud passer" + (b ? ", billigst " + b.getAttribute("data-udbyder") + " med " + kr(+b.getAttribute("data-aar")) + " kr. første år" : "") + ".";
    if (navigator.share && window.matchMedia("(pointer:coarse)").matches) {
      navigator.share({ title: titel, text: tekst, url: url }).catch(function () {});
      return;
    }
    var boks = res.querySelector(".del-boks");
    boks.innerHTML = '<p class="del-h">Del opslaget</p><div class="del-lnk"><input type="text" readonly value="' + esc(url) + '" aria-label="Link til opslaget"><button type="button" class="knap del-kop">Kopiér</button></div>' +
      '<div class="del-k"><a href="sms:?&body=' + encodeURIComponent(tekst + " " + url) + '">SMS</a><a href="mailto:?subject=' + encodeURIComponent(titel) + "&body=" + encodeURIComponent(tekst + "\n\n" + url) + '">Mail</a></div>' +
      '<div class="del-prev"><b>' + esc(titel) + "</b><span>" + esc(tekst) + " · bredbaandoverblik.dk</span></div>" +
      '<p class="svar-k">Den, der åbner linket, ser samme opslag. Adressen står efter # og når derfor aldrig serveren.</p>';
    boks.hidden = false;
    boks.querySelector(".del-kop").addEventListener("click", function () {
      var i = boks.querySelector("input"), k = this;
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).catch(function () { i.select(); document.execCommand("copy"); })
        .then(function () { k.textContent = "Kopieret ✓"; });
    });
  }

  var stik = null;
  function visStik(n, b) {
    if (tabel) return;
    if (!stik) {
      stik = document.createElement("div"); stik.className = "stik";
      document.body.appendChild(stik); document.body.classList.add("har-stik");
      // Bjælken vises kun, når resultatkortet og tabellen er ude af syne
      if ("IntersectionObserver" in window) {
        var synlige = new Set();
        var io = new IntersectionObserver(function (es) {
          es.forEach(function (x) { if (x.isIntersecting) synlige.add(x.target); else synlige.delete(x.target); });
          stik.classList.toggle("skjul", synlige.size > 0);
        });
        io.observe(res);
        var t = document.getElementById("t1"); if (t) io.observe(t);
      }
    }
    stik.innerHTML = "<span>" + (b ? "Billigst her: <b>" + esc(b.getAttribute("data-udbyder")) + "</b> " + kr(+b.getAttribute("data-aar")) + " kr." : "Ingen tilbud passer") + "</span><a href=\"#t1\">Se " + n + "</a>";
    stik.classList.add("on");
  }

/* Udbydere, der leverer på adressen, pr. teknologi. Ét opslag pr. valgt adresse. Fejler det, vises resultatet uden. */
  function uuid(x) {
    if (x.length !== 22) return x.length === 32 ? x.replace(/^(.{8})(.{4})(.{4})(.{4})(.{12})$/, "$1-$2-$3-$4-$5") : null;
    var b = atob(x.replace(/-/g, "+").replace(/_/g, "/") + "=="), t = "";
    for (var i = 0; i < 16; i++) t += ("0" + b.charCodeAt(i).toString(16)).slice(-2) + (i === 3 || i === 5 || i === 7 || i === 9 ? "-" : "");
    return t;
  }
  function hentLev(v, h) {
    var opslag = hent("/assets/adr/i/" + v.p + ".json").then(function (ids) {
      var id = uuid(((ids && ids[v.vej]) || "").split(" ")[h.i] || "");
      if (!id) throw new Error("id");
      return fetch("/api/udbydere.php", { method: "POST", body: new URLSearchParams({ id: id }) });   // POST, så adressens id ikke havner i serverens log
    }).then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }).then(function (d) {
      var lev = {}, n = 0;
      Object.keys(d.pr_teknologi || {}).forEach(function (t) {
        var k = /fiber/i.test(t) ? "fiber" : /kabel|coax/i.test(t) ? "coax" : /dsl/i.test(t) ? "dsl" : null;
        if (k && d.pr_teknologi[t].length) { var set = {}; lev[k] = d.pr_teknologi[t].filter(function (x) { x = navnNoegle(x); return set[x] ? false : (set[x] = true); }); n++; }   // samme navn kan stå med to stavemåder
      });
      if (n && d.mobil) lev._mobil = d.mobil;
      return n ? lev : null;
    });
    return Promise.race([opslag, new Promise(function (ok) { setTimeout(function () { ok(null); }, 8000); })]).catch(function () { return null; });
  }
  function slaaOp(f, h, d) {
    if (!api) return resultat(f, h, d, false, null);
    var id = ++opslagId, v = valgt, ring = rod.querySelector(".adr-felt");
    ring.classList.add("scanner");
    hentLev(v, h).then(function (lev) { if (id !== opslagId) return; ring.classList.remove("scanner"); resultat(f, h, d, false, lev); });
  }
  function selskaber(lev) {
    var alle = {}, faste = ["fiber", "coax", "dsl"].filter(function (k) { return lev[k]; }), NET = { "tdc": "TDC NET", "3": "3", "telia-telenor": "Telia og Telenor" };
    var net = Object.keys(lev._mobil || {}).sort(function (a, b) { return lev._mobil[b] - lev._mobil[a]; });
    faste.forEach(function (k) { lev[k].forEach(function (n) { alle[navnNoegle(n)] = 1; }); });
    return '<div class="adr-selsk"><p><b>' + Object.keys(alle).length + " udbydere leverer fiber, kabel eller DSL på adressen</b></p>" +
      [["fiber", "Fiber"], ["coax", "Kabel"], ["dsl", "DSL"]].filter(function (x) { return lev[x[0]]; }).map(function (x) {
        return '<p class="sel-t">' + x[1] + '</p><ul class="adr-sel">' + lev[x[0]].map(function (n) {
          var a = navnNoegle(n), med = Array.prototype.some.call(document.querySelectorAll('tr[data-tilbud][data-t="' + x[0] + '"]'), function (r) { var u = navnNoegle(r.getAttribute("data-udbyder")); return a.indexOf(u) === 0 || u.indexOf(a) === 0; });
          return "<li" + (med ? ' class="med"' : "") + ">" + esc(n) + "</li>";
        }).join("") + "</ul>";
      }).join("") + (net.length ? '<p class="sel-t">Mobilnettene, målt udendørs</p><ul class="adr-sel">' + net.map(function (k) { return "<li>" + esc(NET[k] || k) + ": " + kr(lev._mobil[k]) + " Mbit/s</li>"; }).join("") + "</ul>" : "") +
      '<p class="lille">Kilde: Digitaliseringsstyrelsen, tjekditnet.dk. De blå har jeg priser fra.</p></div>';
  }

  /* Skrivemaskine i feltet, så det er tydeligt, hvad man skal gøre */
  var eks = [];
  try { eks = JSON.parse(felt.getAttribute("data-eksempler")); } catch (e) {}
  var stop = false;
  function skriv(i, pos, slet) {
    if (stop || felt.value) return;
    var t = eks[i % eks.length];
    if (!slet) {
      felt.setAttribute("placeholder", t.slice(0, pos + 1));
      if (pos + 1 < t.length) return setTimeout(function () { skriv(i, pos + 1, false); }, 60);
      return setTimeout(function () { skriv(i, t.length, true); }, 1600);
    }
    felt.setAttribute("placeholder", t.slice(0, pos - 1));
    if (pos - 1 > 0) return setTimeout(function () { skriv(i, pos - 1, true); }, 25);
    setTimeout(function () { skriv(i + 1, 0, false); }, 300);
  }
  var reduceret = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!tabel && eks.length && !reduceret) setTimeout(function () { skriv(0, 0, false); }, 700);
  felt.addEventListener("focus", function () { stop = true; felt.setAttribute("placeholder", "Fx Vindegade 57, 5000 Odense"); });

  felt.addEventListener("input", function () { rod.querySelector(".adr-felt").classList.remove("valgt"); opdater(); });
  felt.addEventListener("keydown", function (e) {
    if (liste.hidden) { if (e.key === "Enter") { e.preventDefault(); opdater(); } return; }
    if (e.key === "ArrowDown") { e.preventDefault(); marker(Math.min(aktiv + 1, forslag.length - 1)); }
    else if (e.key === "ArrowUp") { e.preventDefault(); marker(Math.max(aktiv - 1, 0)); }
    else if (e.key === "Enter") { e.preventDefault(); if (aktiv >= 0) vaelg(forslag[aktiv]); else vaelgFoerste(); }
    else if (e.key === "Escape") vis([]);
  });
  liste.addEventListener("mousedown", function (e) { var li = e.target.closest("li"); if (!li) return; e.preventDefault(); vaelg(forslag[+li.getAttribute("data-i")]); });
  knap.addEventListener("click", function () { if (aktiv >= 0) return vaelg(forslag[aktiv]); if (vaelgFoerste()) return; felt.focus(); opdater(); });
  document.addEventListener("click", function (e) { if (!rod.querySelector(".adr-felt").contains(e.target)) vis([]); });
  function fraLink() {
    if (!/^#adr=/.test(location.hash)) return;
    try {
      var t = decodeURIComponent(location.hash.slice(5));
      if (t === felt.value && rod.querySelector(".adr-felt").classList.contains("valgt")) return;
      felt.value = t; auto = true; stop = true; valgt = null; vejForslag(t);
    } catch (e) {}
  }
  if (!tabel) { fraLink(); window.addEventListener("hashchange", fraLink); }
}
document.querySelectorAll(".adr").forEach(init);
})();
