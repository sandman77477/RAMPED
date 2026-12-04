#!/usr/bin/env python3
"""
RAMPED site quote: street address -> TxGIO parcel -> exterior property-line length -> rough quote.

    python3 quote-engine/site_quote.py "13945 Murphy Rd, Stafford, TX 77477"
    python3 quote-engine/site_quote.py --rate 90 "addr 1" "addr 2" ...

Prints one JSON object per address (a JSON list when several are given). No third-party packages.

Sources (all free, no key):
  - U.S. Census geocoder (geocoding.geo.census.gov): normalizes the address and gives an approximate point.
  - TxGIO StratMap Address Points (feature.geographic.texas.gov): the address's real location.
  - TxGIO StratMap Land Parcels, most recent (feature.geographic.texas.gov): the parcel polygon and appraisal data.

The parcel layer refuses `query`, so parcels are read with the map service's `identify` operation.

Status values:
  ok            - one parcel matched the address; quote is ready to attach.
  needs_review  - a parcel was found but something is off (see `review_reasons`); do not auto-quote.
  not_found     - no parcel could be tied to the address.
  bad_address   - no street number / street could be read (e.g. "Sealy, Texas").
"""
import json
import math
import re
import sys
import urllib.parse
import urllib.request

RATE_PER_FT = 90.0  # conservative rate per linear foot
TXGIO = "https://feature.geographic.texas.gov/arcgis/rest/services"
PARCELS = TXGIO + "/Parcels/stratmap_land_parcels_48_most_recent/MapServer"
ADDR_POINTS = TXGIO + "/Address_Points/stratmap_address_points_48_most_recent/MapServer/0/query"
CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
UA = {"User-Agent": "ramped-site-quote/1.0"}

# Review thresholds: big or odd parcels get a human look before a quote is attached.
MAX_AUTO_FT = 15000          # ~2.8 miles of property line
MAX_AUTO_ACRES = 150
PUBLIC_OWNER = re.compile(r"\b(state of texas|county|city of|txdot|united states|school district|isd)\b", re.I)
ROW = re.compile(r"\b(row|right[- ]of[- ]way)\b", re.I)
SUFFIXES = {"rd", "road", "st", "street", "dr", "drive", "ave", "avenue", "blvd", "boulevard", "ln", "lane", "hwy",
            "highway", "pkwy", "parkway", "fwy", "freeway", "ct", "court", "cir", "circle", "way", "trl", "trail",
            "loop", "pl", "place", "expy", "expressway"}
DIRS = {"n", "s", "e", "w", "ne", "nw", "se", "sw", "north", "south", "east", "west"}


def get_json(url, params, timeout=40):
    q = urllib.parse.urlencode(params)
    req = urllib.request.Request(url + "?" + q, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict) and data.get("error"):
        raise RuntimeError(f"{url}: {data['error'].get('message')}")
    return data


def sql(s):
    return "'" + str(s).replace("'", "''") + "'"


def parse_address(addr):
    """Pull house number, street words, city and ZIP out of a free-form address."""
    a = re.sub(r"\s+", " ", str(addr or "")).strip()
    a = re.sub(r",?\s*(usa|united states)\.?$", "", a, flags=re.I)
    a = re.sub(r"\b(ste|suite|unit|bldg|building|#)\s*[\w-]+", "", a, flags=re.I)
    m = re.match(r"^(\d+[A-Za-z]?)(?:-\d+)?\s+([^,]+)", a)
    zipm = re.search(r"\b(7[5-9]\d{3})(?:-\d{4})?\b", a)
    if not m:
        return None
    parts = [p.strip() for p in a.split(",")]
    city = parts[1] if len(parts) > 1 else ""
    return {"number": m.group(1).upper(), "street": m.group(2).strip(), "city": city, "zip": zipm.group(1) if zipm else ""}


