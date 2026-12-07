import unittest
from unittest.mock import Mock

from exception.domain_errors import DatabaseOperationError
from util.database_context import DatabaseContext


class DatabaseContextTests(unittest.TestCase):
    def setUp(self) -> None:
        self.connection = Mock()
        self.cursor = self.connection.cursor.return_value
        self.context = DatabaseContext(self.connection)

    def test_cursor_commits_and_closes_after_success(self) -> None:
        with self.context.cursor() as cursor:
            self.assertIs(cursor, self.cursor)

        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()
        self.cursor.close.assert_called_once()

    def test_transaction_rolls_back_and_closes_after_failure(self) -> None:
        with self.assertRaisesRegex(RuntimeError, "failed"):
            with self.context.transaction():
                raise RuntimeError("failed")

        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()
        self.cursor.close.assert_called_once()

    def test_wraps_pyodbc_driver_errors_and_preserves_cause(self) -> None:
        class DriverError(Exception):
            pass

        DriverError.__module__ = "pyodbc"
        self.cursor.execute.side_effect = DriverError("connection lost")

        with self.assertRaises(DatabaseOperationError) as raised:
            with self.context.cursor() as cursor:
                cursor.execute("SELECT 1")

        self.assertIsInstance(raised.exception.__cause__, DriverError)
        self.connection.rollback.assert_called_once()
        self.cursor.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
