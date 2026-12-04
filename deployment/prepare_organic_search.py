"""Prepare the main guide's search assets without rebuilding deployed bundles."""
from pathlib import Path
import re

DOMAIN = 'https://guiacomararaquara.com.br'
TITLE = 'Guia Comercial Araraquara | Comércios e serviços locais'
DESCRIPTION = 'Encontre comércios, empresas e serviços em Araraquara. Consulte contatos, endereços, ofertas e avaliações no Guia Comercial Araraquara.'
HEAD = f'''    <!-- gca-organic-search:start -->
    <meta name="description" content="{DESCRIPTION}" />
    <meta property="og:type" content="website" />
    <meta property="og:locale" content="pt_BR" />
    <meta property="og:site_name" content="Guia Comercial Araraquara" />
    <meta property="og:title" content="{TITLE}" />
    <meta property="og:description" content="{DESCRIPTION}" />
    <meta property="og:url" content="{DOMAIN}/" />
    <!-- gca-organic-search:end -->'''
FALLBACK = '''<div id="root"></div>
    <noscript data-gca-fallback><main style="max-width:960px;margin:3rem auto;padding:1rem;font-family:system-ui,sans-serif">
      <h1>Guia Comercial Araraquara</h1>
      <p>Encontre comércios, empresas e serviços em Araraquara.</p>
      <p>Consulte contatos, endereços, ofertas e avaliações de estabelecimentos locais. Explore o catálogo por categoria e bairro para encontrar o que você precisa.</p>
      <p>Ative o JavaScript no navegador para consultar o catálogo e acessar o sistema.</p>
    </main></noscript>'''
ROBOTS = f'''User-agent: *
Allow: /
Disallow: /backoffice
Disallow: /anunciante
Disallow: /area-do-anunciante
Disallow: /admin

Sitemap: {DOMAIN}/sitemap.xml
'''
SITEMAP = f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{DOMAIN}/</loc></url>
</urlset>
'''


def prepare_index(content):
    content, count = re.subn(r'<title>.*?</title>', f'<title>{TITLE}</title>', content, count=1)
    assert count == 1
    if '<!-- gca-organic-search:start -->' in content:
        content = re.sub(r'    <!-- gca-organic-search:start -->.*?<!-- gca-organic-search:end -->', HEAD, content, flags=re.S)
    else:
        assert '</head>' in content
        content = content.replace('</head>', HEAD + '\n  </head>', 1)
    content = re.sub(r'<div id="root"><main style="max-width:960px;.*?</main></div>', '<div id="root"></div>', content, count=1, flags=re.S)
    if 'data-gca-fallback' not in content and '<div id="root"></div>' in content:
        content = content.replace('<div id="root"></div>', FALLBACK, 1)
    assert '<div id="root"></div>' in content and 'data-gca-fallback' in content
    return content


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    index = root / 'frontend/index.html'
    index.write_text(prepare_index(index.read_text(encoding='utf-8')), encoding='utf-8')
    for name, content in [('robots.txt', ROBOTS), ('sitemap.xml', SITEMAP)]:
        (root / 'frontend/public' / name).write_text(content, encoding='utf-8')
