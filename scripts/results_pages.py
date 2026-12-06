# Build source-backed static example pages and a sitemap.
from html import escape
import json
import re
from pathlib import Path
import unicodedata
from urllib.parse import urlencode, urlsplit
import xml.etree.ElementTree as ET


def normalise(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(value).lower()) if not unicodedata.combining(c))


def build_results(root, stage, tool):
    config_path = root / 'web/config.json'
    index_path = root / 'web/data/index.json'
    if not config_path.exists() or not index_path.exists():
        return ''
    config = json.loads(config_path.read_text(encoding='utf-8'))
    index = json.loads(index_path.read_text(encoding='utf-8'))
    groups = {g['code']: g for g in index['groups']}
    directory = stage / 'places'
    directory.mkdir(exist_ok=True)
    routes = []
    for slug, title, group_code, query in config['examples']:
        group = groups.get(group_code)
        if not group:
            continue
        records = json.loads((root / 'web/data' / group['file']).read_text(encoding='utf-8'))
        tokens = normalise(query).split()
        def matches(record):
            text = normalise(" ".join([record["t"],record["s"],record["a"],record["k"],str(record["d"])]))
            year = re.search(r", (\d{4})(?: ·|$)",record["t"])
            return all((year and year[1]==t) if re.fullmatch(r"\d{4}",t) else t in text for t in tokens)
        hits = [r for r in records if matches(r)]
        if not hits:
            raise ValueError(f"Review empty example {slug}")
        hits.sort(key=lambda r: {"Mayor": 0, "Councillor": 1}.get(r.get("office"), 2))
        destination = directory / slug
        destination.mkdir()
        url = f"https://coolcode.ca/{tool['id']}/places/{slug}/"
        query_string = urlencode({'area': group_code, 'q': query})
        if all(r.get("year") for r in hits) and len({r["year"] for r in hits}) == 1:
            places = {r["a"] for r in hits}
            filters = dict(area=group_code, year=hits[0]["year"])
            if len(places)==1:
                filters["place"]=hits[0]["a"]
            if query.endswith(" Mayor"):
                filters["q"]="Mayor"
            query_string=urlencode(filters)
        cards = []
        for record in hits[:10]:
            details = ''.join(f'<dt>{escape(str(k))}</dt><dd>{escape(str(v))}</dd>' for k, v in record.get('d', []))
            if record.get("candidates"):
                rows = []
                for c in record["candidates"]:
                    votes = f'{c["votes"]:,}' if c["votes"] is not None else 'Unavailable'
                    result = ' · Elected' if c['elected'] else ''
                    party = ' · ' + escape(c['party']) if c.get('party') else ''
                    rows.append(f'<li>{escape(c["name"])} · {votes}{result}{party}</li>')
                details = '<dt>Votes and outcomes</dt><dd><ol>'+''.join(rows)+'</ol></dd>'+''.join(
                    f'<dt>{escape(k)}</dt><dd>{escape(v)}</dd>' for k,v in record['d'] if k not in ('Candidates','Elected'))
            link = record.get('l', index['source'])
            if urlsplit(link).scheme != 'https':
                link = index['source']
            link = escape(link, quote=True)
            cards.append(f'<article class="record"><h2>{escape(record["t"])}</h2><p>{escape(record.get("s", ""))}</p><dl>{details}</dl><a href="{link}">Original source</a></article>')
        body = f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{escape(title)} · CoolCode</title><meta name="description" content="{escape(title, quote=True)}. Explore {len(hits)} records from {escape(group['name'], quote=True)}."><link rel="canonical" href="{url}"><link rel="stylesheet" href="../../style.css"><script defer src="/assets/tool-metrics.js" referrerpolicy="no-referrer"></script></head><body data-tool-id="{tool['id']}"><header><a href="https://coolcode.ca/">CoolCode.ca</a><a href="../../">{escape(tool['title'])}</a></header><main><h1>{escape(title)}</h1><p>{len(hits):,} matching records in {escape(group['name'])}. Showing up to ten examples.</p><p>National archive · {escape(index['edition'])}. Municipal returns have their own review dates below.</p><p>{escape(config['source_note'])}</p><p><a href="../../?{escape(query_string, quote=True)}">Explore these results and change year</a> · <a href="../">Browse other examples</a></p><div class="results">{''.join(cards)}</div><p>{escape(config['credit'])}</p><p><a href="{escape(index['source'], quote=True)}">About the national archive</a></p><p>No CoolCode account · No ads · <a href="/about/#our-commitments">How CoolCode works</a></p></main></body></html>'''
        (destination / 'index.html').write_text(body, encoding='utf-8')
        routes.append((slug, title, url))
    links = ''.join(f'<li><a href="./{escape(slug)}/">{escape(title)}</a></li>' for slug, title, _ in routes)
    directory_html = f'''<!doctype html><html lang="en-CA"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Examples · {escape(tool['title'])}</title><link rel="canonical" href="https://coolcode.ca/{tool['id']}/places/"><link rel="stylesheet" href="../style.css"><script defer src="/assets/tool-finder.js" referrerpolicy="no-referrer"></script></head><body><header><a href="https://coolcode.ca/">CoolCode.ca</a><a href="../">{escape(tool['title'])}</a></header><main><h1>Explore examples</h1><p>{escape(config['source_note'])}</p><ul>{links}</ul></main></body></html>'''
    (directory / 'index.html').write_text(directory_html, encoding='utf-8')
    xml = ET.Element('urlset', xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for url in [f"https://coolcode.ca/{tool['id']}/", f"https://coolcode.ca/{tool['id']}/places/"] + [item[2] for item in routes]:
        ET.SubElement(ET.SubElement(xml, 'url'), 'loc').text = url
    ET.ElementTree(xml).write(stage / 'sitemap.xml', encoding='utf-8', xml_declaration=True)
    if not routes:
        return ''
    first = ''.join(f'<li><a href="./places/{escape(slug)}/">{escape(title)}</a></li>' for slug, title, _ in routes)
    return f'<section class="sample-pages"><h2>Explore examples</h2><ul>{first}</ul><a href="./places/">All example pages</a></section>'
