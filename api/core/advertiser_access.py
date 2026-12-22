"""Advertiser self-service stays off on hosted web and worker processes."""
import sys

from django.conf import settings


def local_portal_enabled():
    return (sys.argv[1:2] in (["runserver"], ["test"])
            or getattr(settings, "LOCAL_ADVERTISER_TESTS", False))
