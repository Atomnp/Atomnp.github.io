#!/usr/bin/env python3
"""Link previews for posts (LinkedIn, X, Slack...). Those sites do not run
JavaScript, so title, summary and image must already be in the HTML.

  python3 tools/share.py cards [slug ...]   draw preview images into assets/share/
                                            (local, needs Chrome; default: missing ones)
  python3 tools/share.py html               write posts/<slug>/index.html with the
                                            post's own tags (run by the deploy workflow)
"""
import html, json, os, re, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://neupaneaayush.com.np'
POSTS = json.loads((ROOT / 'posts/posts.json').read_text(encoding='utf-8'))
CHROME = os.environ.get('CHROME', '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')

CARD = '''<!doctype html><meta charset="utf-8"><style>
*{box-sizing:border-box;margin:0}
body{width:1200px;height:630px;background:#F6F7F8;color:#14171C;padding:76px 84px;overflow:hidden;
  display:flex;flex-direction:column;border-left:16px solid #33409E;font-family:"Helvetica Neue",Arial,sans-serif}
.cat{font-size:28px;font-weight:500;color:#33409E}
h1{font-family:Charter,Georgia,serif;font-size:%(size)dpx;line-height:1.12;letter-spacing:-.015em;
  margin-top:28px;text-wrap:balance}
.by{margin-top:auto;display:flex;align-items:center;gap:24px;font-size:28px}
.by img{width:84px;height:84px;border-radius:50%%}
.by span{color:#5A616B;font-size:25px}
</style><div class="cat">%(cat)s</div><h1>%(title)s</h1>
<div class="by"><img src="%(photo)s"><div><b>Aayush Neupane</b><br><span>neupaneaayush.com.np</span></div></div>'''


def draw(name, title, cat):
    size = 100 if len(title) < 25 else 84 if len(title) < 45 else 72
    out = ROOT / 'assets/share' / (name + '.png')
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / 'card.html'
        page.write_text(CARD % {'size': size, 'cat': html.escape(cat), 'title': html.escape(title),
                                'photo': (ROOT / 'assets/linkedin_pp.jpeg').as_uri()}, encoding='utf-8')
        subprocess.run([CHROME, '--headless', '--disable-gpu', '--hide-scrollbars',
                        '--user-data-dir=' + tmp + '/profile', '--window-size=1200,630',
                        '--screenshot=' + str(out), page.as_uri()],
                       check=True, stderr=subprocess.DEVNULL)
    print('drew', out.relative_to(ROOT))


def cards(slugs):
    out = ROOT / 'assets/share'
    out.mkdir(exist_ok=True)
    if not slugs and not (out / 'default.png').exists():
        draw('default', 'Writing', 'Machine learning, systems and mathematics')
    for p in POSTS:
        if p['slug'] in slugs or (not slugs and not (out / (p['slug'] + '.png')).exists()):
            draw(p['slug'], p['title'], p['category'])


def tags(p):
    slug = p['slug']
    url = '%s/posts/%s/' % (SITE, slug)
    card = slug if (ROOT / 'assets/share' / (slug + '.png')).exists() else 'default'
    e = html.escape
    return '\n'.join([
        '<title>%s · Aayush Neupane</title>' % e(p['title']),
        '  <meta name="description" content="%s">' % e(p['summary']),
        '  <meta name="author" content="Aayush Neupane">',
        '  <link rel="canonical" href="%s">' % url,
        '  <meta property="og:type" content="article">',
        '  <meta property="og:site_name" content="Aayush Neupane">',
        '  <meta property="og:title" content="%s">' % e(p['title']),
        '  <meta property="og:description" content="%s">' % e(p['summary']),
        '  <meta property="og:url" content="%s">' % url,
        '  <meta property="og:image" content="%s/assets/share/%s.png">' % (SITE, card),
        '  <meta property="og:image:width" content="1200">',
        '  <meta property="og:image:height" content="630">',
        '  <meta property="article:published_time" content="%s">' % p['date'],
        '  <meta name="twitter:card" content="summary_large_image">',
    ])


def pages():
    if not os.environ.get('CI'):
        sys.exit('html replaces the posts/<slug>/index.html symlinks, so it only runs in the deploy (CI=1).')
    template = (ROOT / 'post.html').read_text(encoding='utf-8')
    for p in POSTS:
        if p.get('url'):
            continue  # ships as its own page with its own tags
        page, n = re.subn(r'<title>.*?</title>\s*<meta name="description"[^>]*>',
                          lambda _: tags(p), template, count=1, flags=re.S)
        if n != 1:
            sys.exit('post.html: <title> followed by the description tag not found')
        out = ROOT / 'posts' / p['slug'] / 'index.html'
        out.unlink(missing_ok=True)  # drop the symlink, or we would write into post.html
        out.write_text(page, encoding='utf-8')
        print('wrote', out.relative_to(ROOT))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'cards': cards(sys.argv[2:])
    elif cmd == 'html': pages()
    else: sys.exit(__doc__)