def street_core(street):
    """'N Murphy Rd' -> 'MURPHY'; 'FM 1092 Rd' -> '1092'; 'Cash Rd' -> 'CASH'."""
    w = [x for x in re.split(r"[\s.]+", street.lower()) if x]
    while w and w[0] in DIRS:
        w = w[1:]
    while len(w) > 1 and (w[-1] in SUFFIXES or w[-1] in DIRS):
        w = w[:-1]
    if len(w) > 1 and w[0] in {"fm", "rm", "sh", "us", "hwy", "highway", "state", "farm", "county", "cr", "ih", "i"}:
        w = [x for x in w if x not in {"fm", "rm", "sh", "us", "hwy", "highway", "state", "farm", "to", "market", "county", "road", "cr", "ih", "i"}]
    return " ".join(w).upper()


def census(addr):
    try:
        d = get_json(CENSUS, {"address": addr, "benchmark": "Public_AR_Current", "format": "json"})
    except Exception as e:  # geocoder hiccups are not fatal; TxGIO address points can still match
        return None, f"census geocoder failed: {e}"
    ms = d.get("result", {}).get("addressMatches", [])
    if not ms:
        return None, "census geocoder found no match"
    m = ms[0]
    c = m["addressComponents"]
    return {"lon": m["coordinates"]["x"], "lat": m["coordinates"]["y"], "street_name": (c.get("streetName") or "").upper(),
            "zip": c.get("zip") or "", "city": c.get("city") or "", "matched": m.get("matchedAddress")}, None


def haversine_m(lat1, lon1, lat2, lon2):
    r = 6371008.8
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    return 2 * r * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def vincenty_m(lat1, lon1, lat2, lon2):
    """Ellipsoidal (WGS84) distance in meters; falls back to haversine if it fails to converge."""
    a, f = 6378137.0, 1 / 298.257223563
    b = (1 - f) * a
    L = math.radians(lon2 - lon1)
    U1 = math.atan((1 - f) * math.tan(math.radians(lat1)))
    U2 = math.atan((1 - f) * math.tan(math.radians(lat2)))
    sU1, cU1, sU2, cU2 = math.sin(U1), math.cos(U1), math.sin(U2), math.cos(U2)
    lam = L
    for _ in range(200):
        sl, cl = math.sin(lam), math.cos(lam)
        ss = math.hypot(cU2 * sl, cU1 * sU2 - sU1 * cU2 * cl)
        if ss == 0:
            return 0.0
        cs = sU1 * sU2 + cU1 * cU2 * cl
        sig = math.atan2(ss, cs)
        sa = cU1 * cU2 * sl / ss
        c2a = 1 - sa * sa
        c2sm = cs - 2 * sU1 * sU2 / c2a if c2a else 0.0
        C = f / 16 * c2a * (4 + f * (4 - 3 * c2a))
        prev = lam
        lam = L + (1 - C) * f * sa * (sig + C * ss * (c2sm + C * cs * (-1 + 2 * c2sm * c2sm)))
        if abs(lam - prev) < 1e-12:
            break
    else:
        return haversine_m(lat1, lon1, lat2, lon2)
    u2 = c2a * (a * a - b * b) / (b * b)
    A = 1 + u2 / 16384 * (4096 + u2 * (-768 + u2 * (320 - 175 * u2)))
    B = u2 / 1024 * (256 + u2 * (-128 + u2 * (74 - 47 * u2)))
    ds = B * ss * (c2sm + B / 4 * (cs * (-1 + 2 * c2sm * c2sm) - B / 6 * c2sm * (-3 + 4 * ss * ss) * (-3 + 4 * c2sm * c2sm)))
    return b * A * (sig - ds)


def exterior_feet(rings):
    """Length of the parcel's outside edge: exterior rings only (Esri exterior rings are clockwise), holes excluded."""
    def signed(r):
        return sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(r, r[1:]))
    ext = [r for r in rings if signed(r) < 0] or rings
    meters = sum(vincenty_m(p[1], p[0], q[1], q[0]) for r in ext for p, q in zip(r, r[1:]))
    return meters / 0.3048, len(ext)


def area_acres(rings):
    """Planar area of exterior rings minus holes, on a local equirectangular projection (accurate for parcel-sized shapes)."""
    pts = [pt for r in rings for pt in r]
    if not pts:
        return 0.0
    lat0 = math.radians(sum(pt[1] for pt in pts) / len(pts))
    kx, ky = 111320.0 * math.cos(lat0), 110574.0
    total = 0.0
    for r in rings:
        xy = [(x * kx, y * ky) for x, y in r]
        total += sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in zip(xy, xy[1:])) / 2.0
    return abs(total) / 4046.8564224


