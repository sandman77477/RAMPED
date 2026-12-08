"""Render Maps-tab snapshots for auto-quoted sites in RAMPED Revenue.

For each site (deal id, lat, lon from its [RAMPED auto-quote] note) this writes two 800x560 JPEGs:
  <deal>-sat.jpg     USGS aerial imagery (public domain) centered on the quoted parcel, with a pin at the address point
  <deal>-parcel.jpg  the same view with TxGIO StratMap land parcel lines and the quoted parcel outlined
and merges an entry into index.json that the page reads.

The page can't load remote images or iframes, so these are published next to the page as supporting files.

Usage: python3 site_maps.py sites.json OUT_DIR [--only 320,321] [--force]
sites.json: {deal_id: {deal, lat, lon, parcel, county, addr, ft, owner, acres, date}}
"""
import io, json, math, os, sys, time, urllib.parse, urllib.request
from PIL import Image, ImageDraw, ImageFont

PARCELS = "https://feature.geographic.texas.gov/arcgis/rest/services/Parcels/stratmap_land_parcels_48_most_recent/MapServer"
IMAGERY = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export"
W, H = 800, 560
UA = {"User-Agent": "ramped-site-maps/1.0"}
R = 6378137.0


def get(url, params, binary=False, tries=3):
    q = url + "?" + urllib.parse.urlencode(params)
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=60) as r:
                b = r.read()
            return b if binary else json.loads(b)
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def merc(lon, lat):
    return R * math.radians(lon), R * math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))


def parcel_rings(lon, lat):
    d = get(PARCELS + "/identify", {"geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "sr": "4326", "layers": "all:0",
                                     "tolerance": "1", "mapExtent": f"{lon - .001},{lat - .001},{lon + .001},{lat + .001}",
                                     "imageDisplay": "400,400,96", "returnGeometry": "true", "f": "json"})
    res = [r for r in d.get("results", []) if (r.get("geometry") or {}).get("rings")]
    if not res:
        return None
    # smallest parcel under the point: the quoted one (stacked condo/common-area records are larger)
    def size(r):
        xs = [p[0] for ring in r["geometry"]["rings"] for p in ring]; ys = [p[1] for ring in r["geometry"]["rings"] for p in ring]
        return (max(xs) - min(xs)) * (max(ys) - min(ys))
    return min(res, key=size)["geometry"]["rings"]


