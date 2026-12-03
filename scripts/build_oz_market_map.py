"""Build data files for the OZ market map artifact.

python -I build_oz_market_map.py <scratch> <oz1_geojson> <oz2_shp_base> <out_site_dir>

Markets: 394 CoStar metros in Tertiary Market Screener 'Consolidated Data' (extracted to build/wb.json).
Market footprint = union of its counties (CBSA County CW, joined on cbsa/div code) from cb_2023 counties.
Tracts are assigned to a market spatially (representative point in county polygon), which avoids the
CT county-vs-planning-region FIPS mismatch between OZ 1.0 (2010 tracts) and OZ 2.0 (2020 tracts).
"""
import json, os, sys, re, math, collections
import shapefile
from shapely.geometry import shape, mapping, Point, box
from shapely.ops import unary_union
from shapely.strtree import STRtree
from shapely import set_precision

S, OZ1, OZ2, OUT = sys.argv[1:5]
DL = os.path.join(S, "dl")
os.makedirs(os.path.join(OUT, "m"), exist_ok=True)

wb = json.load(open(os.path.join(S, "build", "wb.json")))
markets, cw = wb["markets"], wb["cw"]

# ---- county -> market ----
div_codes = {c["div"] for c in cw if c["div"]}
mk_counties = {}
for m in markets:
    code = m["cbsa"]
    if code in div_codes:
        rows = [c for c in cw if c["div"] == code]
    else:
        rows = [c for c in cw if c["cbsa"] == code]
    mk_counties[code] = sorted({"%05d" % int(c["fips"]) for c in rows})
county_mk = {}
dupes = []
for code, fl in mk_counties.items():
    for f in fl:
        if f in county_mk:
            dupes.append((f, county_mk[f], code))
        county_mk[f] = code
print("markets with no county:", [m["name"] for m in markets if not mk_counties[m["cbsa"]]])
print("counties in two markets:", dupes)

# ---- county polygons ----
cr = shapefile.Reader(os.path.join(DL, "cb_2023_us_county_500k", "cb_2023_us_county_500k"))
cflds = [f[0] for f in cr.fields[1:]]
counties = {}
for sr in cr.iterShapeRecords():
    rec = dict(zip(cflds, sr.record))
    counties[rec["GEOID"]] = (shape(sr.shape.__geo_interface__), rec["NAMELSAD"], rec["STUSPS"])
missing_cty = [f for f in county_mk if f not in counties]
print("crosswalk counties missing a polygon:", missing_cty)
cgeo = [counties[f][0] for f in county_mk if f in counties]
cids = [f for f in county_mk if f in counties]
ctree = STRtree(cgeo)

def market_of(geom):
    p = geom.representative_point()
    for i in ctree.query(p):
        if cgeo[i].contains(p):
            return county_mk[cids[i]]
    return None

def rnd(g, nd=5):
    def r(c):
        if isinstance(c[0], (float, int)):
            return [round(c[0], nd), round(c[1], nd)]
        return [r(x) for x in c]
    gj = mapping(g)
    return {"type": gj["type"], "coordinates": r(gj["coordinates"])}

def polys_only(g):
    if g.is_empty:
        return None
    if g.geom_type in ("Polygon", "MultiPolygon"):
        return g
    parts = [x for x in getattr(g, "geoms", []) if x.geom_type in ("Polygon", "MultiPolygon")]
    return unary_union(parts) if parts else None

def fnum(v):
    try:
        return float(str(v).replace("$", "").replace("%", "").replace(",", ""))
    except Exception:
        return None

# ---- tracts ----
tracts = collections.defaultdict(lambda: {"1.0": [], "2.0": []})
unassigned = collections.Counter()
oz1 = json.load(open(OZ1, encoding="utf-8"))
for f in oz1["features"]:
    g = shape(f["geometry"])
    if not g.is_valid:
        g = g.buffer(0)
    mk = market_of(g)
    if mk is None:
        unassigned["1.0"] += 1
        continue
    p = f["properties"]
    tracts[mk]["1.0"].append((g, {"geoid": p["GEOID10"], "rural": p.get("Rural") == "Y"}))
