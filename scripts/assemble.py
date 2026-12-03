"""Assemble the standalone OZ market map: python assemble.py <page_sat.html> <leaflet.css> <site_dir> <out.html>"""
import os, sys
pg, cssf, site, outp = sys.argv[1:5]
page = open(pg, encoding='utf-8').read().replace('/*LEAFLET_CSS*/', open(cssf, encoding='utf-8').read())
page = page.replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '')
i = page.index('<header class="top">')
head, body = page[:i], page[i:]
def blob(id, path):
    t = open(path, encoding='utf-8').read().replace('</', '<' + chr(92) + '/')
    return f'<script type="application/json" id="{id}">{t}</script>\n'
data = blob('d-states', os.path.join(site, 'states.json')) + blob('d-markets', os.path.join(site, 'markets.json'))
for f in sorted(os.listdir(os.path.join(site, 'm'))):
    data += blob('d-m' + f[:-5], os.path.join(site, 'm', f))
out = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<meta name="viewport" content="width=device-width, initial-scale=1">\n'
       + head + '</head>\n<body>\n' + data + body + '\n</body>\n</html>\n')
open(outp, 'w', encoding='utf-8').write(out)
print(round(os.path.getsize(outp) / 1e6, 1), 'MB')
