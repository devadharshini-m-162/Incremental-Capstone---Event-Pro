import sys
import unittest
from types import ModuleType
from unittest.mock import Mock, patch

from util.db_connection import DBConnection
from util.property_util import PropertyUtil


class DBConnectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_connection = DBConnection.connection
        DBConnection.connection = None

    def tearDown(self) -> None:
        DBConnection.connection = self.original_connection

    def test_creates_and_caches_connection(self) -> None:
        expected_connection = object()
        fake_pyodbc = ModuleType("pyodbc")
        fake_pyodbc.connect = Mock(return_value=expected_connection)
        connection_string = "DRIVER={SQL Server};SERVER={localhost},1433"

        with patch.dict(sys.modules, {"pyodbc": fake_pyodbc}), patch.object(
            PropertyUtil,
            "get_property_string",
            return_value=connection_string,
        ):
            first = DBConnection.get_connection()
            second = DBConnection.get_connection()

        self.assertIs(first, expected_connection)
        self.assertIs(second, expected_connection)
        fake_pyodbc.connect.assert_called_once_with(connection_string)

    def test_closes_and_clears_cached_connection(self) -> None:
        connection = Mock()
        DBConnection.connection = connection

        DBConnection.close_connection()

        connection.close.assert_called_once_with()
        self.assertIsNone(DBConnection.connection)


if __name__ == "__main__":
    unittest.main()
