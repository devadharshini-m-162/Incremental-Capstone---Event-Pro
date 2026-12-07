import tempfile
import unittest
from pathlib import Path

from util.property_util import PropertyUtil


class PropertyUtilTests(unittest.TestCase):
    def write_config(self, content: str) -> Path:
        temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_directory.cleanup)
        config_path = Path(temporary_directory.name) / "config.ini"
        config_path.write_text(content, encoding="utf-8")
        return config_path

    def test_builds_sql_server_connection_string_and_escapes_values(self) -> None:
        config_path = self.write_config(
            """[database]
hostname = localhost
database = EventProDB
username = sa
password = part;with}special%chars
port = 1433
driver = ODBC Driver 18 for SQL Server
trust_server_certificate = yes
"""
        )

        connection_string = PropertyUtil.get_property_string(config_path)

        self.assertIn("DRIVER={ODBC Driver 18 for SQL Server}", connection_string)
        self.assertIn("SERVER=localhost,1433", connection_string)
        self.assertIn("DATABASE={EventProDB}", connection_string)
        self.assertIn("UID={sa}", connection_string)
        self.assertIn("PWD={part;with}}special%chars}", connection_string)
        self.assertIn("TrustServerCertificate=yes", connection_string)

    def test_rejects_missing_required_settings(self) -> None:
        config_path = self.write_config(
            """[database]
hostname = localhost
database = EventProDB
username = sa
port = 1433
driver = ODBC Driver 18 for SQL Server
"""
        )

        with self.assertRaisesRegex(ValueError, "password"):
            PropertyUtil.get_property_string(config_path)

    def test_rejects_invalid_port(self) -> None:
        config_path = self.write_config(
            """[database]
hostname = localhost
database = EventProDB
username = sa
password = placeholder
port = 70000
driver = ODBC Driver 18 for SQL Server
"""
        )

        with self.assertRaisesRegex(ValueError, "port"):
            PropertyUtil.get_property_string(config_path)

    def test_rejects_password_placeholder(self) -> None:
        config_path = self.write_config(
            """[database]
hostname = localhost
database = EventProDB
username = sa
password = REPLACE_WITH_YOUR_SA_PASSWORD
port = 1433
driver = ODBC Driver 18 for SQL Server
"""
        )

        with self.assertRaisesRegex(ValueError, "password"):
            PropertyUtil.get_property_string(config_path)


if __name__ == "__main__":
    unittest.main()