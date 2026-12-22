"""Kommunegrænser til Danmarkskortet på forsiden.

Kilde: DAGI-kommunegrænser fra Geodatastyrelsen (nu Klimadatastyrelsen), frie geodata,
hentet som GeoJSON fra github.com/ok-dk/dagi. Forenkler grænserne og projicerer dem til
et koordinatsystem på 1000 x 1100, med Bornholm i en boks øverst til højre.

    python3 _build/adressedata/4_kommunekort.py kommuner.geojson data/kommunekort.json
"""
import json, math, sys

ALIAS = {"Brønderslev-Dronninglund": "Brønderslev", "Århus": "Aarhus", "Vesthimmerland": "Vesthimmerlands"}
LON0, LAT1, KX = 8.0, 57.8, math.cos(math.radians(56))
SC = 205.0  # pixels pr. breddegrad
TOL = 0.9   # forenkling i pixels


def proj(lon, lat, bh):
    if bh:
        return 830 + (lon - 14.68) * KX * SC, 70 + (55.30 - lat) * SC
    return 20 + (lon - LON0) * KX * SC, 20 + (LAT1 - lat) * SC


def dp(pts, tol):
    if len(pts) < 3:
        return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    n = math.hypot(dx, dy) or 1e-9
    i, m = 0, -1
    for k in range(1, len(pts) - 1):
        d = abs(dy * pts[k][0] - dx * pts[k][1] + x2 * y1 - y2 * x1) / n
        if d > m:
            i, m = k, d
    if m > tol:
        return dp(pts[:i + 1], tol)[:-1] + dp(pts[i:], tol)
    return [pts[0], pts[-1]]


def main(src, ud):
    geo = json.load(open(src, encoding="utf-8"))
    out = {}
    for ft in geo["features"]:
        n = ft["properties"]["label_dk"]
        n = ALIAS.get(n, n)
        if n == "Christiansø":
            continue
        bh = n == "Bornholm"
        g = ft["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            ring = [proj(q[0], q[1], bh) for q in poly[0]]
            j = max(range(len(ring)), key=lambda k: math.hypot(ring[k][0] - ring[0][0], ring[k][1] - ring[0][1]))
            ring = dp(ring[:j + 1], TOL)[:-1] + dp(ring[j:], TOL)
            if len(ring) < 4:
                continue
            xs = [p[0] for p in ring]; ys = [p[1] for p in ring]
            if (max(xs) - min(xs)) * (max(ys) - min(ys)) < 4:
                continue
            d = "M" + "L".join(f"{x:.0f} {y:.0f}" for x, y in ring) + "Z"
            out.setdefault(n, []).append(d)
    json.dump({"kilde": "DAGI, Geodatastyrelsen (nu Klimadatastyrelsen), via github.com/ok-dk/dagi",
               "viewBox": "0 0 1000 720", "kommuner": {k: "".join(v) for k, v in sorted(out.items())}},
              open(ud, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(len(out), "kommuner")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
