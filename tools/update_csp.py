#!/usr/bin/env python3
# Copyright (c) 2026 Galen Johnson
# SPDX-License-Identifier: MIT
"""
Keep the Content-Security-Policy of html/index.html in sync with its inline code.

The game is one self-contained page, so its CSP allows nothing except the page's own
inline <style> and <script> blocks, identified by their SHA-256 hashes. Any edit to the
script or style changes the hash, so run this after editing the page:

    python3 tools/update_csp.py            # rewrite the CSP <meta> tag in html/index.html
    python3 tools/update_csp.py --check    # exit 1 if the CSP is stale (used by the deploy workflow)

If the hashes are stale the browser refuses to run the game, which is why the deploy
workflow checks them before publishing.
"""
import base64
import hashlib
import pathlib
import re
import sys

PAGE = pathlib.Path(__file__).resolve().parent.parent / 'html' / 'index.html'
META_RE = re.compile(r'<meta http-equiv="Content-Security-Policy" content="[^"]*">\n?')


def sha256(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode('utf-8')).digest()).decode() + "'"


def inline_blocks(html, tag):
    blocks = re.findall(rf'<{tag}>(.*?)</{tag}>', html, flags=re.S)
    if len(blocks) != 1 or re.search(rf'<{tag}\s[^>]*>', html):
        sys.exit(f'update_csp: expected exactly one plain <{tag}> block in {PAGE}')
    return blocks[0]


def build_meta(html):
    policy = '; '.join([
        "default-src 'none'",                                  # nothing external: no network, fonts, images, frames
        'script-src ' + sha256(inline_blocks(html, 'script')),  # only this page's own script
        'style-src ' + sha256(inline_blocks(html, 'style')),    # only this page's own stylesheet
        "base-uri 'none'",
        "form-action 'none'",
    ])
    return f'<meta http-equiv="Content-Security-Policy" content="{policy}">\n'


def main():
    html = PAGE.read_text(encoding='utf-8')
    meta = build_meta(html)
    current = META_RE.search(html)
    if '--check' in sys.argv:
        if not current or current.group(0) != meta:
            print('CSP in html/index.html is missing or stale. Run: python3 tools/update_csp.py')
            sys.exit(1)
        print('CSP is up to date.')
        return
    if current:
        html = html[:current.start()] + meta + html[current.end():]
    else:
        html = html.replace('<meta charset="utf-8">\n', '<meta charset="utf-8">\n' + meta, 1)
    PAGE.write_text(html, encoding='utf-8')
    print('CSP updated:', meta.strip())


if __name__ == '__main__':
    main()