del oz1
print("OZ 1.0 assigned", sum(len(v["1.0"]) for v in tracts.values()), "unassigned", unassigned["1.0"])

r2 = shapefile.Reader(OZ2)
f2 = [f[0] for f in r2.fields[1:]]
msa_check = collections.Counter()
mk_title = {m["cbsa"]: None for m in markets}
for c in cw:
    pass
for sr in r2.iterShapeRecords():
    rec = dict(zip(f2, sr.record))
    g = shape(sr.shape.__geo_interface__)
    if not g.is_valid:
        g = g.buffer(0)
    mk = market_of(g)
    if mk is None:
        unassigned["2.0"] += 1
        continue
    tracts[mk]["2.0"].append((g, {"geoid": rec["GEOID"], "county": rec["COUNTY_"], "rural": rec["rural_qoz"] == "Rural",
                                  "pop": fnum(rec["pop"]), "mfi": fnum(rec["mfi"]), "mfi_ratio": fnum(rec["mfi_rat"]),
                                  "pov": fnum(rec["pov_pct"]), "msa": rec["msa"]}))
print("OZ 2.0 assigned", sum(len(v["2.0"]) for v in tracts.values()), "unassigned", unassigned["2.0"])

# ---- roads / places ----
rr = shapefile.Reader(os.path.join(DL, "tl_2024_us_primaryroads", "tl_2024_us_primaryroads"))
rf = [f[0] for f in rr.fields[1:]]
roads = []
for sr in rr.iterShapeRecords():
    rec = dict(zip(rf, sr.record))
    roads.append((shape(sr.shape.__geo_interface__), rec["FULLNAME"], rec["RTTYP"]))
rtree = STRtree([r[0] for r in roads])

places = []
with open(os.path.join(DL, "2024_Gaz_place_national", "2024_Gaz_place_national.txt"), encoding="utf-8", errors="replace") as fh:
    hdr = [h.strip() for h in fh.readline().split("\t")]
    for line in fh:
        v = dict(zip(hdr, [x.strip() for x in line.split("\t")]))
        if v["FUNCSTAT"] != "A":
            continue
        nm = re.sub(r"\s+(city|town|village|borough|municipality|city and borough|consolidated government.*|metropolitan government.*|unified government.*|urban county)(\s*\(.*\))?$", "", v["NAME"]).strip()
        places.append((Point(float(v["INTPTLONG"]), float(v["INTPTLAT"])), nm, float(v["ALAND_SQMI"])))
ptree = STRtree([p[0] for p in places])

# ---- states (national base) ----
sr_ = shapefile.Reader(os.path.join(DL, "cb_2023_us_state_20m", "cb_2023_us_state_20m"))
sf_ = [f[0] for f in sr_.fields[1:]]
states = []
for s in sr_.iterShapeRecords():
    rec = dict(zip(sf_, s.record))
    if rec["STUSPS"] in ("PR",):
        continue
    g = shape(s.shape.__geo_interface__).simplify(0.01, preserve_topology=True)
    states.append({"type": "Feature", "properties": {"st": rec["STUSPS"], "name": rec["NAME"]}, "geometry": rnd(g, 3)})
json.dump({"type": "FeatureCollection", "features": states}, open(os.path.join(OUT, "states.json"), "w"), separators=(",", ":"))

