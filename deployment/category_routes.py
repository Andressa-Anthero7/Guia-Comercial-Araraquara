"""Extend only the existing public route rules, preserving host customizations."""
import hashlib
import json
import sys
from pathlib import Path
import publish_organic_search_v2 as publisher

PORTAL = 'etc/nginx/conf.d/gca-portal-routes.conf'
SEO = 'etc/nginx/conf.d/gca-organic-search.conf'


def extend(portal, seo):
    if '|categoria|' not in portal:
        if portal.count('api|empresa|') != 1:
            raise ValueError('Unknown public route filter')
        portal = portal.replace('api|empresa|', 'api|categoria|empresa|')
    if 'location ^~ /categoria/' not in seo:
        marker = 'location ^~ /empresa/ {'
        if seo.count(marker) != 1 or '/categoria/' in seo:
            raise ValueError('Unknown public SEO routes')
        start = seo.index(marker)
        block = seo[start:seo.index('\n}', start)+2]
        if block.count('{') != 1 or 'uwsgi_pass ' not in block:
            raise ValueError('Unexpected business route')
        seo = seo[:start] + block.replace('/empresa/', '/categoria/', 1) + '\n\n' + seo[start:]
    return portal, seo


if __name__ == '__main__':
    publisher.OUTPUT = Path('deployment-result/routes')
    publisher.OUTPUT.mkdir(parents=True, exist_ok=True)
    record = publisher.OUTPUT / 'nginx-deployment.json'
    if sys.argv[1] == 'rollback':
        if record.exists():
            publisher.rollback_record(json.loads(record.read_text()), 'nginx')
    elif sys.argv[1] == 'install':
        names = [PORTAL, SEO]
        code = "ACCOUNT='app33'\n" + publisher.REMOTE_COMMON + '\nprint(json.dumps([(root/n).read_bytes().decode() for n in ' + repr(names) + ']))'
        original = publisher.remote('app33', code)
        updated = extend(*original)
        if list(updated) != original:
            expected = {n: hashlib.sha256(v.encode()).hexdigest() for n, v in zip(names, original)}
            publisher.install('app33', {n: v.encode() for n, v in zip(names, updated)}, 'nginx', expected)
