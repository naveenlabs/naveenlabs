"""Rebuild THE ARSENAL section of README.md from the profile's pinned repos.

Pinned repos show up front; everything else sits behind "Open the full arsenal".
Runs in GitHub Actions (see .github/workflows/arsenal.yml). PINNED=a,b,c overrides the lookup for local testing.
"""
import json, os, re, sys, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CFG = json.load(open(os.path.join(ROOT, '.github', 'arsenal.json')))
USER = CFG['user']
START, END = '<!-- ARSENAL:START -->', '<!-- ARSENAL:END -->'


def pinned_graphql():
    token = os.environ.get('GH_TOKEN')
    if not token:
        return None
    q = {'query': 'query{user(login:"%s"){pinnedItems(first:6,types:REPOSITORY){nodes{...on Repository{name owner{login}}}}}}' % USER}
    req = urllib.request.Request('https://api.github.com/graphql', data=json.dumps(q).encode(),
                                 headers={'Authorization': f'bearer {token}', 'User-Agent': 'arsenal-sync'})
    data = json.load(urllib.request.urlopen(req, timeout=30))
    nodes = data['data']['user']['pinnedItems']['nodes']
    return [(n['owner']['login'], n['name']) for n in nodes]


def pinned_html():
    req = urllib.request.Request(f'https://github.com/{USER}', headers={'User-Agent': 'Mozilla/5.0 arsenal-sync'})
    html = urllib.request.urlopen(req, timeout=30).read().decode('utf-8', 'replace')
    out = []
    for block in re.findall(r'pinned-item-list-item-content(.*?)</a>', html, re.S):
        m = re.search(r'href="/([^/"]+)/([^/"]+)"', block)
        if m and (m.group(1), m.group(2)) not in out:
            out.append((m.group(1), m.group(2)))
    return out


def get_pinned():
    if os.environ.get('PINNED'):
        return [(USER, r.strip()) for r in os.environ['PINNED'].split(',') if r.strip()]
    for fn in (pinned_graphql, pinned_html):
        try:
            res = fn()
            if res:
                return res
        except Exception as e:  # keep going with the next source
            print('lookup failed:', fn.__name__, e, file=sys.stderr)
    return None


def tile(owner, name):
    known = {c['repo'].lower(): c for c in CFG['cards']}
    c = known.get(name.lower()) if owner.lower() == USER.lower() else None
    href = f'https://github.com/{owner}/{name}'
    if c:
        img, alt = c['image'], c['alt']
    else:  # a repo with no custom card yet: GitHub's own social preview
        img, alt = f'https://opengraph.githubassets.com/1/{owner}/{name}', name.replace('-', ' ')
    return f'<a href="{href}"><img src="{img}" width="49%" alt="{alt}"></a>'


def classified():
    c = CFG['classified']
    return f'<img src="{c["image"]}" width="49%" alt="{c["alt"]}">'


def rows(tiles):
    out = []
    for i in range(0, len(tiles), 2):
        out.append('<p align="center">\n  ' + '\n  '.join(tiles[i:i + 2]) + '\n</p>')
    return '\n'.join(out)


def build(pinned):
    pin_keys = {(o.lower(), n.lower()) for o, n in pinned}
    top = [tile(o, n) for o, n in pinned]
    rest = [tile(USER, c['repo']) for c in CFG['cards'] if (USER.lower(), c['repo'].lower()) not in pin_keys]
    if len(top) % 2:
        top.append(classified())
    else:
        rest.append(classified())
    parts = [START,
             '<div align="center">\n  <img src="Assets/ui/arsenal-strip.svg" width="100%" alt="Pinned loadout: auto-synced with my GitHub pins. Click any card to enter the repo.">\n</div>',
             rows(top)]
    if rest:
        n = len(rest) - (1 if classified() in rest else 0)
        more = f'+{n} more project{"s" if n != 1 else ""}' + (' + 1 classified' if CFG.get('classified') and classified() in rest else '')
        parts.append('<div align="center">\n<details>\n<summary><kbd>&nbsp;▼&nbsp; OPEN THE FULL ARSENAL &nbsp;▼&nbsp;</kbd> &nbsp;<sub>' + more + ' · same unhinged polish</sub></summary>\n\n' + rows(rest) + '\n\n</details>\n</div>')
    parts.append(END)
    return '\n\n'.join(parts)


def main():
    pinned = get_pinned()
    if not pinned:
        print('could not read pinned repos; README left untouched')
        return
    path = os.path.join(ROOT, 'README.md')
    readme = open(path, encoding='utf-8').read()
    new = re.sub(re.escape(START) + '.*?' + re.escape(END), lambda m: build(pinned), readme, flags=re.S)
    if new != readme:
        open(path, 'w', encoding='utf-8').write(new)
        print('arsenal updated:', ', '.join(n for _, n in pinned))
    else:
        print('arsenal already in sync')


if __name__ == '__main__':
    main()
