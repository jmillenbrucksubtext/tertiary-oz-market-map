"""Step 1: pull markets, CoStar metrics and the CBSA-to-county crosswalk out of the screener workbook.

python -I extract_workbook.py "<Tertiary Market Screener.xlsx>" <work>/build/wb.json

Reads cached values (data_only), so open and save the workbook in Excel first if formulas changed.
"""
import json, sys
import openpyxl

src, out = sys.argv[1:3]
wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
rows = list(wb["Consolidated Data"].iter_rows(min_row=4, max_row=404, values_only=True))
hdr = rows[0]
want = ["Current Rent", "Current Occupancy", "Median Income", "Current Population", "5 Year Rent Growth Forecast",
        "5 Year Population Forecast Growth", "Inventory", "Units Under Construction"]
idx = {w: hdr.index(w) for w in want}
markets = [dict(name=r[5], cbsa=r[6], **{w: r[i] for w, i in idx.items()}) for r in rows[1:] if r[5]]
cw = [dict(fips=r[0], match=r[1], cbsa=r[2], div=r[3], title=r[5], divtitle=r[7], county=r[9], state=r[10])
      for r in wb["CBSA County CW"].iter_rows(min_row=2, values_only=True) if r[0] is not None]
json.dump(dict(markets=markets, cw=cw), open(out, "w"), default=str)
print(len(markets), "markets,", len(cw), "crosswalk counties")
