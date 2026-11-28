"""A small deterministic scholarly discovery agent. Python 3.10+, standard library."""
import argparse
import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen, build_opener, HTTPRedirectHandler

DOI = re.compile(r'10\.\d{4,9}/[^\s<>\[\]{}]+', re.I)
MAX_BYTES = 2_000_000

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def clean(value, cap=500):
    return ' '.join(str(value or '').split())[:cap]


def plan(question, angles=()):
    q = clean(question, 500)
    if not q or len(str(question)) > 500:
        raise ValueError('Question must contain 1–500 characters.')
    if len(angles) > 3 or any(not clean(a) or len(a) > 100 for a in angles):
        raise ValueError('Supply up to three nonempty angles of at most 100 characters.')
    return list(dict.fromkeys([q] + [f'{q} {clean(a)}' for a in angles]))


def crossref(query, rows=10, mailto=None):
    if not 1 <= rows <= 20:
        raise ValueError('Rows must be 1–20.')
    params = {'query.bibliographic': query, 'rows': rows,
              'select': 'DOI,title,author,issued,type'}
    if mailto:
        params['mailto'] = mailto
    request = Request('https://api.crossref.org/works?' + urlencode(params),
                      headers={'User-Agent': 'OpenResearchAgent/0.1 (scholarly metadata discovery)', 'Accept': 'application/json'})
    with build_opener(NoRedirect()).open(request, timeout=15) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Crossref response exceeded size limit.')
    data = json.loads(raw)
    items = data.get('message', {}).get('items')
    if not isinstance(items, list):
        raise ValueError('Unexpected Crossref response.')
    return items[:rows]


def parse(item):
    if not isinstance(item, dict):
        return None
    doi = clean(item.get('DOI'), 500).lower()
    titles = item.get('title')
    if not DOI.fullmatch(doi) or not isinstance(titles, list) or not titles or not isinstance(titles[0], str):
        return None
    title = clean(titles[0])
    if not title:
        return None
    year = None
    try:
        y = item['issued']['date-parts'][0][0]
        if type(y) is int and 1000 <= y <= 3000:
            year = y
    except (KeyError, TypeError, IndexError):
        pass
    authors = item.get('author') or []
    if not isinstance(authors, list):
        authors = []
    names = [clean(f"{a.get('given','')} {a.get('family','')}", 100) for a in authors[:8] if isinstance(a, dict)]
    return {'doi': doi, 'url': 'https://doi.org/' + quote(doi, safe='/'), 'title': title,
            'authors': [a for a in names if a], 'year': year, 'type': clean(item.get('type'), 80)}


def collect(question, angles, search, rows=10):
    if not 1 <= rows <= 20:
        raise ValueError('Rows must be 1–20.')
    queries = plan(question, angles)
    sources, failures = {}, []
    for query in queries:
        try:
            items = search(query, rows)
            if not isinstance(items, list):
                raise ValueError('Search must return a list.')
        except Exception as exc:
            failures.append({'query': query, 'error': type(exc).__name__})
            continue
        seen = set()
        for rank, item in enumerate(items[:rows], 1):
            record = parse(item)
            if record is None or record['doi'] in seen:
                continue
            seen.add(record['doi'])
            entry = sources.setdefault(record['doi'], {**record, 'score': 0.0, 'matches': []})
            entry['score'] += 1 / (60 + rank)
            entry['matches'].append({'query': query, 'rank': rank})
    ordered = sorted(sources.values(), key=lambda x: (-x['score'], x['doi']))
    for i, entry in enumerate(ordered, 1):
        entry['citation'] = i
    return {'question': clean(question), 'queries': queries, 'failures': failures, 'sources': ordered,
            'warning': 'Bibliographic metadata only. No paper content read, claims verified, or conclusions generated.'}


def md(s):
    # Escape Markdown punctuation and angle brackets, including imported titles.
    return re.sub(r'([\\`*_{}\[\]()#+.!|<>~-])', r'\\\1', clean(s))


def markdown(report):
    lines = ['# Research reading list', '', '**Question:** ' + md(report['question']), '', report['warning'], '', '## Query plan']
    lines.extend('- ' + md(q) for q in report['queries'])
    if report['failures']:
        lines += ['', '## Failed searches (results may be incomplete)']
        lines += ['- ' + md(e['query']) + ': ' + md(e['error']) for e in report['failures']]
    lines += ['', '## Ranked sources']
    for s in report['sources']:
        lines += [f"- [{s['citation']}] {md(s['title'])} ({s['year'] or 'date unknown'}) — {s['url']}",
                  '  - Authors: ' + md(', '.join(s['authors']) or 'not supplied'),
                  '  - Matched searches: ' + '; '.join(md(m['query']) + f" (rank {m['rank']})" for m in s['matches'])]
    if not report['sources']:
        lines.append('No usable DOI records returned.')
    lines += ['', '## Next steps', '- Read the actual papers; check methods, corrections, conflicts and contrary evidence.', '- Record claim-to-source links before writing conclusions.']
    return '\n'.join(lines) + '\n'


def fixture_search(path):
    with Path(path).open('rb') as f:
        raw = f.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError('Fixture too large.')
    data = json.loads(raw)
    if not isinstance(data, dict) or not all(isinstance(v, list) for v in data.values()):
        raise ValueError('Fixture must map queries to arrays of Crossref-like records.')
    def search(query, rows):
        if query not in data:
            raise ValueError('Query not in fixture.')
        return data[query][:rows]
    return search


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question'); parser.add_argument('--angle', action='append', default=[])
    parser.add_argument('--rows', type=int, default=10); parser.add_argument('--format', choices=['markdown', 'json'], default='markdown')
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--live', action='store_true', help='Send queries to Crossref (no API key required).')
    mode.add_argument('--fixture', type=Path, help='Read local JSON instead of using a network.')
    parser.add_argument('--mailto', help='Optional contact email sent to Crossref; never required.')
    args = parser.parse_args(argv)
    try:
        if args.mailto and not args.live:
            raise ValueError('--mailto requires --live.')
        def live(query, rows):
            time.sleep(1)
            return crossref(query, rows, args.mailto)
        report = collect(args.question, args.angle, live if args.live else fixture_search(args.fixture), args.rows)
        sys.stdout.write(json.dumps(report, ensure_ascii=False, indent=2) + '\n' if args.format == 'json' else markdown(report))
        return 2 if report['failures'] else 0
    except (ValueError, OSError) as exc:
        print(f'Error: {exc}', file=sys.stderr); return 2

if __name__ == '__main__':
    raise SystemExit(main())
