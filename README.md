# Tertiary OZ Market Map

An interactive map of Opportunity Zone tracts across the 394 CoStar markets in the Tertiary Market Screener workbook.

Open `Tertiary OZ Market Map.html` in a browser. It is one self-contained file; the satellite imagery loads from Esri, so it needs an internet connection.

- **US view:** every market shaded by its number of OZ 2.0 tracts, with a searchable, sortable list.
- **Market view:** click a market to zoom in on satellite imagery with OZ 2.0 (gold), OZ 1.0 (blue) and ground in both releases (green). Click a tract for population, income, poverty rate and a Google Maps link.
- Link to a market directly with `#m<CBSA code>`, for example `#m12060` for Atlanta.

## Data

| Layer | Source |
| --- | --- |
| Markets and metrics | `Tertiary Market Screener.xlsx`, Consolidated Data and CBSA County CW sheets (CoStar, 2026 Q3) |
| OZ 2.0 | Treasury final designations, `OZ2_Designated_2026` shapefile (designated 2026-11-05, effective 2027-01-01 to 2036-12-31) |
| OZ 1.0 | HUD Opportunity Zones GeoJSON (2018 designations, 2010 tract boundaries) |
| Counties, states, highways, places | U.S. Census: cb_2023 counties (500k) and states (20m), TIGER 2024 primary roads, 2024 Gazetteer places |

Tracts are assigned to a market spatially: a tract belongs to the market whose counties contain its interior point. This avoids the Connecticut county-code change between OZ 1.0 and OZ 2.0. Markets with metro-division codes (for example Fort Lauderdale) use the division's counties.

Contains licensed CoStar figures. Keep this repository private.

## Rebuild

From a work folder `<work>` holding `build/` and `dl/` (Census zips unpacked into `dl/<zip name>/`):

```
python -I scripts/extract_workbook.py "<Tertiary Market Screener.xlsx>" <work>/build/wb.json
python -I scripts/build_oz_market_map.py <work> "<OZ 1.0 geojson>" "<OZ2_Designated_2026 shapefile, no extension>" <work>/site
python -I scripts/assemble.py src/page.html src/leaflet.css <work>/site "Tertiary OZ Market Map.html"
```

Requires Python with `openpyxl`, `pyshp` and `shapely` 2.x.
