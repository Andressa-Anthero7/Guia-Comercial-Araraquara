import contextlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from deployment import release_pipeline as release


class ReleaseTests(unittest.TestCase):
    def fixture(self, root):
        for name, text in {
            'frontend/package.json': '{"version":"1.0.0"}',
            'frontend/dist/index.html': '<script src="/assets/main.js"></script>',
            'frontend/dist/assets/main.js': 'console.log("ready")',
            'frontend/dist/assets/AdvertiserMap-stale.js': 'stale local file',
            'deployment/release_policy.json': '{"api_files":[],"migrate_core":false}',
            'deployment/install_backoffice_release.py': '# installer',
            'deployment/backup_postgresql.py': '# backup',
            'baseline.json': '{"files":{}}',
        }.items():
            path = root/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def test_package_has_only_reachable_assets_and_source_commit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            with patch.object(release, 'ROOT', root), patch.object(release.subprocess, 'check_output', return_value='abc123\n'):
                release.build(root/'baseline.json', root/'release', 'r1')
            with zipfile.ZipFile(root/'release/gca-1.0.0-r1.zip') as z:
                manifest = json.loads(z.read('manifest.json'))
                self.assertEqual(manifest['source_commit'], 'abc123')
                self.assertFalse(any('Map' in n for n in z.namelist()))
                self.assertEqual(release.digest(z.read('public/assets/main.js')), manifest['files']['public/assets/main.js'])

    def test_reachable_map_and_invalid_revision_are_rejected(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root/'frontend/dist/index.html').write_text('<script src="/assets/AdvertiserMap-stale.js"></script>')
            with patch.object(release, 'ROOT', root):
                with self.assertRaises(ValueError):
                    release.build(root/'baseline.json', root/'release', 'r1')
                with self.assertRaises(ValueError):
                    release.build(root/'baseline.json', root/'release', 'r1; echo injected')

    def test_vite_root_relative_preload_css_and_lazy_chunk_are_packaged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            (root/'frontend/dist/assets/main.js').write_text('const deps=["assets/lazy.css"]; import("./lazy.js");')
            (root/'frontend/dist/assets/lazy.css').write_text('.panel { color: green; }')
            (root/'frontend/dist/assets/lazy.js').write_text('export const ready=true;')
            with patch.object(release, 'ROOT', root), patch.object(release.subprocess, 'check_output', return_value='abc123\n'):
                release.build(root/'baseline.json', root/'release', 'r1')
            with zipfile.ZipFile(root/'release/gca-1.0.0-r1.zip') as z:
                for target in ('public', 'api/backoffice_frontend'):
                    self.assertIn(target+'/assets/lazy.css', z.namelist())
                    self.assertIn(target+'/assets/lazy.js', z.namelist())

    def test_unchanged_frontend_keeps_both_entrypoints_for_api_only_release(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.fixture(root)
            baseline = {}
            for p in release.active_files(root/'frontend/dist'):
                rel = p.relative_to(root/'frontend/dist').as_posix()
                for prefix in ('public/', 'api/backoffice_frontend/'):
                    baseline[prefix+rel] = release.digest(p.read_bytes())
            (root/'baseline.json').write_text(json.dumps({'files':baseline}))
            with patch.object(release, 'ROOT', root), patch.object(release.subprocess, 'check_output', return_value='abc123\n'):
                release.build(root/'baseline.json', root/'release', 'r1')
            with zipfile.ZipFile(root/'release/gca-1.0.0-r1.zip') as z:
                manifest = json.loads(z.read('manifest.json'))
                self.assertEqual(set(manifest['files']), {'public/index.html','api/backoffice_frontend/index.html'})

    def rollback_fixture(self, root, changed=False):
        app = root/'app'
        app.mkdir()
        backup = root/'backup'
        backup.mkdir()
        (backup/'index.html').write_text('old')
        (app/'index.html').write_text('unrelated change' if changed else 'new')
        (app/'new.js').write_text('new asset')
        stage = root/'deploy-staging/test'
        stage.mkdir(parents=True)
        state = {'backup':str(backup), 'before':{'index.html':release.digest(b'old'), 'new.js':None},
                 'expected':{'index.html':release.digest(b'new'), 'new.js':release.digest(b'new asset')}}
        (stage/'journal.json').write_text(json.dumps(state))
        return app

    def test_rollback_restores_files_and_removes_only_release_created_file(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = self.rollback_fixture(root)
            values = {'APP_ROOT':str(app), 'RELEASE':'test', 'ACTION':'rollback', 'TARGET':'public'}
            with patch.object(Path, 'home', return_value=root), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit): exec(release.WORKER, values)
            self.assertEqual((app/'index.html').read_text(), 'old')
            self.assertFalse((app/'new.js').exists())

    def test_rollback_refuses_to_overwrite_later_changes(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            app = self.rollback_fixture(root, changed=True)
            values = {'APP_ROOT':str(app), 'RELEASE':'test', 'ACTION':'rollback', 'TARGET':'public'}
            with patch.object(Path, 'home', return_value=root):
                with self.assertRaises(AssertionError): exec(release.WORKER, values)
            self.assertEqual((app/'index.html').read_text(), 'unrelated change')


if __name__ == '__main__': unittest.main()
