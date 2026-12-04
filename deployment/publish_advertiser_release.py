"""Publish the advertiser audit fixes using the existing reversible installer."""
from publish_frontend import ROOT, main

if __name__ == '__main__':
    main(ROOT / 'output/backoffice-v2/sol-audit/release')