def find_address_point(p, cz):
    """TxGIO StratMap address point for the exact house number + street, nearest the Census point when several."""
    names = [n for n in {cz and cz.get("street_name"), street_core(p["street"])} if n]
    zips = [z for z in {p["zip"], cz and cz.get("zip")} if z]
    tried = []
    for name in names:
        for z in zips + [None]:
            where = f"add_number={sql(p['number'])} AND UPPER(st_name)={sql(name)}" + (f" AND post_code={sql(z)}" if z else "")
            tried.append(where)
            d = get_json(ADDR_POINTS, {"where": where, "outFields": "full_addr,post_comm,post_code,county", "returnGeometry": "true",
                                       "outSR": "4326", "resultRecordCount": "25", "f": "json"})
            feats = d.get("features", [])
            if not feats:
                continue
            if cz:
                feats.sort(key=lambda f: haversine_m(cz["lat"], cz["lon"], f["geometry"]["y"], f["geometry"]["x"]))
                if z is None and haversine_m(cz["lat"], cz["lon"], feats[0]["geometry"]["y"], feats[0]["geometry"]["x"]) > 3000:
                    continue  # same number + street in another town
            elif z is None:
                # no geocode to check against: a ZIP-less match could be the same street in another town,
                # so keep it only when exactly one point matches and it is in the address's own city
                town = re.sub(r"[^a-z]", "", (p.get("city") or "").lower())
                if len(feats) > 1 or not town or re.sub(r"[^a-z]", "", str(feats[0]["attributes"].get("post_comm") or "").lower()) != town:
                    continue
            f = feats[0]
            return {"lon": f["geometry"]["x"], "lat": f["geometry"]["y"], "full_addr": f["attributes"].get("full_addr"),
                    "city": f["attributes"].get("post_comm"), "zip": f["attributes"].get("post_code"), "county": f["attributes"].get("county")}
    return None


def identify_parcels(lon, lat, tol_px=1, half_deg=0.001):
    d = get_json(PARCELS + "/identify", {
        "geometry": f"{lon},{lat}", "geometryType": "esriGeometryPoint", "sr": "4326", "layers": "all:0",
        "tolerance": str(tol_px), "mapExtent": f"{lon - half_deg},{lat - half_deg},{lon + half_deg},{lat + half_deg}",
        "imageDisplay": "400,400,96", "returnGeometry": "true", "f": "json"})
    return d.get("results", [])


def clean(v):
    return None if v in (None, "", "Null") else v


def situs_matches(attrs, p):
    num = str(clean(attrs.get("SITUS_NUM")) or "").upper()
    st = (clean(attrs.get("SITUS_ST_1")) or clean(attrs.get("SITUS_STRE")) or "").upper()
    core = street_core(p["street"])
    if num == p["number"] and bool(core) and (core in st or st in core):
        return True
    # Many appraisal districts leave SITUS_NUM / SITUS_ST_1 blank and only fill the one-line SITUS_ADDR
    # ("205 RABBIT HILL RD, GEORGETOWN, TX 78626"), so also accept it when it starts with the same street
    # number and contains the same street name (spaces and hyphens ignored: "BEARCAT" = "Bear Cat").
    addr = str(clean(attrs.get("SITUS_ADDR")) or "").upper()
    toks = re.findall(r"[A-Z0-9]+", addr)
    squash = lambda s: re.sub(r"[^A-Z0-9]", "", s.upper())
    return bool(core) and bool(toks) and toks[0] == p["number"].upper() and squash(core) in squash(" ".join(toks[1:]))


