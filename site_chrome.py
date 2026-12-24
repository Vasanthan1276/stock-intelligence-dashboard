"""Shared primary navigation and modern page shell; no model or data changes."""
from html import escape
from pathlib import Path
import re

DESIGN_MARKER = 'data-dashboard-design="v1"'
LINKS = (
    ('Overview', '', 'overview'),
    ('Singapore Opportunities', 'singapore-opportunities/', 'singapore'),
    ('US Opportunities', 'us-opportunities/', 'us'),
    ('Prediction Markets', 'prediction-markets/', 'predictions'),
    ('Micron Report', 'micron/', 'micron'),
    ('Guide', 'guide/', 'guide'),
    ('Old Dashboard', 'classic/', 'classic'),
)

def navigation(active, prefix):
    return '<nav class="vs-nav" aria-label="Main navigation">' + ''.join(
        f'<a href="{prefix}{path}"{(" aria-current=" + chr(34) + "page" + chr(34)) if key == active else ""}>{label}</a>'
        for label, path, key in LINKS) + '</nav>'

def chrome(active, prefix):
    return (f'<div id="vs-site-chrome"><header class="vs-top"><a class="vs-logo" href="{prefix}" aria-label="V Stock Intelligence overview">V</a>'
            '<div><div class="vs-brand">V Stock Intelligence</div><div class="vs-meta">US &amp; Singapore · Your research dashboard</div></div></header>'
            + navigation(active, prefix) + '</div>')

def shell(title, active, body, prefix='./', extra_css=(), extra_js=()):
    styles = ''.join(f'<link rel="stylesheet" href="{prefix}{p}">' for p in extra_css)
    scripts = ''.join(f'<script src="{prefix}{p}" defer></script>' for p in extra_js)
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} | V Stock Intelligence</title>
<link rel="stylesheet" href="{prefix}assets/dashboard.css"><link rel="stylesheet" href="{prefix}assets/site-chrome.css">{styles}
<script src="{prefix}assets/dashboard.js" defer></script>{scripts}</head>
<body><a class="skip-link" href="#main-content">Skip to content</a><div id="vstock-app" {DESIGN_MARKER}>
{chrome(active, prefix)}<main class="vs-main" id="main-content">{body}</main>
<footer class="vs-foot"><span>V Stock Intelligence · Sector-specific quantitative research</span><span>Ratings and scenarios are research inputs, not trade instructions.</span></footer>
</div></body></html>'''

def refresh_chrome(page, active, prefix):
    """Preserve page content; replace the exact old/shared navigation or add to legacy pages.
    Classic's existing base makes relative links resolve against docs/."""
    markup = chrome(active, prefix)
    css = f'<link rel="stylesheet" href="{prefix}assets/site-chrome.css">'
    page = re.sub(r'<link rel="stylesheet" href="[^"]*assets/site-chrome\.css">', '', page)
    if '</head>' not in page:
        raise ValueError('Page has no closing head')
    page = page.replace('</head>', css + '</head>', 1)
    if 'id="vs-site-chrome"' in page:
        page, n = re.subn(r'<div id="vs-site-chrome">.*?</nav></div>', lambda _: markup, page, count=1, flags=re.S)
    elif '<header class="vs-top">' in page:
        page, n = re.subn(r'<header class="vs-top">.*?</nav>', lambda _: markup, page, count=1, flags=re.S)
    elif 'id="classic-return"' in page:
        page, n = re.subn(r'<div id="classic-return"[^>]*>.*?</div>', lambda _: markup, page, count=1, flags=re.S)
    else:
        page, n = re.subn(r'<body(?:\s[^>]*)?>', lambda m: m.group() + markup, page, count=1, flags=re.I)
    if n != 1:
        raise ValueError(f'Could not locate header for {active}')
    return page

def publish(root=Path('.')):
    docs = Path(root)/'docs'
    pages = [('index.html','overview','./'), ('singapore-opportunities/index.html','singapore','../'),
             ('us-opportunities/index.html','us','../'), ('prediction-markets/index.html','predictions','../'),
             ('micron/index.html','micron','../'), ('guide/index.html','guide','../'), ('classic/index.html','classic','./')]
    prepared = {}
    for name, key, prefix in pages:
        path = docs/name
        if path.is_file():
            original = path.read_text(encoding='utf-8')
            # Legacy Classic uses <base href="../">; modern shell uses relative path depth.
            prepared[path] = refresh_chrome(original, key, prefix)
    for path, text in prepared.items():
        path.write_text(text, encoding='utf-8')

if __name__ == '__main__':
    publish()
