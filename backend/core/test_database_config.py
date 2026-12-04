import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.test import SimpleTestCase
from project.database_config import database_url


class DatabaseConfigurationTests(SimpleTestCase):
    def test_environment_including_explicit_empty_value_has_priority(self):
        with TemporaryDirectory() as directory:
            Path(directory, ".env").write_text("DATABASE_URL=postgresql://example/db\n")
            with patch.dict(os.environ, {"DATABASE_URL": ""}):
                self.assertEqual(database_url(directory), "")
            with patch.dict(os.environ, {"DATABASE_URL": "postgresql://other/db"}):
                self.assertEqual(database_url(directory), "postgresql://other/db")

    def test_host_environment_file_and_encoded_password(self):
        with TemporaryDirectory() as directory, patch.dict(os.environ, {}, clear=True):
            root = Path(directory) / "www"
            root.mkdir()
            Path(directory, ".env").write_text("# DATABASE_URL=ignored\nOTHER=1\nexport DATABASE_URL='postgresql://u:p%23%40@localhost/db' # active\n")
            self.assertEqual(database_url(root), "postgresql://u:p%23%40@localhost/db")
            (root / ".env").write_text("POSTGRES_PASSWORD=not-used-before-migration\n")
            self.assertEqual(database_url(root), "postgresql://u:p%23%40@localhost/db")