def quote(address, rate=RATE_PER_FT):
    out = {"input": address, "rate_per_ft": rate}
    p = parse_address(address)
    if not p:
        out.update(status="bad_address", review_reasons=["No street number and street in this address, so no single parcel can be found."])
        return out
    out["parsed"] = p
    cz, cz_err = census(address)
    out["geocode"] = cz or {"error": cz_err}
    reasons = []
    ap = find_address_point(p, cz)
    if ap:
        out["address_point"] = ap
        results = identify_parcels(ap["lon"], ap["lat"], tol_px=1, half_deg=0.001)
        how = "TxGIO address point inside the parcel"
        hit = [r for r in results if situs_matches(r["attributes"], p)]
        if not hit:
            # the point can sit in a road right-of-way or easement strip; look next door for the parcel carrying this address
            near = [r for r in identify_parcels(ap["lon"], ap["lat"], tol_px=50, half_deg=0.0015) if situs_matches(r["attributes"], p)]
            if near:
                results, how = near, "TxGIO address point, neighbouring parcel with the same site address"
    elif cz:
        results = identify_parcels(cz["lon"], cz["lat"], tol_px=60, half_deg=0.002)
        how = "Census geocode, nearest parcel with the same site address"
        results = [r for r in results if situs_matches(r["attributes"], p)]
        if not results:
            out.update(status="not_found", review_reasons=["TxGIO has no address point for this address and no nearby parcel lists it as its site address."])
            return out
    else:
        out.update(status="not_found", review_reasons=["Neither TxGIO nor the Census geocoder could place this address."])
        return out

    def rank(r):
        a = r["attributes"]
        public = bool(PUBLIC_OWNER.search(a.get("OWNER_NAME") or "")) and bool(ROW.search(a.get("LEGAL_DESC") or ""))
        return (0 if situs_matches(a, p) else 1, 1 if public else 0)
    results = [r for r in results if r.get("geometry", {}).get("rings")]
    if not results:
        out.update(status="not_found", review_reasons=["No parcel polygon at the address location."])
        return out
    results.sort(key=rank)
    best = results[0]
    a = best["attributes"]
    ft, n_ext = exterior_feet(best["geometry"]["rings"])
    acres = area_acres(best["geometry"]["rings"]) or None
    parcel = {
        "prop_id": clean(a.get("PROP_ID")), "geo_id": clean(a.get("GEO_ID")), "owner": clean(a.get("OWNER_NAME")),
        "situs": clean(a.get("SITUS_ADDR")), "county": clean(a.get("COUNTY")), "source": clean(a.get("SOURCE")),
        "tax_year": clean(a.get("TAX_YEAR")), "acres": round(acres, 3) if acres else None,
        "legal_desc": clean(a.get("LEGAL_DESC")), "exterior_rings": n_ext,
    }
    if not situs_matches(a, p):
        reasons.append(f"The parcel's recorded site address ({parcel['situs'] or 'blank'}) does not show street number {p['number']}.")
    if PUBLIC_OWNER.search(parcel["owner"] or ""):
        reasons.append(f"Parcel owner is a public entity ({parcel['owner']}).")
    if ft > MAX_AUTO_FT or (acres or 0) > MAX_AUTO_ACRES:
        reasons.append(f"Very large parcel ({round(ft):,} ft, {acres or '?'} acres); the fenced yard is probably smaller than the whole property.")
    if n_ext > 1:
        reasons.append(f"The parcel has {n_ext} separate pieces; their outside edges were added together.")
    if len({r['attributes'].get('PROP_ID') for r in results}) > 1 and ap:
        reasons.append("More than one parcel sits at the address point (stacked or overlapping records).")
    linear_ft = int(round(ft))
    lat = ap["lat"] if ap else cz["lat"]
    lon = ap["lon"] if ap else cz["lon"]
    out.update(
        status="ok" if not [r for r in reasons if not r.startswith("The parcel has")] else "needs_review",
        method=how, parcel=parcel, linear_ft=linear_ft, quote_usd=round(linear_ft * rate, 2),
        location={"lat": round(lat, 6), "lon": round(lon, 6), "map": f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"},
        review_reasons=reasons,
    )
    return out


def main(argv):
    rate = RATE_PER_FT
    args = list(argv)
    if args[:1] == ["--rate"]:
        rate = float(args[1])
        args = args[2:]
    if not args:
        print(__doc__)
        return 2
    res = []
    for a in args:
        try:
            res.append(quote(a, rate))
        except Exception as e:
            res.append({"input": a, "status": "error", "review_reasons": [f"Lookup failed: {e}"]})
    print(json.dumps(res[0] if len(res) == 1 else res, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