def render(s, out):
    lon, lat = s["lon"], s["lat"]
    rings = parcel_rings(lon, lat) if s.get("parcel") else None
    mr = [[merc(x, y) for x, y in ring] for ring in rings] if rings else []
    px, py = merc(lon, lat)
    if mr:
        xs = [p[0] for r in mr for p in r]; ys = [p[1] for r in mr for p in r]
        x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    else:
        x0 = x1 = px; y0 = y1 = py
    # pad 30%, at least ~180 m across on screen (mercator metres are stretched by 1/cos(lat))
    k = 1 / math.cos(math.radians(lat))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    w = max((x1 - x0) * 1.3, 180 * k); h = max((y1 - y0) * 1.3, 180 * k * H / W)
    if w / h > W / H:
        h = w * H / W
    else:
        w = h * W / H
    bb = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
    bbox = ",".join(f"{v:.2f}" for v in bb)
    common = {"bbox": bbox, "bboxSR": "3857", "imageSR": "3857", "size": f"{W},{H}", "f": "image"}
    sat = Image.open(io.BytesIO(get(IMAGERY, {**common, "format": "jpg"}, binary=True))).convert("RGB").resize((W, H))
    lines = Image.open(io.BytesIO(get(PARCELS + "/export", {**common, "format": "png32", "transparent": "true"}, binary=True))).convert("RGBA").resize((W, H))
    tx = lambda x, y: ((x - bb[0]) / (bb[2] - bb[0]) * W, (bb[3] - y) / (bb[3] - bb[1]) * H)  # noqa: E731
    sc = W / w * k  # px per ground metre

    def pin(img):
        d = ImageDraw.Draw(img)
        x, y = tx(px, py)
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=(255, 255, 255)); d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=(214, 18, 70))

    def scalebar(img):
        d = ImageDraw.Draw(img)
        ft = next(f for f in (50, 100, 200, 250, 500, 1000, 2000, 2500, 5000) if f * .3048 * sc >= 70)
        L = ft * .3048 * sc
        d.rectangle([14, H - 34, 26 + L + 70, H - 12], fill=(255, 255, 255))
        d.line([20, H - 18, 20 + L, H - 18], fill=(0, 0, 0), width=3)
        d.line([20, H - 24, 20, H - 14], fill=(0, 0, 0), width=2); d.line([20 + L, H - 24, 20 + L, H - 14], fill=(0, 0, 0), width=2)
        d.text((26 + L, H - 30), f"{ft:,} ft", fill=(0, 0, 0), font=FONT)

    a = sat.copy(); pin(a); scalebar(a)
    a.save(os.path.join(out, f"{s['deal']}-sat.jpg"), quality=78, optimize=True)

    b = Image.blend(sat, Image.new("RGB", (W, H), (0, 0, 0)), .28).convert("RGBA")
    tint = Image.new("RGBA", (W, H), (0, 0, 0, 0)); td = ImageDraw.Draw(tint)
    for r in mr:
        td.polygon([tx(*p) for p in r], fill=(255, 214, 10, 58))
    b = Image.alpha_composite(b, tint)
    # TxGIO draws parcel lines in thin gold; brighten them so they read on imagery
    la = lines.split()[3].point(lambda v: 255 if v > 40 else 0)
    b = Image.composite(Image.new("RGBA", (W, H), (255, 236, 150, 255)), b, la)
    d = ImageDraw.Draw(b)
    for r in mr:
        pts = [tx(*p) for p in r]
        d.line(pts + [pts[0]], fill=(0, 0, 0, 255), width=7, joint="curve")
        d.line(pts + [pts[0]], fill=(255, 214, 10, 255), width=4, joint="curve")
    b = b.convert("RGB"); pin(b); scalebar(b)
    b.save(os.path.join(out, f"{s['deal']}-parcel.jpg"), quality=78, optimize=True)
    return {"deal": s["deal"], "lat": lat, "lon": lon, "parcel": s.get("parcel"), "county": s.get("county"), "addr": s.get("addr"),
            "ft": s.get("ft"), "owner": s.get("owner"), "acres": s.get("acres"), "date": s.get("date"), "outlined": bool(mr),
            "bbox4326": [round(v, 6) for v in (math.degrees(bb[0] / R), math.degrees(2 * math.atan(math.exp(bb[1] / R)) - math.pi / 2),
                                                math.degrees(bb[2] / R), math.degrees(2 * math.atan(math.exp(bb[3] / R)) - math.pi / 2))]}


try:
    FONT = ImageFont.truetype("DejaVuSans-Bold.ttf", 14)
except OSError:
    FONT = ImageFont.load_default()

if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    only = next((set(int(x) for x in a.split("=", 1)[1].split(",")) for a in sys.argv if a.startswith("--only=")), None)
    force = "--force" in sys.argv
    os.makedirs(out, exist_ok=True)
    ip = os.path.join(out, "index.json")
    index = json.load(open(ip)) if os.path.exists(ip) else {}
    sites = json.load(open(src))
    for k, s in sorted(sites.items(), key=lambda kv: int(kv[0])):
        if only and int(k) not in only:
            continue
        if not force and k in index and os.path.exists(os.path.join(out, f"{k}-parcel.jpg")):
            continue
        try:
            index[k] = render(s, out); print("ok", k, flush=True)
        except Exception as e:
            print("fail", k, e, flush=True)
        json.dump(index, open(ip, "w"), separators=(",", ":"))
