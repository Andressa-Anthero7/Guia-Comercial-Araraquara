"""Add a bootstrap loader to the source or already-built HTML."""
from pathlib import Path

HEAD = '''    <link rel="stylesheet" href="/assets/page-loading.css" />'''
LOADER = '''    <div id="gca-page-loading" role="status" aria-live="polite" aria-label="Carregando página">
      <div class="gca-loading-card">
        <img src="/assets/brand-logo.svg" alt="Guia Comercial Araraquara" width="240" />
        <span class="gca-loading-spinner" aria-hidden="true"></span>
        <p>Carregando página…</p>
      </div>
    </div>
    <noscript><style>#gca-page-loading{display:none}</style></noscript>'''
SCRIPT = '    <script defer src="/assets/page-loading.js"></script>'


def prepare_index(content):
    if '/assets/page-loading.css' not in content:
        content = content.replace('</head>', HEAD+'\n  </head>', 1)
    if 'id="gca-page-loading"' not in content:
        content = content.replace('<body>', '<body>\n'+LOADER, 1)
    if '/assets/page-loading.js' not in content:
        content = content.replace('</body>', SCRIPT+'\n  </body>', 1)
    assert 'id="gca-page-loading"' in content and SCRIPT in content
    return content


if __name__ == '__main__':
    root = Path(__file__).resolve().parents[1]
    index = root/'frontend/index.html'
    index.write_text(prepare_index(index.read_text(encoding='utf-8')), encoding='utf-8')