# ---- per market ----
TOL = 0.0002
index = []
sizes = []
for m in markets:
    code = m["cbsa"]
    fl = [f for f in mk_counties[code] if f in counties]
    foot = unary_union([counties[f][0] for f in fl])
    t1 = tracts[code]["1.0"]
    t2 = tracts[code]["2.0"]
    feats = []
    for rel, lst in (("1.0", t1), ("2.0", t2)):
        for g, p in lst:
            gs = g.simplify(TOL, preserve_topology=True)
            c = g.representative_point()
            feats.append({"type": "Feature", "properties": dict(p, release=rel, lat=round(c.y, 5), lng=round(c.x, 5),
                                                                 sqmi=round(g.area * (69.0 ** 2) * math.cos(math.radians(c.y)), 2)),
                          "geometry": rnd(gs)})
    # overlap: ground inside both releases
    overlap = []
    if t1 and t2:
        g1 = [g for g, _ in t1]
        tr1 = STRtree(g1)
        for g, _ in t2:
            for i in tr1.query(g):
                try:
                    x = polys_only(g.intersection(g1[i]))
                except Exception:
                    x = None
                if x is not None and x.area > 2e-7:
                    overlap.append(x)
    ov = None
    if overlap:
        ov = unary_union(overlap).simplify(TOL, preserve_topology=True)
        feats.append({"type": "Feature", "properties": {"release": "both"}, "geometry": rnd(ov)})
    # county outlines
    cfeats = [{"type": "Feature", "properties": {"name": counties[f][1], "st": counties[f][2]},
               "geometry": rnd(counties[f][0].simplify(0.001, preserve_topology=True), 4)} for f in fl]
    # roads clipped to footprint
    fb = foot.buffer(0.02)
    rfeats = []
    for i in rtree.query(fb):
        g, nm, typ = roads[i]
        x = g.intersection(fb)
        if x.is_empty:
            continue
        x = x.simplify(0.0005)
        rfeats.append({"type": "Feature", "properties": {"name": nm, "t": typ}, "geometry": rnd(x, 4)})
    # places in footprint, largest first
    pl = [places[i] for i in ptree.query(foot) if foot.contains(places[i][0])]
    pl.sort(key=lambda p: -p[2])
    pls = [{"n": p[1], "lat": round(p[0].y, 4), "lng": round(p[0].x, 4), "a": p[2]} for p in pl[:30]]
    data = {"cbsa": code, "name": m["name"], "tracts": {"type": "FeatureCollection", "features": feats},
            "counties": {"type": "FeatureCollection", "features": cfeats},
            "roads": {"type": "FeatureCollection", "features": rfeats}, "places": pls}
    path = os.path.join(OUT, "m", f"{code}.json")
    json.dump(data, open(path, "w"), separators=(",", ":"))
    sizes.append(os.path.getsize(path))
    b = foot.bounds
    cen = foot.representative_point()
    pop2 = sum(p.get("pop") or 0 for _, p in t2)
    msa_names = collections.Counter(p["msa"] for _, p in t2)
    index.append({
        "cbsa": code, "name": m["name"], "short": re.sub(r"\s+-\s+\w\w USA$", "", m["name"]),
        "st": (re.search(r"-\s+(\w\w) USA$", m["name"]) or [None, ""])[1],
        "lat": round(cen.y, 4), "lng": round(cen.x, 4), "bbox": [round(b[1], 4), round(b[0], 4), round(b[3], 4), round(b[2], 4)],
        "counties": [f"{counties[f][1]}, {counties[f][2]}" for f in fl],
        "oz1": len(t1), "oz2": len(t2), "both_sqmi": round(ov.area * 69 * 69 * math.cos(math.radians(cen.y)), 1) if ov else 0,
        "oz2_pop": round(pop2), "oz2_msa": msa_names.most_common(2),
        "rent": m["Current Rent"], "occ": m["Current Occupancy"], "inc": m["Median Income"], "pop": m["Current Population"],
        "rg5": m["5 Year Rent Growth Forecast"], "pg5": m["5 Year Population Forecast Growth"],
        "inv": m["Inventory"], "uc": m["Units Under Construction"],
        "foot": rnd(foot.simplify(0.01, preserve_topology=True), 3),
    })
    print(f"{code:>6} {m['name'][:30]:30} oz1={len(t1):4} oz2={len(t2):4} both={len(overlap):4} {sizes[-1]/1e6:6.2f} MB", flush=True)

json.dump({"generated": "2026-12-03", "markets": index}, open(os.path.join(OUT, "markets.json"), "w"), separators=(",", ":"))
print("total MB", sum(sizes) / 1e6, "max MB", max(sizes) / 1e6)
print("markets with 0 OZ 1.0:", sum(1 for x in index if x["oz1"] == 0), " 0 OZ 2.0:", sum(1 for x in index if x["oz2"] == 0))
