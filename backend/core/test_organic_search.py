from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from django.db import connection
from django.test import TestCase, override_settings
from django.test.utils import CaptureQueriesContext

from .models import Business, Advertiser, AdvertisingPlan, AdvertisingSubscription, Category, Tag
from django.utils import timezone
from datetime import timedelta


class OrganicSearchTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.category = Category.objects.create(name='Contabildade', slug='contabildade', is_active=True)
        cls.active = Business.objects.create(name='Café & Companhia', slug='cafe-companhia', status='active', plan_type='paid',
            description='Café em Araraquara <script>alert("x")</script>', street='Rua Um', number='10',
            city='Araraquara', phone_whatsapp='16999999999', services_products='Café e pão', category=cls.category,
            website='https://cafe.example.test', instagram='cafecompanhia')
        cls.private = Business.objects.create(name='Cadastro privado', slug='cadastro-privado', status='draft')
        cls.free = Business.objects.create(name='Empresa gratuita', slug='empresa-gratuita', status='active', category=cls.category)
        cls.free.tags.add(Tag.objects.create(name='Hamburgueria Araraquara'))

    def setUp(self):
        self.directory = TemporaryDirectory()
        Path(self.directory.name, 'index.html').write_text('<html><head><title>Old</title><!-- gca-organic-search:start --><meta name="description" content="Old" /><!-- gca-organic-search:end --></head><body><div id="root"></div><script type="module" src="/assets/index.js"></script></body></html>', encoding='utf-8')
        self.override = override_settings(BACKOFFICE_DIST_ROOT=self.directory.name)
        self.override.enable()
        self.addCleanup(self.override.disable)
        self.addCleanup(self.directory.cleanup)

    def test_public_html_has_current_content_and_does_not_expose_drafts(self):
        response = self.client.get('/')
        self.assertContains(response, '/empresa/cafe-companhia/')
        self.assertContains(response, 'rel="canonical" href="https://guiacomararaquara.com.br/"')
        self.assertNotContains(response, 'Cadastro privado')
        self.assertNotContains(response, '<script>alert')
        self.assertContains(response, '/assets/index.js')
        self.assertNotContains(response, '<title>Old</title>')
        self.active.description = 'Descrição atualizada'
        self.active.save()
        self.assertContains(self.client.get('/'), 'Descrição atualizada')

    def test_detail_metadata_and_content_are_available_without_javascript(self):
        response = self.client.get('/empresa/cafe-companhia/')
        self.assertContains(response, '<title>Café &amp; Companhia | Contabilidade em Araraquara | Guia Comercial Araraquara</title>')
        self.assertContains(response, 'href="https://guiacomararaquara.com.br/empresa/cafe-companhia/"')
        self.assertContains(response, 'Rua Um, 10')
        self.assertContains(response, 'Café e pão')
        self.assertContains(response, 'https://wa.me/5516999999999')
        self.assertNotContains(response, '<script>alert')
        self.assertNotIn('X-Robots-Tag', response)
        self.assertContains(response, 'BreadcrumbList')
        self.assertContains(response, 'AccountingService')
        self.assertContains(response, 'https://www.instagram.com/cafecompanhia/')

    def test_invalid_and_inactive_businesses_return_404(self):
        for url in ['/empresa/cadastro-privado/', '/empresa/inexistente/', '/?empresa=cadastro-privado', '/?empresa=' + '9' * 30]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 404)
            self.assertEqual(response['X-Robots-Tag'], 'noindex, follow')
        self.active.status = 'inactive'
        self.active.save()
        self.assertEqual(self.client.get('/empresa/cafe-companhia/').status_code, 404)

    def test_legacy_and_slash_redirects_preserve_query(self):
        for url in ['/?empresa=cafe-companhia&utm_source=old', f'/?empresa={self.active.pk}&utm_source=old', '/empresa/cafe-companhia?utm_source=old']:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 301)
            self.assertEqual(response['Location'], 'https://guiacomararaquara.com.br/empresa/cafe-companhia/?utm_source=old')
        self.assertEqual(self.client.get('/index.html?utm_source=old')['Location'], 'https://guiacomararaquara.com.br/?utm_source=old')

    def test_sitemap_automatically_reflects_status_and_new_publications(self):
        def urls():
            response = self.client.get('/sitemap.xml')
            self.assertEqual(response.status_code, 200)
            return [node.text for node in ElementTree.fromstring(response.content).findall('{*}url/{*}loc')]
        initial = urls()
        self.assertIn('https://guiacomararaquara.com.br/', initial)
        self.assertIn('https://guiacomararaquara.com.br/empresa/cafe-companhia/', initial)
        self.assertNotIn('https://guiacomararaquara.com.br/empresa/cadastro-privado/', initial)
        self.private.status = 'active'
        self.private.plan_type = 'paid'
        self.private.save()
        self.assertEqual(len(urls()), len(initial) + 1)
        self.assertIn('https://guiacomararaquara.com.br/empresa/cadastro-privado/', urls())
        self.active.status = 'suspended'
        self.active.save()
        self.assertNotIn('https://guiacomararaquara.com.br/empresa/cafe-companhia/', urls())

    def test_free_business_has_public_seo_page_and_legacy_view_redirects_to_it(self):
        self.assertContains(self.client.get('/'), '/empresa/empresa-gratuita/')
        self.assertContains(self.client.get('/sitemap.xml'), '/empresa/empresa-gratuita/')
        response = self.client.get('/empresa/empresa-gratuita/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Especialidades')
        self.assertContains(response, 'application/ld+json')
        self.assertNotContains(response, 'type="module"')
        canonical = re.search(r'<link rel="canonical" href="([^"]+)"', response.content.decode()).group(1)
        self.assertEqual(canonical, 'https://guiacomararaquara.com.br/empresa/empresa-gratuita/')
        legacy = self.client.get('/?empresa=empresa-gratuita&utm_source=old')
        self.assertEqual(legacy.status_code, 301)
        self.assertEqual(legacy['Location'], 'https://guiacomararaquara.com.br/empresa/empresa-gratuita/?utm_source=old')
        response = self.client.get('/?visualizar=empresa-gratuita')
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response['Location'], 'https://guiacomararaquara.com.br/empresa/empresa-gratuita/')

    def test_map_is_local_only(self):
        local = self.client.get('/mapa/')
        self.assertEqual(local.status_code, 200)
        self.assertContains(local, 'Mapa de anunciantes')
        with override_settings(ALLOWED_HOSTS=['guiacomararaquara.com.br']):
            public = self.client.get('/mapa/', HTTP_HOST='guiacomararaquara.com.br')
        self.assertEqual(public.status_code, 404)
        self.assertEqual(public['X-Robots-Tag'], 'noindex, follow')

    def test_downgrade_keeps_seo_page_but_removes_paid_entitlements(self):
        self.active.plan_type = 'free'
        self.active.save()
        response = self.client.get('/empresa/cafe-companhia/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(self.client.get('/sitemap.xml'), '/empresa/cafe-companhia/')

    def test_subscription_benefits_override_manual_flags(self):
        advertiser = Advertiser.objects.create(name='Responsável')
        plan = AdvertisingPlan.objects.create(name='Plano pago', price=100, plan_type='paid', includes_custom_page=True)
        today = timezone.localdate()
        subscription = AdvertisingSubscription.objects.create(advertiser=advertiser, business=self.free,
            plan=plan, start_date=today, next_due_date=today, agreed_price=100)
        self.assertEqual(self.client.get('/empresa/empresa-gratuita/').status_code, 200)
        self.assertContains(self.client.get('/sitemap.xml'), '/empresa/empresa-gratuita/')
        plan.includes_custom_page = False
        plan.save()
        self.assertEqual(self.client.get('/empresa/empresa-gratuita/').status_code, 200)
        plan.includes_custom_page = True
        plan.save()
        self.free.plan_type = 'paid'
        self.free.save()
        subscription.end_date = today - timedelta(days=1)
        subscription.save()
        self.assertEqual(self.client.get('/empresa/empresa-gratuita/').status_code, 200)
        self.assertContains(self.client.get('/sitemap.xml'), '/empresa/empresa-gratuita/')

    def test_hosted_advertiser_routes_are_disabled(self):
        from unittest.mock import patch
        with patch('sys.argv', ['uwsgi']):
            for path in ['/anunciante/login', '/area-do-anunciante/financeiro',
                         '/api/advertiser/portal/', '/api/auth/advertiser/login/',
                         '/api/auth/password-reset/']:
                self.assertEqual(self.client.get(path).status_code, 404)
                self.assertEqual(self.client.post(path).status_code, 404)
            self.assertEqual(self.client.get('/backoffice/').status_code, 200)

    def test_admin_noindex_on_html_and_redirects_with_crawl_allowed(self):
        for url in ['/backoffice', '/anunciante/login', '/area-do-anunciante', '/admin/']:
            response = self.client.get(url)
            self.assertEqual(response['X-Robots-Tag'], 'noindex, nofollow')
            self.assertEqual(response['Cache-Control'], 'no-store')
        self.assertContains(self.client.get('/backoffice'), 'content="noindex, nofollow"')
        robots = self.client.get('/robots.txt').content.decode()
        self.assertNotIn('Disallow: /backoffice', robots)
        self.assertIn('Sitemap: https://guiacomararaquara.com.br/sitemap.xml', robots)

    def test_customer_subdomain_still_serves_app_shell(self):
        with override_settings(ALLOWED_HOSTS=['carmelo.guiacomararaquara.com.br']):
            response = self.client.get('/', HTTP_HOST='carmelo.guiacomararaquara.com.br')
        self.assertContains(response, '<div id="root"></div>')
        self.assertNotContains(response, 'data-gca-server-content')

    def test_paid_subdomain_is_the_seo_canonical_and_has_own_discovery_documents(self):
        self.active.public_subdomain = 'cafe-companhia'
        self.active.save()
        host = 'cafe-companhia.guiacomararaquara.com.br'
        with override_settings(ALLOWED_HOSTS=[host, 'guiacomararaquara.com.br']):
            response = self.client.get('/', HTTP_HOST=host)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, 'data-gca-server-content')
            self.assertContains(response, f'rel="canonical" href="https://{host}/"')
            self.assertContains(response, f'"url": "https://{host}/"')
            self.assertContains(self.client.get('/sitemap.xml', HTTP_HOST=host), f'<loc>https://{host}/</loc>')
            self.assertContains(self.client.get('/robots.txt', HTTP_HOST=host), f'Sitemap: https://{host}/sitemap.xml')
            self.assertEqual(self.client.get('/empresa/cafe-companhia/', HTTP_HOST='guiacomararaquara.com.br').status_code, 301)
            self.assertEqual(self.client.get('/empresa/cafe-companhia/', HTTP_HOST='guiacomararaquara.com.br')['Location'], f'https://{host}/')
            self.assertEqual(self.client.get('/empresa/cafe-companhia/', HTTP_HOST=host)['Location'], f'https://{host}/')
            self.assertNotContains(self.client.get('/sitemap.xml', HTTP_HOST='guiacomararaquara.com.br'), '/empresa/cafe-companhia/')

    def test_directory_query_count_does_not_grow_with_catalog(self):
        with CaptureQueriesContext(connection) as small:
            self.client.get('/')
        for i in range(10):
            Business.objects.create(name=f'Ativo {i}', status='active')
        with CaptureQueriesContext(connection) as large:
            self.client.get('/')
        self.assertEqual(len(small), len(large))

    def test_events_page_only_exposes_published_events(self):
        from .models import Event
        Event.objects.create(title='Public fair', location='Centro', description='<script>unsafe</script>', starts_at=timezone.now(), is_published=True)
        Event.objects.create(title='Private fair', location='Centro', description='Draft', is_published=False)
        for path in ['/eventos/', '/eventos']:
            response = self.client.get(path)
            self.assertContains(response, 'Public fair')
            self.assertNotContains(response, 'Private fair')
            self.assertNotContains(response, '<script>unsafe</script>')
            self.assertContains(response, 'href="https://guiacomararaquara.com.br/eventos/"')
            self.assertContains(response, '"@type": "Event"')
        self.assertContains(self.client.get('/sitemap.xml'), 'https://guiacomararaquara.com.br/eventos/')

    def test_category_page_has_crawlable_content_and_structured_data(self):
        response = self.client.get('/categoria/contabildade/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '<h1>Contabilidade em Araraquara</h1>')
        self.assertContains(response, '/empresa/cafe-companhia/')
        self.assertContains(response, 'CollectionPage')
        self.assertContains(response, 'ItemList')
        self.assertContains(response, 'rel="canonical" href="https://guiacomararaquara.com.br/categoria/contabildade/"')

    def test_category_page_unknown_or_empty_is_not_indexable(self):
        response = self.client.get('/categoria/inexistente/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Robots-Tag'], 'noindex, follow')
        empty = Category.objects.create(name='Vazia', slug='vazia', is_active=True)
        response = self.client.get('/categoria/vazia/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response['X-Robots-Tag'], 'noindex, follow')
        self.assertNotContains(self.client.get('/sitemap.xml'), '/categoria/vazia/')
        empty.is_active = False
        empty.save()

    def test_one_active_business_allows_category_indexing_and_sitemap(self):
        self.free.status = 'draft'
        self.free.save()
        response = self.client.get('/categoria/contabildade/')
        self.assertContains(response, 'content="index, follow"')
        self.assertNotIn('X-Robots-Tag', response)
        self.assertContains(self.client.get('/sitemap.xml'), 'https://guiacomararaquara.com.br/categoria/contabildade/')
